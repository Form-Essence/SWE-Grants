import { useEffect, useState } from "react";
import GrantCard from "@/components/GrantCard";
import { listBookmarks, type Grant } from "@/lib/api";

export default function BookmarksPage() {
  const [items, setItems] = useState<Grant[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listBookmarks()
      .then((r) => setItems(r.items))
      .catch((e) => setError(String(e)));
  }, []);

  return (
    <section className="space-y-4">
      <h1 className="text-xl font-semibold">Bookmarks</h1>
      {error && <div className="card p-3 text-foreground">{error}</div>}
      {items && items.length === 0 && (
        <div className="card p-8 text-center text-muted-foreground">
          No bookmarks yet. Star a grant from its detail page.
        </div>
      )}
      <div className="space-y-3">
        {items?.map((g) => <GrantCard key={g.id} grant={g} />)}
      </div>
    </section>
  );
}
