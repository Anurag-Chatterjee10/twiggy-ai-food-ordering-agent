import { ShoppingBag, Plus, Minus, Trash2, AlertTriangle, Clock } from "lucide-react";

export default function CartPanel({ cart, busy, onQtyChange, onRemove, onAskPreview }) {
  const items = cart?.items || [];
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 flex flex-col h-full">
      <div className="flex items-center justify-between mb-3">
        <h2 className="font-semibold flex items-center gap-2"><ShoppingBag className="w-4 h-4 text-orange-400" /> Live Cart</h2>
        {cart?.active_budget && <span className="text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">Budget ₹{cart.active_budget}</span>}
      </div>
      {!items.length ? (
        <div className="flex-1 flex flex-col items-center justify-center text-center text-slate-500 text-sm px-4">
          <ShoppingBag className="w-10 h-10 mb-2 opacity-40" />
          Cart is empty. Ask Genie for spicy veg food, Jain lunch, or your favourite biryani!
        </div>
      ) : (
        <>
          <div className="text-xs text-orange-300 font-medium mb-2 flex justify-between">
            <span>{cart.restaurant_name}</span>
            <span className="flex items-center gap-1 text-slate-400"><Clock className="w-3.5 h-3.5" /> {cart.estimated_eta_minutes}m</span>
          </div>
          <div className="flex-1 overflow-y-auto space-y-2 pr-1">
            {items.map((it) => (
              <div key={it.item_id} className="bg-slate-950/70 border border-slate-800 rounded-xl p-2.5 text-xs flex justify-between items-center gap-2">
                <div>
                  <div className="font-medium text-slate-100">{it.name}</div>
                  <div className="text-slate-400">₹{it.unit_price} × {it.quantity} = ₹{it.line_total}</div>
                </div>
                <div className="flex items-center gap-1">
                  <button disabled={busy} onClick={() => onQtyChange(it.item_id, it.quantity - 1)} className="p-1 bg-slate-800 hover:bg-slate-700 rounded"><Minus className="w-3.5 h-3.5" /></button>
                  <span className="w-5 text-center font-semibold">{it.quantity}</span>
                  <button disabled={busy} onClick={() => onQtyChange(it.item_id, it.quantity + 1)} className="p-1 bg-slate-800 hover:bg-slate-700 rounded"><Plus className="w-3.5 h-3.5" /></button>
                  <button disabled={busy} onClick={() => onRemove(it.item_id)} className="p-1 text-red-400 hover:bg-red-950/50 rounded ml-1"><Trash2 className="w-3.5 h-3.5" /></button>
                </div>
              </div>
            ))}
          </div>
          {cart.warnings?.length > 0 && (
            <div className="mt-2 space-y-1">{cart.warnings.map((w, i) => <div key={i} className="text-xs text-amber-300 bg-amber-950/40 px-2.5 py-1.5 rounded-lg flex gap-1.5"><AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />{w}</div>)}</div>
          )}
          <div className="border-t border-slate-800 mt-3 pt-3 text-xs space-y-1">
            <div className="flex justify-between text-slate-400"><span>Subtotal</span><span>₹{cart.subtotal}</span></div>
            <div className="flex justify-between text-slate-400"><span>Delivery fee</span><span>₹{cart.delivery_fee}</span></div>
            <div className="flex justify-between text-sm font-bold text-white pt-1"><span>Total</span><span>₹{cart.total_amount}</span></div>
            <button disabled={busy} onClick={onAskPreview} className="w-full mt-2 bg-orange-500 hover:bg-orange-600 disabled:opacity-50 py-2 rounded-xl font-semibold text-white">Preview Order in Genie</button>
          </div>
        </>
      )}
    </div>
  );
}
