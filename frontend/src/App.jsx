import { useEffect, useState } from "react";
import { LogOut, UserCog, Utensils, Shield } from "lucide-react";
import AuthScreen from "./components/AuthScreen";
import ChatWindow from "./components/ChatWindow";
import CartPanel from "./components/CartPanel";
import OrderTracker from "./components/OrderTracker";
import ProfileModal from "./components/ProfileModal";
import { api, streamChat, subscribeOrderStream } from "./services/api";

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("twiggy_token") || "");
  const [user, setUser] = useState(null);
  const [cart, setCart] = useState(null);
  const [messages, setMessages] = useState([]);
  const [convId, setConvId] = useState(null);
  const [sending, setSending] = useState(false);
  const [busyCart, setBusyCart] = useState(false);
  const [activeOrder, setActiveOrder] = useState(null);
  const [showProfile, setShowProfile] = useState(false);
  const [weatherCtx, setWeatherCtx] = useState(null);

  useEffect(() => {
    if (!token) return;
    api.getMe(token).then(setUser).catch(() => { localStorage.removeItem("twiggy_token"); setToken(""); });
    api.getCart(token).then(setCart).catch(() => {});
    api.getContext(token).then(setWeatherCtx).catch(() => {});
    api.getOrders(token).then((d) => { if (d.orders?.[0]) setActiveOrder(d.orders[0]); }).catch(() => {});
  }, [token]);

  useEffect(() => {
    if (!token || !activeOrder?.order_id || ["DELIVERED", "CANCELLED"].includes(activeOrder.status)) return;
    return subscribeOrderStream(token, activeOrder.order_id, setActiveOrder);
  }, [token, activeOrder?.order_id, activeOrder?.status]);

  function handleAuth(tok, u) {
    localStorage.setItem("twiggy_token", tok);
    setToken(tok); setUser(u); setMessages([]); setConvId(null);
  }
  async function handleLogout() {
    await api.logout(token).catch(() => {});
    localStorage.removeItem("twiggy_token");
    setToken(""); setUser(null); setCart(null); setActiveOrder(null); setMessages([]);
  }

  async function handleSend(text) {
    const uid = `u_${Date.now()}`, aid = `a_${Date.now() + 1}`;
    setMessages((m) => [...m, { id: uid, role: "user", content: text }, { id: aid, role: "assistant", content: "", traces: [], preview: null }]);
    setSending(true);
    try {
      await streamChat({
        token, message: text, conversationId: convId,
        onEvent: (ev, data) => {
          if (ev === "message_start" && data.conversation_id) setConvId(data.conversation_id);
          else if (ev === "tool_call") setMessages((ms) => ms.map((x) => x.id === aid ? { ...x, traces: [...x.traces, { name: data.name, arguments: data.arguments, status: "running" }] } : x));
          else if (ev === "tool_result") setMessages((ms) => ms.map((x) => {
            if (x.id !== aid) return x;
            const tr = [...x.traces];
            for (let i = tr.length - 1; i >= 0; i--) if (tr[i].name === data.name && tr[i].status === "running") { tr[i] = { ...tr[i], ...data }; break; }
            return { ...x, traces: tr };
          }));
          else if (ev === "cart_updated") setCart(data);
          else if (ev === "order_preview") setMessages((ms) => ms.map((x) => x.id === aid ? { ...x, preview: data } : x));
          else if (ev === "order_placed") setActiveOrder(data);
          else if (ev === "message_delta") setMessages((ms) => ms.map((x) => x.id === aid ? { ...x, content: x.content + data.delta } : x));
          else if (ev === "error") setMessages((ms) => ms.map((x) => x.id === aid ? { ...x, content: `Error: ${data.message}` } : x));
        },
      });
    } catch (err) {
      setMessages((ms) => ms.map((x) => x.id === aid ? { ...x, content: `Error: ${err.message}` } : x));
    } finally { setSending(false); }
  }

  async function changeQty(itemId, qty) {
    setBusyCart(true);
    try { setCart(qty <= 0 ? await api.deleteCartItem(token, itemId) : await api.patchCartItem(token, itemId, qty)); }
    catch (err) { alert(err.message); }
    finally { setBusyCart(false); }
  }
  async function cancelActive(orderId) {
    try { setActiveOrder(await api.cancelOrder(token, orderId)); } catch (err) { alert(err.message); }
  }

  if (!token || !user) return <AuthScreen onAuth={handleAuth} />;
  return (
    <div className="h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="px-4 py-3 border-b border-slate-800 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 font-bold text-orange-400 text-lg"><Utensils className="w-5 h-5" /> Twiggy Genie</div>
        <div className="hidden md:flex items-center gap-2 text-xs text-slate-300 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-full">
          <Shield className="w-3.5 h-3.5 text-emerald-400" />
          <span>{user.city}</span>·<span className="uppercase">{user.diet}</span>·<span>Budget ₹{user.default_budget}</span>
          {user.allergens?.length > 0 && <span className="text-red-300">· No {user.allergens.join(", ")}</span>}
        </div>
        <div className="flex items-center gap-2 text-xs">
          <button onClick={() => setShowProfile(true)} className="flex items-center gap-1 bg-slate-800 hover:bg-slate-700 px-3 py-1.5 rounded-lg"><UserCog className="w-4 h-4" /> Profile</button>
          <button onClick={handleLogout} className="flex items-center gap-1 bg-slate-800 hover:bg-red-900/60 px-3 py-1.5 rounded-lg"><LogOut className="w-4 h-4" /> Logout</button>
        </div>
      </header>
      <main className="flex-1 max-w-6xl w-full mx-auto p-3 md:p-4 grid grid-cols-1 lg:grid-cols-3 gap-4 overflow-hidden">
        <div className="lg:col-span-2 flex flex-col gap-3 overflow-hidden">
          <OrderTracker order={activeOrder} onCancel={cancelActive} />
          <div className="flex-1 overflow-hidden"><ChatWindow messages={messages} sending={sending} onSend={handleSend} weatherCtx={weatherCtx} /></div>
        </div>
        <div className="overflow-hidden"><CartPanel cart={cart} busy={busyCart} onQtyChange={changeQty} onRemove={(id) => changeQty(id, 0)} onAskPreview={() => handleSend("Preview my order")} /></div>
      </main>
      {showProfile && <ProfileModal token={token} user={user} onClose={() => setShowProfile(false)} onUpdated={setUser} />}
    </div>
  );
}
