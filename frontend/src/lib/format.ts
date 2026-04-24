export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function deadlineInfo(
  iso: string | null | undefined,
): { label: string; tone: "ok" | "warn" | "late" | "none" } {
  if (!iso) return { label: "no deadline", tone: "none" };
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return { label: iso, tone: "none" };
  const days = Math.ceil((d.getTime() - Date.now()) / (1000 * 60 * 60 * 24));
  if (days < 0) return { label: `closed ${-days}d ago`, tone: "late" };
  if (days <= 14) return { label: `${days}d left`, tone: "warn" };
  return { label: `${days}d left`, tone: "ok" };
}

export function formatAmount(
  min: number | null | undefined,
  max: number | null | undefined,
  currency: string,
): string {
  const fmt = (n: number) =>
    new Intl.NumberFormat(undefined, {
      maximumFractionDigits: 0,
    }).format(n);
  if (min == null && max == null) return "—";
  if (min != null && max != null)
    return `${fmt(min)}–${fmt(max)} ${currency}`;
  if (max != null) return `up to ${fmt(max)} ${currency}`;
  return `from ${fmt(min!)} ${currency}`;
}

export function sourceLabel(source: string): string {
  if (source.startsWith("gdp:")) {
    const agency = source.slice(4);
    return (
      {
        vinnova: "Vinnova",
        formas: "Formas",
        forte: "Forte",
        vr: "Vetenskapsrådet",
        energimyndigheten: "Energimyndigheten",
      } as Record<string, string>
    )[agency] ?? agency;
  }
  return (
    {
      kulturradet: "Kulturrådet",
      tillvaxtverket: "Tillväxtverket",
      almi: "Almi",
      ki_foundations: "KI A–Ö foundations",
      custom: "Custom",
    } as Record<string, string>
  )[source] ?? source;
}
