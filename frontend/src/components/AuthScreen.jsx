import { useState } from "react";
import { Sparkles, ShieldCheck, Utensils } from "lucide-react";
import { api } from "../services/api";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
const DIETS = ["veg", "jain", "eggetarian", "nonveg"];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];
const DEMOS = [
  { label: "Aarav · Veg · No Peanuts · Bengaluru", email: "veg.peanut@twiggy.demo" },
  { label: "Diya · Jain · Mumbai", email: "jain@twiggy.demo" },
  { label: "Rohan · Non-Veg · No Shellfish · Chennai", email: "nonveg@twiggy.demo" },
];

export default function AuthScreen({ onAuth }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "", city: "Bengaluru", address: "Indiranagar, Bengaluru", diet: "veg", allergens: [], default_budget: 500 });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const toggleAllergen = (a) => setForm((f) => ({ ...f, allergens: f.allergens.includes(a) ? f.allergens.filter((x) => x !== a) : [...f.allergens, a] }));

  async function submit(e) {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      const data = mode === "login"
        ? await api.login({ email: form.email, password: form.password })
        : await api.signup({ ...form, default_budget: Number(form.default_budget) || 500 });
      onAuth(data.token, data.user);
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }

  async function demoLogin(email) {
    setError(""); setLoading(true);
    try {
      const data = await api.login({ email, password: "Password123!" });
      onAuth(data.token, data.user);
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl">
        <div className="flex items-center gap-2 mb-1 text-orange-400 font-bold text-xl"><Utensils className="w-6 h-6" /> Twiggy Genie</div>
        <p className="text-slate-400 text-sm mb-5 flex items-center gap-1.5"><ShieldCheck className="w-4 h-4 text-emerald-400" /> Safe AI food ordering over MCP</p>
        <div className="grid grid-cols-2 gap-2 mb-4 bg-slate-800 p-1 rounded-xl text-sm">
          {["login", "signup"].map((m) => (
            <button key={m} onClick={() => setMode(m)} className={`py-1.5 rounded-lg capitalize font-medium ${mode === m ? "bg-orange-500 text-white" : "text-slate-400"}`}>{m}</button>
          ))}
        </div>
        {error && <div className="mb-3 text-xs bg-red-950/70 border border-red-800 text-red-200 px-3 py-2 rounded-lg">{error}</div>}
        <form onSubmit={submit} className="space-y-3 text-sm">
          {mode === "signup" && <input required placeholder="Full name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2" />}
          <input required type="email" placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2" />
          <input required type="password" minLength={6} placeholder="Password (min 6 chars)" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2" />
          {mode === "signup" && (
            <>
              <div className="grid grid-cols-2 gap-2">
                <select value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} className="bg-slate-800 border border-slate-700 rounded-lg px-2 py-2">{CITIES.map((c) => <option key={c}>{c}</option>)}</select>
                <select value={form.diet} onChange={(e) => setForm({ ...form, diet: e.target.value })} className="bg-slate-800 border border-slate-700 rounded-lg px-2 py-2">{DIETS.map((d) => <option key={d}>{d}</option>)}</select>
              </div>
              <div className="grid grid-cols-3 gap-2">
                <input placeholder="Address" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className="col-span-2 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2" />
                <input type="number" min={50} placeholder="Budget ₹" value={form.default_budget} onChange={(e) => setForm({ ...form, default_budget: e.target.value })} className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2" />
              </div>
              <div>
                <div className="text-xs text-slate-400 mb-1.5">Allergens to strictly block:</div>
                <div className="flex flex-wrap gap-1.5">{ALLERGENS.map((a) => <button type="button" key={a} onClick={() => toggleAllergen(a)} className={`px-2.5 py-1 rounded-full text-xs border ${form.allergens.includes(a) ? "bg-red-500/20 border-red-400 text-red-200" : "bg-slate-800 border-slate-700 text-slate-400"}`}>{a}</button>)}</div>
              </div>
            </>
          )}
          <button disabled={loading} className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 py-2.5 rounded-xl font-semibold">{loading ? "Please wait..." : mode === "login" ? "Log In" : "Create Account"}</button>
        </form>
        <div className="mt-5 pt-4 border-t border-slate-800">
          <div className="text-xs text-slate-400 mb-2 flex items-center gap-1"><Sparkles className="w-3.5 h-3.5 text-orange-400" /> Quick 1-Click Demo Personas</div>
          <div className="space-y-1.5">{DEMOS.map((d) => <button key={d.email} disabled={loading} onClick={() => demoLogin(d.email)} className="w-full text-left text-xs bg-slate-800/70 hover:bg-slate-800 border border-slate-700/70 px-3 py-2 rounded-lg text-slate-200">{d.label}</button>)}</div>
        </div>
      </div>
    </div>
  );
}
