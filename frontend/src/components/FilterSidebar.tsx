import type { Facets, SearchPayload } from "@/lib/api";
import { sourceLabel } from "@/lib/format";

type Props = {
  facets: Facets | null;
  value: SearchPayload;
  onChange: (next: SearchPayload) => void;
};

function toggleIn(arr: string[] | undefined, key: string): string[] {
  const s = new Set(arr ?? []);
  if (s.has(key)) s.delete(key);
  else s.add(key);
  return Array.from(s);
}

export default function FilterSidebar({ facets, value, onChange }: Props) {
  if (!facets) {
    return (
      <aside className="card p-4 h-fit sticky top-20 text-sm text-muted-foreground">
        loading filters…
      </aside>
    );
  }

  const set = (k: keyof SearchPayload, v: any) =>
    onChange({ ...value, [k]: v });

  return (
    <aside className="card p-4 h-fit sticky top-20 space-y-5">
      <section>
        <div className="label mb-2">Status</div>
        <div className="flex flex-wrap gap-1">
          {facets.statuses.map((s) => {
            const active = (value.statuses ?? []).includes(s);
            return (
              <button
                key={s}
                className={`chip cursor-pointer ${active ? "chip-active" : ""}`}
                onClick={() => set("statuses", toggleIn(value.statuses, s))}
              >
                {s}
              </button>
            );
          })}
        </div>
      </section>

      <section>
        <div className="label mb-2">Funder</div>
        <div className="flex flex-col gap-1 max-h-60 overflow-auto pr-1">
          {facets.sources.map((s) => {
            const active = (value.sources ?? []).includes(s);
            return (
              <label key={s} className="flex items-center gap-2 text-sm cursor-pointer">
                <input
                  type="checkbox"
                  checked={active}
                  onChange={() => set("sources", toggleIn(value.sources, s))}
                  className="accent-foreground"
                />
                <span>{sourceLabel(s)}</span>
              </label>
            );
          })}
        </div>
      </section>

      <section>
        <div className="label mb-2">Funder type</div>
        <div className="flex flex-wrap gap-1">
          {facets.funder_types.map((t) => {
            const active = (value.funder_types ?? []).includes(t);
            return (
              <button
                key={t}
                className={`chip cursor-pointer ${active ? "chip-active" : ""}`}
                onClick={() => set("funder_types", toggleIn(value.funder_types, t))}
              >
                {t}
              </button>
            );
          })}
        </div>
      </section>

      <section>
        <div className="label mb-2">Domain</div>
        <div className="flex flex-wrap gap-1 max-h-44 overflow-auto">
          {facets.domains.slice(0, 40).map(([d, n]) => {
            const active = (value.domains ?? []).includes(d);
            return (
              <button
                key={d}
                className={`chip cursor-pointer ${active ? "chip-active" : ""}`}
                onClick={() => set("domains", toggleIn(value.domains, d))}
                title={`${n} grants`}
              >
                {d} <span className="opacity-60">{n}</span>
              </button>
            );
          })}
        </div>
      </section>

      <section>
        <div className="label mb-2">Eligible applicant</div>
        <div className="flex flex-wrap gap-1">
          {facets.eligible_applicants.slice(0, 20).map(([e, n]) => {
            const active = (value.eligible_applicants ?? []).includes(e);
            return (
              <button
                key={e}
                className={`chip cursor-pointer ${active ? "chip-active" : ""}`}
                onClick={() =>
                  set("eligible_applicants", toggleIn(value.eligible_applicants, e))
                }
                title={`${n} grants`}
              >
                {e} <span className="opacity-60">{n}</span>
              </button>
            );
          })}
        </div>
      </section>

      <section>
        <div className="label mb-2">Language</div>
        <div className="flex gap-1">
          {facets.languages.map((l) => {
            const active = (value.languages ?? []).includes(l);
            return (
              <button
                key={l}
                className={`chip cursor-pointer ${active ? "chip-active" : ""}`}
                onClick={() => set("languages", toggleIn(value.languages, l))}
              >
                {l}
              </button>
            );
          })}
        </div>
      </section>

      <section>
        <div className="label mb-2">Deadline</div>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-xs">
            after
            <input
              type="date"
              className="input mt-1"
              value={value.deadline_after?.slice(0, 10) ?? ""}
              onChange={(e) =>
                set("deadline_after", e.target.value ? `${e.target.value}T00:00:00` : undefined)
              }
            />
          </label>
          <label className="text-xs">
            before
            <input
              type="date"
              className="input mt-1"
              value={value.deadline_before?.slice(0, 10) ?? ""}
              onChange={(e) =>
                set("deadline_before", e.target.value ? `${e.target.value}T23:59:59` : undefined)
              }
            />
          </label>
        </div>
      </section>

      <button
        className="btn-ghost w-full"
        onClick={() => onChange({ q: value.q, limit: value.limit })}
      >
        Clear filters
      </button>
    </aside>
  );
}
