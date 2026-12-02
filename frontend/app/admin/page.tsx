"use client";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, PageTitle, RequireSignIn } from "@/components/ui";
import { api, fmtDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSession } from "@/lib/session";

function Admin() {
  const { t } = useI18n();
  const { me } = useSession();
  const [queue, setQueue] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [member, setMember] = useState({ member_ref: "", email: "" });
  const [role, setRole] = useState({ username: "", role: "special_master", trustee_of: "church", public_name: "" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState<any>(null);

  const load = useCallback(() => {
    api("/admin/publish-queue").then(setQueue).catch(setErr);
    api("/board/reports").then(setReports).catch(() => {});
  }, []);
  useEffect(load, [load]);

  if (me?.role !== "admin") return <p>Administrators only.</p>;
  const decide = async (id: string, approve: boolean) => { await api(`/admin/publish-queue/${id}`, { method: "POST", json: { approve } }); load(); };
  const addMember = async (e: React.FormEvent) => {
    e.preventDefault();
    try { const r = await api("/admin/church-members", { method: "POST", json: member }); setMsg(r.linked_existing_account ? "Member added and account upgraded." : "Member added."); }
    catch (x) { setErr(x); }
  };
  const setUserRole = async (e: React.FormEvent) => {
    e.preventDefault();
    try { await api("/admin/roles", { method: "POST", json: { ...role, public_name: role.public_name || null } }); setMsg("Role updated."); }
    catch (x) { setErr(x); }
  };

  return (
    <div className="space-y-4">
      <PageTitle>{t("admin.title")}</PageTitle>
      <ErrorNote error={err} />{msg && <p className="card bg-green-50">{msg}</p>}
      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">{t("admin.queue")} ({queue.length})</h2>
        {queue.map((q) => (
          <div key={q.id} className="border-b last:border-0 py-2">
            <p className="text-xs uppercase text-black/60">{q.kind} · from {q.agent} · waiting since {fmtDate(q.waiting_since)} · alerts {q.alerts_sent}</p>
            <strong>{q.title}</strong>
            <p className="text-sm whitespace-pre-wrap">{q.body}</p>
            <div className="flex gap-2 mt-1">
              <button className="btn btn-primary text-xs" onClick={() => decide(q.id, true)}>Approve</button>
              <button className="btn btn-ghost text-xs" onClick={() => decide(q.id, false)}>Reject</button>
            </div>
          </div>
        ))}
      </section>
      <section className="card">
        <h2 className="font-serif font-bold text-navy mb-2">Board reports ({reports.length})</h2>
        {reports.map((r) => <p key={r.id} className="text-sm">{r.reason} · post {r.post_id.slice(0, 8)}</p>)}
      </section>
      <form onSubmit={addMember} className="card grid gap-2 sm:grid-cols-3">
        <h2 className="font-serif font-bold text-navy sm:col-span-3">Church member list</h2>
        <input className="input" placeholder="Member ID" required value={member.member_ref} onChange={(e) => setMember({ ...member, member_ref: e.target.value })} />
        <input className="input" type="email" placeholder="Email" required value={member.email} onChange={(e) => setMember({ ...member, email: e.target.value })} />
        <button className="btn btn-primary">Add</button>
      </form>
      <form onSubmit={setUserRole} className="card grid gap-2 sm:grid-cols-2">
        <h2 className="font-serif font-bold text-navy sm:col-span-2">Staff roles</h2>
        <input className="input" placeholder="Username" required value={role.username} onChange={(e) => setRole({ ...role, username: e.target.value })} />
        <select className="input" value={role.role} onChange={(e) => setRole({ ...role, role: e.target.value })}>
          {["special_master", "moderator", "deacon", "admin", "member", "user"].map((r) => <option key={r}>{r}</option>)}
        </select>
        {role.role === "special_master" && (
          <>
            <select className="input" value={role.trustee_of} onChange={(e) => setRole({ ...role, trustee_of: e.target.value })}>
              <option value="church">Trustee of the Church of the Living God</option>
              <option value="court_of_record">Trustee of A Court of Record</option>
            </select>
            <input className="input" placeholder="Public name (blank = anonymous)" value={role.public_name} onChange={(e) => setRole({ ...role, public_name: e.target.value })} />
          </>
        )}
        <button className="btn btn-primary sm:col-span-2">Save</button>
      </form>
    </div>
  );
}

// Guides written by Roz / GRAM's agents stay unpublished until approved here (2026-12-01).
function GuideReview() {
  const [rows, setRows] = useState<any[]>([]);
  const load = useCallback(() => { api("/admin/guides").then(setRows).catch(() => {}); }, []);
  useEffect(load, [load]);
  const set = async (slug: string, published: boolean) => { await api(`/admin/guides/${slug}`, { method: "POST", json: { published } }); load(); };
  if (rows.length === 0) return null;
  return (
    <section className="card space-y-2 mt-4">
      <h2 className="font-serif font-bold text-navy">Guides</h2>
      {rows.map((g) => (
        <details key={g.slug} className="border-t border-navy/10 pt-2">
          <summary className="cursor-pointer">{g.published ? "✓ " : ""}{g.title} ({g.jurisdiction || "all"})</summary>
          <pre className="whitespace-pre-wrap text-sm">{g.body}</pre>
          <ol className="text-sm list-decimal pl-5">{(g.steps || []).map((st: any, i: number) => <li key={i}><strong>{st.title}</strong> {st.body}</li>)}</ol>
          <button className="btn btn-primary text-sm mt-1" onClick={() => set(g.slug, !g.published)}>{g.published ? "Unpublish" : "Approve and publish"}</button>
        </details>
      ))}
    </section>
  );
}

export default function Page() { return <RequireSignIn><Admin /><GuideReview /></RequireSignIn>; }
