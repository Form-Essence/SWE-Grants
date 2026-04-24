import { Link } from "react-router-dom";
import type { Grant } from "@/lib/api";
import {
  deadlineInfo,
  formatAmount,
  formatDate,
  sourceLabel,
} from "@/lib/format";

export type GrantCardProps = {
  grant: Grant;
  score?: number;
  snippet?: string | null;
  compact?: boolean;
};

const toneClass: Record<string, string> = {
  ok: "text-emerald-600 dark:text-emerald-400",
  warn: "text-amber-600 dark:text-amber-400",
  late: "text-rose-600 dark:text-rose-400",
  none: "text-slate-500",
};

export default function GrantCard({ grant, score, snippet, compact }: GrantCardProps) {
  const dl = deadlineInfo(grant.deadline);
  return (
    <Link to={`/grants/${encodeURIComponent(grant.id)}`} className="block">
      <article className="card p-4 hover:border-swe-blue transition-colors">
        <header className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="font-semibold leading-snug truncate">
              {grant.title}
            </h3>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
              <span className="chip">{sourceLabel(grant.source)}</span>
              {grant.agency && grant.agency !== sourceLabel(grant.source) && (
                <span>{grant.agency}</span>
              )}
              <span>·</span>
              <span className={toneClass[dl.tone]}>{dl.label}</span>
              {grant.deadline && (
                <span className="text-slate-400">({formatDate(grant.deadline)})</span>
              )}
            </div>
          </div>
          <div className="text-right text-xs text-slate-500 shrink-0">
            <div>{formatAmount(grant.min_amount, grant.max_amount, grant.currency)}</div>
            {score != null && score > 0 && (
              <div className="mt-1 text-[10px] uppercase tracking-wider">
                match {score.toFixed(3)}
              </div>
            )}
          </div>
        </header>
        {!compact && (snippet || grant.summary) && (
          <p
            className="mt-2 text-sm text-slate-600 dark:text-slate-300 line-clamp-3"
            dangerouslySetInnerHTML={{
              __html: snippet || (grant.summary ?? ""),
            }}
          />
        )}
        {!compact && grant.domains.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1">
            {grant.domains.slice(0, 6).map((d) => (
              <span key={d} className="chip text-[11px]">
                {d}
              </span>
            ))}
          </div>
        )}
      </article>
    </Link>
  );
}
