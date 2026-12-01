// Calls the backend at /api/v1 on the same domain (cookie sign-in).
// A 402 answer opens the tier-choice screen (paywalls P1-P5) anywhere on the site.

export class ApiError extends Error {
  status: number;
  detail: any;
  constructor(status: number, detail: any) {
    super(typeof detail === "string" ? detail : detail?.message || `Error ${status}`);
    this.status = status;
    this.detail = detail;
  }
}

export async function api<T = any>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = opts;
  const res = await fetch(`/api/v1${path}`, {
    credentials: "include",
    headers: { ...(json !== undefined ? { "Content-Type": "application/json" } : {}), ...(headers || {}) },
    body: json !== undefined ? JSON.stringify(json) : (rest as any).body,
    ...rest,
  });
  if (res.status === 204) return undefined as T;
  const type = res.headers.get("content-type") || "";
  const data = type.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const detail = (data as any)?.detail ?? data;
    if (res.status === 402 && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("paywall", { detail }));
    }
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export const money = (cents?: number | null) =>
  cents == null ? "" : cents === 0 ? "Free" : `$${(cents / 100).toFixed(2)}`;

export const fmtDate = (d?: string | null) => {
  if (!d) return "";
  // A plain date (2026-06-30) is a calendar day, not a moment: don't shift it by time zone.
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(d);
  const date = m ? new Date(+m[1], +m[2] - 1, +m[3]) : new Date(d);
  return date.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
};
