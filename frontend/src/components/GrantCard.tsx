import { useState } from "react";
import { Link } from "react-router-dom";
import { bookmark, unbookmark, type Grant } from "@/lib/api";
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
  showBookmark?: boolean;
};

const toneClass: Record<string, string> = {
  ok: "text-muted-foreground",
  warn: "text-foreground font-medium",
  late: "text-foreground font-semibold underline decoration-border underline-offset-2",
  none: "text-muted-foreground",
};

export default function GrantCard({
  grant,
  score,
  snippet,
  compact,
  showBookmark,
}: GrantCardProps) {
  const dl = deadlineInfo(grant.deadline);
  const [bookmarked, setBookmarked] = useState(() => {
    const stored = JSON.parse(localStorage.getItem("bookmarks") || "[]") as string[];
    return stored.includes(grant.id);
  });
  const [bookmarking, setBookmarking] = useState(false);

  const toggleBookmark = async () => {
    const stored = new Set<string>(
      JSON.parse(localStorage.getItem("bookmarks") || "[]"),
    );
    const next = !bookmarked;

    setBookmarking(true);
    setBookmarked(next);
    if (next) stored.add(grant.id);
    else stored.delete(grant.id);
    localStorage.setItem("bookmarks", JSON.stringify([...stored]));

    try {
      if (next) await bookmark(grant.id);
      else await unbookmark(grant.id);
    } catch {
      setBookmarked(!next);
      if (next) stored.delete(grant.id);
      else stored.add(grant.id);
      localStorage.setItem("bookmarks", JSON.stringify([...stored]));
    } finally {
      setBookmarking(false);
    }
  };

  return (
    <article className="card p-4 transition-colors hover:border-primary">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link to={`/grants/${encodeURIComponent(grant.id)}`} className="block hover:underline">
            <h3 className="truncate font-semibold leading-snug">
              {grant.title}
            </h3>
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span className="chip">{sourceLabel(grant.source)}</span>
            {grant.agency && grant.agency !== sourceLabel(grant.source) && (
              <span>{grant.agency}</span>
            )}
            <span>·</span>
            <span className={toneClass[dl.tone]}>{dl.label}</span>
            {grant.deadline && (
              <span className="text-muted-foreground/70">({formatDate(grant.deadline)})</span>
            )}
          </div>
        </div>
        <div className="text-right text-xs text-muted-foreground shrink-0">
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
          className="mt-2 text-sm text-muted-foreground line-clamp-3"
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
      {(showBookmark || grant.url) && (
        <div className="mt-3 flex justify-end gap-2">
          {showBookmark && (
            <button className="btn-ghost" disabled={bookmarking} onClick={toggleBookmark}>
              {bookmarked ? "bookmarked" : "bookmark"}
            </button>
          )}
          {grant.url && (
            <a className="btn-primary" href={grant.url} target="_blank" rel="noreferrer">
              Open URL ↗
            </a>
          )}
        </div>
      )}
    </article>
  );
}
