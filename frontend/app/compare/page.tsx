"use client";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api } from "@/lib/api";

// Two editions of a statute or regulation, with the differences marked line by line.
function diff(a: string[], b: string[]) {
  const m = a.length, n = b.length;
  const L = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = m - 1; i >= 0; i--) for (let j = n - 1; j >= 0; j--) L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out: { t: "same" | "del" | "add"; s: string }[] = [];
  let i = 0, j = 0;
  while (i < m && j < n) {
    if (a[i] === b[j]) { out.push({ t: "same", s: a[i] }); i++; j++; }
    else if (L[i + 1][j] >= L[i][j + 1]) out.push({ t: "del", s: a[i++] });
    else out.push({ t: "add", s: b[j++] });
  }
  while (i < m) out.push({ t: "del", s: a[i++] });
  while (j < n) out.push({ t: "add", s: b[j++] });
  return out;
}

function Compare() {
  const sp = useSearchParams();
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  useEffect(() => { api(`/research/compare?a=${sp.get("a")}&b=${sp.get("b")}`).then(setR).catch(setErr); }, [sp]);
  if (err) return <ErrorNote error={err} />;
  if (!r) return null;
  const lines = diff(r.b.text.split(/\n+/).slice(0, 1500), r.a.text.split(/\n+/).slice(0, 1500));
  return (
    <div className="space-y-3">
      <PageTitle>Compare editions</PageTitle>
      <p className="text-sm"><span className="bg-red-100 px-1 line-through">Removed</span> from {r.b.edition} · <span className="bg-green-100 px-1">Added</span> in {r.a.edition}</p>
      <div className="card text-sm space-y-1">
        {lines.map((l, k) => <p key={k} className={l.t === "add" ? "bg-green-100" : l.t === "del" ? "bg-red-100 line-through" : ""}>{l.s}</p>)}
      </div>
    </div>
  );
}
export default function Page() { return <RequireSignIn><Suspense><Compare /></Suspense></RequireSignIn>; }
