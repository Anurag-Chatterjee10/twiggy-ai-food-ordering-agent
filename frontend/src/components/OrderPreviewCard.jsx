import { CheckCircle, Clock, ShieldAlert } from "lucide-react";

export default function OrderPreviewCard({ preview, onConfirm, disabled }) {
  const p = preview?.order_preview;
  if (!p) return null;
  return (
    <div className="mt-2 rounded-xl border border-orange-500/40 bg-orange-950/20 p-3 text-xs space-y-2">
      <div className="flex justify-between items-center font-semibold text-orange-300">
        <span>Order Preview · {p.restaurant_name}</span>
        <span className="flex items-center gap-1 text-slate-300"><Clock className="w-3.5 h-3.5" /> {p.estimated_eta_minutes} min</span>
      </div>
      <div className="space-y-1 text-slate-200">{p.items.map((it) => <div key={it.dish_id} className="flex justify-between"><span>{it.quantity}× {it.name}</span><span>₹{it.line_total}</span></div>)}</div>
      <div className="border-t border-slate-700/70 pt-1.5 flex justify-between text-slate-300"><span>Delivery</span><span>₹{p.delivery_fee}</span></div>
      <div className="flex justify-between font-bold text-sm text-white"><span>Total</span><span>₹{p.total_amount}</span></div>
      {preview.requires_additional_confirmation && (
        <div className="flex items-center gap-1.5 text-amber-300 bg-amber-950/40 px-2 py-1 rounded-lg"><ShieldAlert className="w-4 h-4 shrink-0" /> Above ₹2,000 — requires confirming twice.</div>
      )}
      <button disabled={disabled} onClick={onConfirm} className="w-full flex items-center justify-center gap-1.5 bg-emerald-500 hover:bg-emerald-600 disabled:opacity-50 text-slate-950 font-semibold py-2 rounded-lg">
        <CheckCircle className="w-4 h-4" /> Confirm Order (Send "yes")
      </button>
    </div>
  );
}
