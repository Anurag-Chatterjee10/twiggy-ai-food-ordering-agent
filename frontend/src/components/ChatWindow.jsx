import { useEffect, useRef, useState } from "react";
import { Send, Mic, MicOff, Volume2, VolumeX, Sparkles } from "lucide-react";
import ToolTrace from "./ToolTrace";
import OrderPreviewCard from "./OrderPreviewCard";

const CHIPS = [
  "Order something spicy under ₹300, no peanuts",
  "Kuch teekha veg order karo under 300",
  "Make it two",
  "Track my latest order",
];

export default function ChatWindow({ messages, sending, onSend, weatherCtx }) {
  const [input, setInput] = useState("");
  const [listening, setListening] = useState(false);
  const [tts, setTts] = useState(false);
  const bottomRef = useRef(null);
  const recRef = useRef(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);
  useEffect(() => {
    if (!tts || sending || !messages.length) return;
    const last = messages[messages.length - 1];
    if (last.role === "assistant" && last.content && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(last.content.replace(/[*#`]/g, ""));
      u.lang = "en-IN";
      window.speechSynthesis.speak(u);
    }
  }, [sending, tts, messages]);

  function toggleMic() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return alert("Voice recognition requires Chrome or Edge.");
    if (listening) { recRef.current?.stop(); setListening(false); return; }
    const rec = new SR();
    rec.lang = "en-IN"; rec.interimResults = false;
    rec.onresult = (e) => { const text = e.results[0][0].transcript; setInput(""); onSend(text); };
    rec.onend = () => setListening(false);
    recRef.current = rec; setListening(true); rec.start();
  }

  function handleSubmit(e) {
    e.preventDefault();
    if (!input.trim() || sending) return;
    onSend(input.trim()); setInput("");
  }

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl flex flex-col h-full overflow-hidden">
      <div className="px-4 py-2.5 border-b border-slate-800 flex items-center justify-between text-xs text-slate-400">
        <span className="flex items-center gap-1.5 text-slate-200 font-medium"><Sparkles className="w-4 h-4 text-orange-400" /> Genie MCP Chat (English · Hinglish · Voice)</span>
        <button onClick={() => setTts(!tts)} className={`flex items-center gap-1 px-2 py-1 rounded-lg ${tts ? "bg-orange-500/20 text-orange-300" : "hover:bg-slate-800"}`}>{tts ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />} Voice Readout</button>
      </div>
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {!messages.length && (
          <div className="text-center py-8 space-y-3">
            <div className="text-slate-300 font-medium">What are you craving today?</div>
            <div className="flex flex-wrap justify-center gap-2">{[...(weatherCtx?.prompt_chip ? [weatherCtx.prompt_chip] : []), ...CHIPS].map((c) => <button key={c} onClick={() => onSend(c)} className="text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700 px-3 py-1.5 rounded-full text-slate-200">{c}</button>)}</div>
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm ${m.role === "user" ? "bg-orange-500 text-white" : "bg-slate-800/90 text-slate-100 border border-slate-700/70"}`}>
              {m.role === "assistant" && <ToolTrace traces={m.traces} />}
              <div className="whitespace-pre-wrap leading-relaxed">{m.content || (sending ? "Thinking..." : "")}</div>
              {m.preview && <OrderPreviewCard preview={m.preview} disabled={sending} onConfirm={() => onSend("yes")} />}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
      <form onSubmit={handleSubmit} className="p-3 border-t border-slate-800 flex gap-2">
        <button type="button" onClick={toggleMic} className={`p-2.5 rounded-xl border ${listening ? "bg-red-500 border-red-400 text-white animate-pulse" : "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700"}`}>{listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}</button>
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Type in English or Hinglish, or tap the mic..." className="flex-1 bg-slate-800 border border-slate-700 rounded-xl px-3.5 py-2 text-sm focus:outline-none focus:border-orange-500" />
        <button disabled={sending || !input.trim()} className="bg-orange-500 hover:bg-orange-600 disabled:opacity-50 px-4 rounded-xl font-medium flex items-center gap-1.5 text-sm"><Send className="w-4 h-4" /> Send</button>
      </form>
    </div>
  );
}
