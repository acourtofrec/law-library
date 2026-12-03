"use client";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { isNativeApp, scanToPdf } from "@/lib/native";
import { useI18n } from "@/lib/i18n";

/** Chunked, resumable upload: if the phone loses signal, it continues from the server's position. */
async function uploadFile(file: File, matterId: string, onProgress: (p: number) => void) {
  const init = await api("/documents/upload", { method: "POST", json: { matter_id: matterId, filename: file.name, total_bytes: file.size } });
  let offset = 0;
  const size = init.chunk_bytes;
  while (offset < file.size) {
    const chunk = file.slice(offset, offset + size);
    try {
      const r = await fetch(`/api/v1/documents/upload/${init.upload_id}?offset=${offset}`, {
        method: "PUT", body: chunk, credentials: "include", headers: { "Content-Type": "application/octet-stream" },
      });
      if (r.status === 409) { offset = (await r.json()).detail.received_bytes; continue; }
      if (!r.ok) throw new Error(`Upload failed (${r.status})`);
      offset = (await r.json()).received_bytes;
      onProgress(Math.round((offset / file.size) * 100));
    } catch (e) {
      await new Promise((res) => setTimeout(res, 3000));   // wait for signal, then resume
      const s = await api(`/documents/upload/${init.upload_id}`);
      offset = s.received_bytes;
    }
  }
  return api(`/documents/upload/${init.upload_id}/complete`, { method: "POST" });
}

function MatterView() {
  const { t } = useI18n();
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<any>(null);
  const [opts, setOpts] = useState<any[]>([]);
  const [progress, setProgress] = useState<number | null>(null);
  const [err, setErr] = useState<any>(null);

  const load = useCallback(() => {
    api(`/matters/${id}`).then(setM).catch(setErr);
    api(`/matters/${id}/options`).then(setOpts).catch(() => {});
  }, [id]);
  useEffect(load, [load]);

  const mark = async (itemId: string, state: string) => {
    await api(`/matters/${id}/checklist/${itemId}`, { method: "PATCH", json: { state } }); load();
  };
  const onFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (!f) return;
    setErr(null); setProgress(0);
    try { await uploadFile(f, id, setProgress); load(); } catch (x) { setErr(x); } finally { setProgress(null); e.target.value = ""; }
  };
  const scan = async () => {
    setErr(null);
    try {
      const pdf = await scanToPdf();
      if (!pdf) return;
      setProgress(0);
      await uploadFile(pdf, id, setProgress);
      load();
    } catch (x) { setErr(x); } finally { setProgress(null); }
  };
  const evaluate = async () => { await api(`/matters/${id}/evaluate`, { method: "POST" }); load(); };
  const choose = async (optId: string) => { try { await api(`/matters/${id}/options/${optId}/select`, { method: "POST" }); load(); } catch {} };
  const referral = async () => {
    await api("/referrals", { method: "POST", json: { matter_id: id, area: "civil_rights" } });
    alert("Request received. You will be notified when your attorney briefing is ready.");
  };

  if (!m) return <ErrorNote error={err} />;
  return (
    <div className="space-y-4">
      <PageTitle>{m.title}</PageTitle>
      <p className="text-sm">{m.status.replace("_", " ")} · {t("matters.deleteafter")} {fmtDate(m.delete_after)}</p>
      <ErrorNote error={err} />

      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">{t("matters.checklist")}</h2>
        {m.checklist.length === 0 && <p className="text-sm">GRAM is preparing your checklist. You will be notified.</p>}
        {m.checklist.map((c: any) => (
          <div key={c.id} className="border-b last:border-0 py-2 text-sm">
            <p className="font-medium">{c.name}{c.rule ? <span className="text-black/60"> — {c.rule}</span> : null}</p>
            {c.where && <p className="text-black/70">{c.where}</p>}
            <div className="flex gap-1 mt-1">
              {[["have", "I have it"], ["can_get", "I can get it"], ["need", "I need help"]].map(([s, label]) => (
                <button key={s} onClick={() => mark(c.id, s)} className={`btn text-xs ${c.state === s ? "btn-primary" : "btn-ghost"}`}>{label}</button>
              ))}
            </div>
          </div>
        ))}
      </section>

      <section className="card space-y-2">
        <h2 className="font-serif font-bold text-navy">{t("matters.documents")}</h2>
        {m.documents.map((d: any) => (
          <div key={d.id} className="text-sm flex justify-between gap-2 border-b last:border-0 py-1">
            <div>
              <a className="underline" href={`/api/v1/documents/${d.id}/download`}>{d.filename}</a> · {d.stage.replace("_", " ")}{d.ocr === "done" ? " · text read" : d.ocr === "pending" ? " · reading text…" : ""}
              {d.tool_created && <p className="text-xs text-amber-800">{t("matters.toolnotice")}</p>}
            </div>
          </div>
        ))}
        <label className="btn btn-ghost cursor-pointer">
          {progress === null ? t("matters.upload") : `${progress}%`}
          <input type="file" className="hidden" onChange={onFile} disabled={progress !== null} accept=".pdf,.jpg,.jpeg,.png,.doc,.docx,.txt" />
        </label>
        {isNativeApp() && <button className="btn btn-ghost ml-2" onClick={scan} disabled={progress !== null}>📷 Scan papers</button>}
        {["checklist", "uploads"].includes(m.status) && <button className="btn btn-primary ml-2" onClick={evaluate}>{t("matters.evaluate")}</button>}
      </section>

      {opts.length > 0 && (
        <section className="card">
          <h2 className="font-serif font-bold text-navy mb-2">{t("matters.options")}</h2>
          {opts.map((o) => (
            <button key={o.id} onClick={() => choose(o.id)} className={`w-full text-left border rounded-lg p-3 mb-2 hover:border-gold ${o.selected ? "border-gold bg-gold/10" : ""}`}>
              <p className="text-xs uppercase text-black/60">{o.group}</p>
              <p className="font-medium">{o.title} {o.recommended && <span className="text-xs text-green-800">· {t("matters.recommended")}</span>}</p>
              {o.rule && <p className="text-xs">{o.rule}</p>}
              {o.reason && <p className="text-xs text-black/70">{o.reason}</p>}
            </button>
          ))}
        </section>
      )}

      <button className="btn btn-ghost" onClick={referral}>{t("matters.referral")}</button>
    </div>
  );
}

export default function Page() { return <RequireSignIn><MatterView /></RequireSignIn>; }
