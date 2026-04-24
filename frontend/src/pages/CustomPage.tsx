import { useEffect, useState } from "react";
import GrantCard from "@/components/GrantCard";
import {
  createCustom,
  deleteCustom,
  listCustom,
  type Grant,
} from "@/lib/api";

type Form = {
  title: string;
  agency: string;
  summary: string;
  description: string;
  url: string;
  deadline: string;
  min_amount: string;
  max_amount: string;
  currency: string;
  language: string;
  domains: string;
  eligible_applicants: string;
};

const EMPTY: Form = {
  title: "",
  agency: "",
  summary: "",
  description: "",
  url: "",
  deadline: "",
  min_amount: "",
  max_amount: "",
  currency: "SEK",
  language: "en",
  domains: "",
  eligible_applicants: "",
};

export default function CustomPage() {
  const [form, setForm] = useState<Form>(EMPTY);
  const [items, setItems] = useState<Grant[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const reload = async () => {
    try {
      const r = await listCustom();
      setItems(r.items);
    } catch (e) {
      setError(String(e));
    }
  };
  useEffect(() => {
    void reload();
  }, []);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.title.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await createCustom({
        title: form.title,
        agency: form.agency || undefined,
        summary: form.summary || undefined,
        description: form.description || undefined,
        url: form.url || undefined,
        deadline: form.deadline ? `${form.deadline}T23:59:59` : undefined,
        min_amount: form.min_amount ? Number(form.min_amount) : undefined,
        max_amount: form.max_amount ? Number(form.max_amount) : undefined,
        currency: form.currency,
        language: form.language,
        status: "open",
        funder_type: "other",
        domains: form.domains
          ? form.domains.split(",").map((s) => s.trim()).filter(Boolean)
          : [],
        eligible_applicants: form.eligible_applicants
          ? form.eligible_applicants.split(",").map((s) => s.trim()).filter(Boolean)
          : [],
      } as any);
      setForm(EMPTY);
      await reload();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (id: string) => {
    if (!confirm("Delete this custom call?")) return;
    try {
      await deleteCustom(id);
      await reload();
    } catch (e) {
      setError(String(e));
    }
  };

  const field = (
    key: keyof Form,
    label: string,
    props: React.InputHTMLAttributes<HTMLInputElement> = {},
  ) => (
    <label className="text-xs block">
      <span className="label">{label}</span>
      <input
        {...props}
        className="input mt-1"
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </label>
  );

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Custom calls for projects</h1>
        <p className="text-sm text-muted-foreground">
          Add grants, open calls, or funding opportunities not yet covered by an
          automated source. They become searchable immediately (embedded on save).
        </p>
      </div>

      <form onSubmit={onSubmit} className="card p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
        {field("title", "Title", { required: true, placeholder: "Call for..." })}
        {field("agency", "Funder / agency", { placeholder: "e.g. Mistra" })}
        <label className="text-xs block sm:col-span-2">
          <span className="label">Summary (1-2 sentences)</span>
          <input
            className="input mt-1"
            value={form.summary}
            onChange={(e) => setForm({ ...form, summary: e.target.value })}
          />
        </label>
        <label className="text-xs block sm:col-span-2">
          <span className="label">Description</span>
          <textarea
            className="input mt-1 min-h-[100px]"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </label>
        {field("url", "URL", { type: "url", placeholder: "https://" })}
        {field("deadline", "Deadline", { type: "date" })}
        {field("min_amount", "Min amount", { type: "number" })}
        {field("max_amount", "Max amount", { type: "number" })}
        {field("currency", "Currency")}
        {field("language", "Language")}
        {field("domains", "Domains (comma-separated)", {
          placeholder: "climate, energy",
        })}
        {field("eligible_applicants", "Eligible applicants (comma-separated)", {
          placeholder: "company, nonprofit",
        })}
        <div className="sm:col-span-2 flex items-center gap-2">
          <button className="btn-primary" disabled={busy}>
            {busy ? "Saving…" : "Add custom call"}
          </button>
          <button type="button" className="btn-ghost" onClick={() => setForm(EMPTY)}>
            Reset
          </button>
          {error && <span className="text-foreground text-xs">{error}</span>}
        </div>
      </form>

      <div className="space-y-3">
        <h2 className="font-semibold">Your custom calls ({items.length})</h2>
        {items.map((g) => (
          <div key={g.id} className="relative">
            <GrantCard grant={g} />
            <button
              className="absolute top-3 right-3 text-xs text-muted-foreground hover:text-foreground hover:underline"
              onClick={() => onDelete(g.id)}
            >
              delete
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}
