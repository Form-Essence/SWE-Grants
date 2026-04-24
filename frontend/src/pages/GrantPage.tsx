import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import GrantCard from "@/components/GrantCard";
import {
  bookmark,
  getGrant,
  similarGrants,
  unbookmark,
  type Grant,
} from "@/lib/api";
import {
  deadlineInfo,
  formatAmount,
  formatDate,
  sourceLabel,
} from "@/lib/format";

const tone: Record<string, string> = {
  ok: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300",
  warn: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
  late: "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300",
  none: "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
};

export default function GrantPage() {
  const { id } = useParams<{ id: string }>();
  const [grant, setGrant] = useState<Grant | null>(null);
  const [similar, setSimilar] = useState<{ grant: Grant; vec_distance: number }[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [bookmarked, setBookmarked] = useState<boolean>(() => {
    return id
      ? (JSON.parse(localStorage.getItem("bookmarks") || "[]") as string[]).includes(id)
      : false;
  });

  useEffect(() => {
    if (!id) return;
    getGrant(id).then(setGrant).catch((e) => setError(String(e)));
    similarGrants(id)
      .then((r) => setSimilar(r.items))
      .catch(() => setSimilar([]));
  }, [id]);

  if (error) return <div className="card p-4 text-rose-600">{error}</div>;
  if (!grant) return <div className="p-4 text-slate-500">loading…</div>;

  const dl = deadlineInfo(grant.deadline);

  const toggleBookmark = async () => {
    if (!id) return;
    const stored = new Set<string>(
      JSON.parse(localStorage.getItem("bookmarks") || "[]"),
    );
    if (bookmarked) {
      await unbookmark(id);
      stored.delete(id);
      setBookmarked(false);
    } else {
      await bookmark(id);
      stored.add(id);
      setBookmarked(true);
    }
    localStorage.setItem("bookmarks", JSON.stringify([...stored]));
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6">
      <article className="card p-6">
        <Link to="/" className="text-xs text-slate-500 hover:text-swe-blue">
          ← back to search
        </Link>
        <h1 className="mt-2 text-2xl font-semibold leading-tight">
          {grant.title}
        </h1>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <span className="chip">{sourceLabel(grant.source)}</span>
          {grant.agency && <span className="chip">{grant.agency}</span>}
          <span className="chip">{grant.funder_type}</span>
          <span className={`chip ${tone[dl.tone]} border-transparent`}>
            {dl.label}
          </span>
          <span className="ml-auto flex gap-2">
            <button className="btn-ghost" onClick={toggleBookmark}>
              {bookmarked ? "★ bookmarked" : "☆ bookmark"}
            </button>
            {grant.url && (
              <a className="btn-primary" href={grant.url} target="_blank" rel="noreferrer">
                Open on source site ↗
              </a>
            )}
          </span>
        </div>

        <dl className="mt-6 grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
          <div>
            <dt className="label">Opens</dt>
            <dd className="mt-1">{formatDate(grant.opens_at)}</dd>
          </div>
          <div>
            <dt className="label">Deadline</dt>
            <dd className="mt-1">{formatDate(grant.deadline)}</dd>
          </div>
          <div>
            <dt className="label">Amount</dt>
            <dd className="mt-1">
              {formatAmount(grant.min_amount, grant.max_amount, grant.currency)}
            </dd>
          </div>
          <div>
            <dt className="label">Language</dt>
            <dd className="mt-1">{grant.language}</dd>
          </div>
        </dl>

        {grant.domains.length > 0 && (
          <div className="mt-6">
            <div className="label mb-2">Domains</div>
            <div className="flex flex-wrap gap-1">
              {grant.domains.map((d) => (
                <span key={d} className="chip">
                  {d}
                </span>
              ))}
            </div>
          </div>
        )}

        {grant.eligible_applicants.length > 0 && (
          <div className="mt-4">
            <div className="label mb-2">Eligible applicants</div>
            <div className="flex flex-wrap gap-1">
              {grant.eligible_applicants.map((d) => (
                <span key={d} className="chip">
                  {d}
                </span>
              ))}
            </div>
          </div>
        )}

        {grant.description && (
          <div className="mt-6 prose prose-sm dark:prose-invert max-w-none whitespace-pre-wrap">
            {grant.description}
          </div>
        )}
      </article>

      <aside className="space-y-3">
        <div className="label">Similar grants</div>
        {similar.length === 0 && (
          <div className="text-sm text-slate-500">No neighbors yet.</div>
        )}
        {similar.map((s) => (
          <GrantCard key={s.grant.id} grant={s.grant} compact />
        ))}
      </aside>
    </div>
  );
}
