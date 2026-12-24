import { useState } from "react";
import { X } from "lucide-react";
import { api } from "../services/api";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
const DIETS = ["veg", "jain", "eggetarian", "nonveg"];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];

export default function ProfileModal({ token, user, onClose, onUpdated }) {
  const [form, setForm] = useState({ city: user.city, address: user.address, diet: user.diet, allergens: user.allergens || [], default_budget: user.default_budget });
  const [saving, setSaving] = useState(false);
  const toggle = (a) => setForm((f) => ({ ...f, allergens: f.allergens.includes(a) ? f.allergens.filter((x) => x !== a) : [...f.allergens, a] }));
  async function save(e) {
    e.preventDefault(); setSaving(true);
    try { onUpdated(await api.updateMe(token, { ...form, default_budget: Number(form.default_budget) })); onClose(); }
    finally { setSaving(false); }
  }
  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center p-4 z-50">
      <form onSubmit={save} className="w-full max-w-md bg-slate-900 border border-slate-700 rounded-2xl p-5 space-y-3 text-sm">
        <div className="flex justify-between items-center font-semibold text-base">Edit Safety Profile <button type="button" onClick={onClose}><X className="w-4 h-4" /></button></div>
        <div className="grid grid-cols-2 gap-2">
          <select value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} className="bg-slate-800 border border-slate-700 rounded-lg px-2 py-2">{CITIES.map((c) => <option key={c}>{c}</option>)}</select>
          <select value={form.diet} onChange={(e) => setForm({ ...form, diet: e.target.value })} className="bg-slate-800 border border-slate-700 rounded-lg px-2 py-2">{DIETS.map((d) => <option key={d}>{d}</option>)}</select>
        </div>
        <input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2" placeholder="Delivery address" />
        <input type="number" min={50} value={form.default_budget} onChange={(e) => setForm({ ...form, default_budget: e.target.value })} className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2" placeholder="Default budget ₹" />
        <div className="flex flex-wrap gap-1.5">{ALLERGENS.map((a) => <button type="button" key={a} onClick={() => toggle(a)} className={`px-2.5 py-1 rounded-full text-xs border ${form.allergens.includes(a) ? "bg-red-500/20 border-red-400 text-red-200" : "bg-slate-800 border-slate-700 text-slate-400"}`}>{a}</button>)}</div>
        <button disabled={saving} className="w-full bg-orange-500 hover:bg-orange-600 py-2 rounded-xl font-semibold">{saving ? "Saving..." : "Save Profile"}</button>
      </form>
    </div>
  );
}
