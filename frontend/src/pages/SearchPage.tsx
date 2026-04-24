import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import FilterSidebar from "@/components/FilterSidebar";
import GrantCard from "@/components/GrantCard";
import {
  getFacets,
  search,
  type Facets,
  type SearchHit,
  type SearchPayload,
} from "@/lib/api";

const INITIAL: SearchPayload = { q: "", limit: 30 };

export default function SearchPage() {
  const [facets, setFacets] = useState<Facets | null>(null);
  const [payload, setPayload] = useState<SearchPayload>(() => {
    try {
      const saved = localStorage.getItem("last_search");
      return saved ? { ...INITIAL, ...JSON.parse(saved) } : INITIAL;
    } catch {
      return INITIAL;
    }
  });
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestIdRef = useRef(0);

  useEffect(() => {
    getFacets()
      .then(setFacets)
      .catch((e) => setError(String(e)));
  }, []);

  const runSearch = useCallback(
    async (p: SearchPayload) => {
      const id = ++requestIdRef.current;
      setLoading(true);
      setError(null);
      try {
        const res = await search(p);
        if (id === requestIdRef.current) setHits(res.hits);
      } catch (e) {
        if (id === requestIdRef.current) setError(String(e));
      } finally {
        if (id === requestIdRef.current) setLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    const t = setTimeout(() => {
      localStorage.setItem("last_search", JSON.stringify(payload));
      runSearch(payload);
    }, 250);
    return () => clearTimeout(t);
  }, [payload, runSearch]);

  const totalFiltersActive = useMemo(() => {
    const keys: (keyof SearchPayload)[] = [
      "sources",
      "funder_types",
      "domains",
      "eligible_applicants",
      "statuses",
      "languages",
      "deadline_before",
      "deadline_after",
      "min_amount",
      "max_amount",
    ];
    let n = 0;
    for (const k of keys) {
      const v = payload[k];
      if (Array.isArray(v)) n += v.length;
      else if (v != null && v !== "") n += 1;
    }
    return n;
  }, [payload]);

  return (
    <div className="grid grid-cols-1 md:grid-cols-[280px_1fr] gap-6">
      <FilterSidebar facets={facets} value={payload} onChange={setPayload} />

      <section className="space-y-4">
        <div className="card p-4">
          <label className="label">Describe your project or keywords</label>
          <div className="mt-1 flex gap-2">
            <input
              autoFocus
              className="input text-base"
              placeholder="e.g. climate-tech startup battery recycling, arts festival for children, AI for healthcare…"
              value={payload.q}
              onChange={(e) => setPayload({ ...payload, q: e.target.value })}
            />
          </div>
          <div className="mt-2 text-xs text-muted-foreground">
            Semantic + keyword search across Swedish grants.
            {totalFiltersActive > 0 && (
              <span className="ml-2 chip chip-active">{totalFiltersActive} filters</span>
            )}
          </div>
        </div>

        {error && (
          <div className="card p-3 border-primary text-foreground">
            {error}
          </div>
        )}

        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <div>
            {loading
              ? "searching…"
              : hits
                ? `${hits.length} results`
                : ""}
          </div>
        </div>

        <div className="space-y-3">
          {hits?.map((h) => (
            <GrantCard
              key={h.grant.id}
              grant={h.grant}
              score={h.score}
              snippet={h.snippet}
              showBookmark
            />
          ))}
          {!loading && hits && hits.length === 0 && (
            <div className="card p-8 text-center text-muted-foreground">
              No matches. Try removing filters or using a different phrasing.
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
