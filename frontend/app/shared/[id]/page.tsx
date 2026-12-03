"use client";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";

// A folder another member has shared with you. View and download only; every look is shown to them.
function Shared() {
  const { id } = useParams<{ id: string }>();
  const [f, setF] = useState<any>(null);
  const [err, setErr] = useState<any>(null);
  useEffect(() => {
    fetch(`/api/v1/sharing/shared/${id}`, { credentials: "include" })
      .then(async (r) => (r.ok ? setF(await r.json()) : setErr(new Error((await r.json()).detail))))
      .catch(setErr);
  }, [id]);
  const download = async (docId: string, name: string) => {
    const r = await fetch(`/api/v1/sharing/shared/${id}/documents/${docId}`, { credentials: "include" });
    if (!r.ok) { setErr(new Error((await r.json()).detail)); return; }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await r.blob()); a.download = name; a.click();
  };
  if (err) return <ErrorNote error={err} />;
  if (!f) return null;
  return (
    <div className="space-y-4">
      <PageTitle>{f.owner}'s files</PageTitle>
      <p className="text-sm">{f.mode === "one_time" ? `One viewing session${f.expires_at ? `, open until ${new Date(f.expires_at).toLocaleTimeString()}` : ""}.` : "Shared until they take it back."} View and download only.</p>
      {f.matters.map((m: any) => (
        <section key={m.id} className="card">
          <h2 className="font-serif font-bold text-navy">{m.title}</h2>
          <ul className="text-sm mt-1 space-y-1">
            {m.documents.map((d: any) => <li key={d.id}><button className="underline" onClick={() => download(d.id, d.filename)}>{d.filename}</button> <span className="text-xs text-black/60">({d.stage})</span></li>)}
            {m.documents.length === 0 && <li className="text-black/60">No files.</li>}
          </ul>
        </section>
      ))}
    </div>
  );
}
export default function Page() { return <RequireSignIn><Shared /></RequireSignIn>; }
