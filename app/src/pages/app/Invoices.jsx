import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import Plus from "icon:plus";
import { Empty, Loading, PageHead, StatusPill } from "../../components/app";
import { Field, Notice, TextInput } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { useRecords } from "../../lib/data";
import { createRecord, deleteRecord, updateRecord } from "../../lib/api";
import { addDays, download, gbp, niceDate, today } from "../../lib/format";
import { invoicePdf } from "../../lib/pdfs";

function nextNumber(items) {
  const max = items.reduce((m, i) => Math.max(m, parseInt(String(i.number).replace(/\D/g, ""), 10) || 0), 0);
  return `INV-${String(max + 1).padStart(3, "0")}`;
}

function downloadPdf(inv) {
  download(`${inv.number}.pdf`, invoicePdf(inv));
}

function InvoiceForm({ items, onCancel, onSaved }) {
  const { user } = useAuth();
  const [f, setF] = useState({ number: nextNumber(items), from_name: user.name || "", client: "", description: "", amount: "", issue_date: today(), due_date: addDays(today(), 14) });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const ref = useRef(null);
  useEffect(() => { ref.current?.focus(); ref.current?.scrollIntoView({ block: "center", behavior: "smooth" }); }, []);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (!f.client.trim()) errs.client = "Who is this invoice for?";
    if (f.amount === "" || Number(f.amount) <= 0) errs.amount = "Enter an amount above £0.";
    if (!f.due_date) errs.due_date = "Choose a due date.";
    if (!f.number.trim()) errs.number = "Add an invoice number.";
    setErrors(errs);
    setError("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await createRecord("invoices", { number: f.number.trim(), from_name: f.from_name.trim(), client: f.client.trim(), description: f.description.trim(), amount: Number(f.amount), issue_date: f.issue_date, due_date: f.due_date, status: "unpaid" });
      onSaved();
    } catch {
      setError("We couldn't save that invoice just now. Please try again.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="card mb-8 space-y-5 p-5 sm:p-7" aria-labelledby="inv-form-title">
      <h2 id="inv-form-title" className="text-2xl font-bold">New invoice</h2>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Client name" id="inv-client" error={errors.client}>
          <input ref={ref} id="inv-client" className="input" value={f.client} onChange={set("client")} aria-invalid={errors.client ? "true" : undefined} aria-describedby={errors.client ? "inv-client-err" : undefined} />
        </Field>
        <Field label="Invoice number" id="inv-number" error={errors.number}><TextInput id="inv-number" value={f.number} onChange={set("number")} error={errors.number} /></Field>
        <Field label="Amount (£)" id="inv-amount" error={errors.amount}><TextInput id="inv-amount" type="number" inputMode="decimal" step="0.01" min="0" value={f.amount} onChange={set("amount")} error={errors.amount} /></Field>
        <Field label="Your name or business name" id="inv-from"><TextInput id="inv-from" value={f.from_name} onChange={set("from_name")} /></Field>
        <Field label="Issue date" id="inv-issue"><TextInput id="inv-issue" type="date" value={f.issue_date} onChange={set("issue_date")} /></Field>
        <Field label="Due date" id="inv-due" error={errors.due_date}><TextInput id="inv-due" type="date" value={f.due_date} onChange={set("due_date")} error={errors.due_date} /></Field>
      </div>
      <Field label="What is it for?" id="inv-desc"><textarea id="inv-desc" rows={3} className="input" value={f.description} onChange={set("description")} /></Field>
      {error && <Notice tone="error">{error}</Notice>}
      <div className="flex flex-col gap-3 sm:flex-row">
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Create invoice"}</button>
        <button type="button" className="btn btn-ghost" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

export default function Invoices() {
  const inv = useRecords("invoices", "-created");
  const [params, setParams] = useSearchParams();
  const [show, setShow] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [confirmId, setConfirmId] = useState("");

  useEffect(() => {
    if (params.get("new")) { setShow(true); setParams({}, { replace: true }); }
  }, [params, setParams]);

  async function toggle(i) {
    setErr("");
    try {
      await updateRecord("invoices", i.id, { number: i.number, from_name: i.from_name || "", client: i.client, description: i.description || "", amount: Number(i.amount), issue_date: i.issue_date, due_date: i.due_date, status: i.status === "paid" ? "unpaid" : "paid" });
      inv.reload();
    } catch { setErr("We couldn't update that invoice just now. Please try again."); }
  }
  async function remove(id) {
    setErr("");
    try {
      await deleteRecord("invoices", id);
      setConfirmId("");
      setMsg("Invoice deleted.");
      inv.reload();
    } catch { setErr("We couldn't delete that invoice just now. Please try again."); }
  }

  const overdue = (i) => i.status !== "paid" && String(i.due_date).slice(0, 10) < today();

  return (
    <>
      <PageHead title="Invoices" text="Create an invoice, track who has paid, and download a PDF to send." action={<button type="button" className="btn btn-primary self-start" onClick={() => setShow(true)}><Plus width={18} height={18} aria-hidden="true" /> Create invoice</button>} />
      {show && <InvoiceForm items={inv.items} onCancel={() => setShow(false)} onSaved={() => { setShow(false); setMsg("Invoice created."); inv.reload(); }} />}
      <div aria-live="polite">{msg && <div className="mb-4"><Notice tone="success">{msg}</Notice></div>}{(err || inv.error) && <div className="mb-4"><Notice tone="error">{err || inv.error}</Notice></div>}</div>

      {inv.loading ? <Loading /> : inv.items.length === 0 ? (
        <Empty title="No invoices yet" text="Create your first invoice in under a minute."><button type="button" className="btn btn-primary btn-sm" onClick={() => setShow(true)}>Create invoice</button></Empty>
      ) : (
        <ul className="space-y-3">
          {inv.items.map((i) => (
            <li key={i.id} className="card flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2"><span className="font-display text-lg font-bold">{i.client}</span><StatusPill status={i.status} />{overdue(i) && <span className="pill bg-red-100 text-red-900">Overdue</span>}</p>
                <p className="mt-1 text-sm text-muted">{i.number} · Due {niceDate(i.due_date)}</p>
              </div>
              <div className="flex flex-wrap items-center gap-3 sm:justify-end">
                <p className="num mr-2 font-display text-2xl font-bold">{gbp(i.amount)}</p>
                {confirmId === i.id ? (
                  <><button type="button" className="btn btn-danger btn-sm" onClick={() => remove(i.id)}>Delete it</button><button type="button" className="btn btn-ghost btn-sm" onClick={() => setConfirmId("")}>Keep</button></>
                ) : (
                  <>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => toggle(i)}>{i.status === "paid" ? "Mark unpaid" : "Mark paid"}</button>
                    <button type="button" className="btn btn-primary btn-sm" onClick={() => downloadPdf(i)}>Download PDF</button>
                    <button type="button" className="btn btn-danger btn-sm" onClick={() => setConfirmId(i.id)}>Delete<span className="sr-only"> invoice {i.number}</span></button>
                  </>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
