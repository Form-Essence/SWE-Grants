export type Grant = {
  id: string;
  source: string;
  source_id: string;
  title: string;
  summary?: string | null;
  description?: string | null;
  agency?: string | null;
  funder_type: string;
  domains: string[];
  eligible_applicants: string[];
  min_amount?: number | null;
  max_amount?: number | null;
  currency: string;
  deadline?: string | null;
  opens_at?: string | null;
  url?: string | null;
  language: string;
  status: string;
};

export type SearchHit = {
  grant: Grant;
  score: number;
  fts_rank?: number | null;
  vec_distance?: number | null;
  snippet?: string | null;
};

export type SearchResponse = {
  query: string;
  total: number;
  hits: SearchHit[];
};

export type Facets = {
  sources: string[];
  funder_types: string[];
  languages: string[];
  statuses: string[];
  domains: [string, number][];
  eligible_applicants: [string, number][];
};

export type SourceStatus = {
  name: string;
  records: number;
  last_run?: string;
  ok?: boolean | null;
  inserted?: number;
  updated?: number;
  error?: string | null;
};

export type SourcesResponse = {
  sources: SourceStatus[];
  total_grants: number;
  embedder: string;
};

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${text.slice(0, 200)}`);
  }
  return res.json();
}

export type SearchPayload = {
  q: string;
  sources?: string[];
  funder_types?: string[];
  domains?: string[];
  eligible_applicants?: string[];
  statuses?: string[];
  languages?: string[];
  deadline_before?: string;
  deadline_after?: string;
  min_amount?: number;
  max_amount?: number;
  limit?: number;
};

export async function search(payload: SearchPayload): Promise<SearchResponse> {
  return json(
    await fetch("/api/search", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}

export async function getGrant(id: string): Promise<Grant> {
  return json(await fetch(`/api/grants/${encodeURIComponent(id)}`));
}

export async function similarGrants(
  id: string,
): Promise<{ items: { grant: Grant; vec_distance: number }[] }> {
  return json(await fetch(`/api/grants/${encodeURIComponent(id)}/similar`));
}

export async function getFacets(): Promise<Facets> {
  return json(await fetch("/api/facets"));
}

export async function getSources(): Promise<SourcesResponse> {
  return json(await fetch("/api/sources"));
}

export async function listCustom(): Promise<{ items: Grant[] }> {
  return json(await fetch("/api/custom"));
}

export async function createCustom(payload: Partial<Grant>): Promise<Grant> {
  return json(
    await fetch("/api/custom", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}

export async function updateCustom(
  id: string,
  payload: Partial<Grant>,
): Promise<Grant> {
  return json(
    await fetch(`/api/custom/${encodeURIComponent(id)}`, {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}

export async function deleteCustom(id: string): Promise<void> {
  const res = await fetch(`/api/custom/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!res.ok && res.status !== 204)
    throw new Error(`${res.status} ${res.statusText}`);
}

export async function bookmark(id: string): Promise<void> {
  await fetch(`/api/bookmarks/${encodeURIComponent(id)}`, { method: "POST" });
}

export async function unbookmark(id: string): Promise<void> {
  await fetch(`/api/bookmarks/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export async function listBookmarks(): Promise<{ items: Grant[] }> {
  return json(await fetch("/api/bookmarks"));
}

export async function triggerIngest(): Promise<{ ok: boolean }> {
  return json(await fetch("/api/admin/ingest", { method: "POST" }));
}
