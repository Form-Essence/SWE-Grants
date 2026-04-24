import { useEffect, useState } from "react";
import {
  getSources,
  triggerIngest,
  type SourcesResponse,
} from "@/lib/api";
import { sourceLabel } from "@/lib/format";

export default function SourcesPage() {
  const [data, setData] = useState<SourcesResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const refresh = async () => setData(await getSources());
  useEffect(() => {
    void refresh();
  }, []);

  const onIngest = async () => {
    setBusy(true);
    setMsg(null);
    try {
      await triggerIngest();
      setMsg("Ingest queued. Counts will update once it finishes.");
    } catch (e) {
      setMsg(String(e));
    } finally {
      setBusy(false);
    }
  };

  if (!data) return <div className="p-4 text-muted-foreground">loading…</div>;

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h1 className="text-xl font-semibold">Sources</h1>
          <p className="text-sm text-muted-foreground">
            {data.total_grants.toLocaleString()} grants · embedder:{" "}
            <code className="text-xs">{data.embedder}</code>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button className="btn-ghost" onClick={() => refresh()}>
            Refresh
          </button>
          <button className="btn-primary" disabled={busy} onClick={onIngest}>
            {busy ? "Queuing…" : "Run ingest now"}
          </button>
        </div>
      </div>
      {msg && <div className="card p-3 text-sm">{msg}</div>}

      <div className="card overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-muted text-left">
            <tr>
              <th className="p-3">Source</th>
              <th className="p-3 text-right">Records</th>
              <th className="p-3">Last run</th>
              <th className="p-3 text-right">+new</th>
              <th className="p-3 text-right">~upd</th>
              <th className="p-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {data.sources.map((s) => (
              <tr key={s.name} className="border-t border-border">
                <td className="p-3 font-medium">{sourceLabel(s.name)}</td>
                <td className="p-3 text-right tabular-nums">
                  {s.records.toLocaleString()}
                </td>
                <td className="p-3 text-muted-foreground text-xs">
                  {s.last_run ? new Date(s.last_run).toLocaleString() : "—"}
                </td>
                <td className="p-3 text-right tabular-nums">{s.inserted ?? "—"}</td>
                <td className="p-3 text-right tabular-nums">{s.updated ?? "—"}</td>
                <td className="p-3">
                  {s.ok === true && (
                    <span className="chip bg-muted text-muted-foreground border-transparent">
                      ok
                    </span>
                  )}
                  {s.ok === false && (
                    <span
                      className="chip bg-primary text-primary-foreground border-transparent"
                      title={s.error ?? ""}
                    >
                      error
                    </span>
                  )}
                  {s.ok == null && <span className="chip">never run</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
