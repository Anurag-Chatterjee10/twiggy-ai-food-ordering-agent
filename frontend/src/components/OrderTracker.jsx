import { PackageCheck, XCircle } from "lucide-react";

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

export default function OrderTracker({ order, onCancel }) {
  if (!order) return null;
  const idx = STEPS.indexOf(order.status);
  const canCancel = order.status === "PLACED" || order.status === "ACCEPTED";
  return (
    <div className="bg-slate-900 border border-emerald-500/40 rounded-2xl p-3 text-xs space-y-2">
      <div className="flex items-center justify-between">
        <div className="font-semibold text-emerald-300 flex items-center gap-1.5">
          <PackageCheck className="w-4 h-4" /> Live Order · {order.restaurant_name} · ₹{order.total_amount}
        </div>
        <div className="flex items-center gap-2">
          <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-200 font-mono">{order.status}</span>
          {canCancel && <button onClick={() => onCancel(order.order_id)} className="text-red-400 hover:text-red-300 flex items-center gap-1"><XCircle className="w-3.5 h-3.5" /> Cancel</button>}
        </div>
      </div>
      {order.status !== "CANCELLED" && (
        <div className="grid grid-cols-5 gap-1">
          {STEPS.map((s, i) => (
            <div key={s} className={`text-center py-1 rounded text-[10px] font-medium ${i <= idx ? "bg-emerald-500 text-slate-950" : "bg-slate-800 text-slate-500"}`}>{s.replaceAll("_", " ")}</div>
          ))}
        </div>
      )}
    </div>
  );
}
