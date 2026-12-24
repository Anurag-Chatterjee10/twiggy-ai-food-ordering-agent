const BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function req(path, { method = "GET", token, body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = typeof data.detail === "string" ? data.detail : data.detail?.message || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  signup: (payload) => req("/api/auth/signup", { method: "POST", body: payload }),
  login: (payload) => req("/api/auth/login", { method: "POST", body: payload }),
  logout: (token) => req("/api/auth/logout", { method: "POST", token }),
  getMe: (token) => req("/api/auth/me", { token }),
  updateMe: (token, payload) => req("/api/auth/me", { method: "PATCH", token, body: payload }),
  getCart: (token) => req("/api/cart", { token }),
  patchCartItem: (token, itemId, quantity) => req(`/api/cart/items/${itemId}`, { method: "PATCH", token, body: { quantity } }),
  deleteCartItem: (token, itemId) => req(`/api/cart/items/${itemId}`, { method: "DELETE", token }),
  getOrders: (token) => req("/api/orders", { token }),
  getContext: (token) => req("/api/context/suggestions", { token }),
  cancelOrder: (token, orderId) => req(`/api/orders/${orderId}/cancel`, { method: "POST", token }),
};

export async function streamChat({ token, message, conversationId, onEvent }) {
  const res = await fetch(`${BASE}/api/agent/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ message, conversation_id: conversationId || null }),
  });
  if (!res.ok) throw new Error(`Chat failed (${res.status})`);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";
    for (const block of blocks) {
      let ev = "message", dataLine = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) ev = line.slice(7).trim();
        else if (line.startsWith("data: ")) dataLine += line.slice(6);
      }
      if (dataLine) onEvent(ev, JSON.parse(dataLine));
    }
  }
}

export function subscribeOrderStream(token, orderId, onUpdate) {
  const es = new EventSource(`${BASE}/api/orders/${orderId}/stream?token=${encodeURIComponent(token)}&poll_seconds=3&max_events=120`);
  es.addEventListener("order_status", (e) => onUpdate(JSON.parse(e.data)));
  es.onerror = () => es.close();
  return () => es.close();
}
