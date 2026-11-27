import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import Plus from "icon:plus";
import { Empty, Loading, PageHead, StatusPill } from "../../components/app";
import DocLink from "../../components/DocLink";
import { Field, Notice, TextInput } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { pb } from "../../lib/pb";
import { useRecords } from "../../lib/data";
import { INCOME_CATEGORIES, EXPENSE_CATEGORIES, categoriesFor, guessCategory } from "../../lib/categories";
import { day, gbp, niceDate, today } from "../../lib/format";

const blank = (type = "expense") => ({ id: "", type, date: today(), description: "", amount: "", vat: "", category: categoriesFor(type)[categoriesFor(type).length - 1], status: "confirmed" });

function TxForm({ initial, onCancel, onSaved }) {
  const { user } = useAuth();
  const [f, setF] = useState(initial);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [file, setFile] = useState(null);
  const ref = useRef(null);
  useEffect(() => { ref.current?.focus(); ref.current?.scrollIntoView({ block: "center", behavior: "smooth" }); }, []);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));

  const [fileError, setFileError] = useState("");
  function pickFile(x) {
    setFileError("");
    if (!x) return setFile(null);
    if (!["application/pdf", "image/jpeg", "image/png"].includes(x.type)) { setFile(null); return setFileError("Please choose a PDF, JPG or PNG file."); }
    if (x.size > 10 * 1024 * 1024) { setFile(null); return setFileError("That file is over 10 MB. Please choose a smaller one."); }
    setFile(x);
  }

  function setType(type) {
    setF((s) => ({ ...s, type, category: categoriesFor(type).includes(s.category) ? s.category : categoriesFor(type)[0] }));
  }

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (!f.description.trim()) errs.description = "Add a short description.";
    if (!f.date) errs.date = "Choose a date.";
    if (f.amount === "" || Number(f.amount) <= 0) errs.amount = "Enter an amount above £0.";
    if (f.vat !== "" && Number(f.vat) < 0) errs.vat = "VAT can't be negative.";
    setErrors(errs);
    setError("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    const data = {
      type: f.type,
      date: f.date,
      description: f.description.trim(),
      amount: Number(f.amount),
      vat: f.vat === "" ? 0 : Number(f.vat),
      category: f.category,
      status: f.status,
    };
    try {
      if (file) {
        const body = new FormData();
        body.append("owner", user.id);
        body.append("name", f.description.trim().slice(0, 200));
        body.append("file", file);
        const doc = await pb.collection("documents").create(body, { requestKey: null });
        data.document = doc.id;
      }
      if (f.id) await pb.collection("transactions").update(f.id, data, { requestKey: null });
      else await pb.collection("transactions").create({ ...data, owner: user.id }, { requestKey: null });
      onSaved();
    } catch {
      setError("We couldn't save that just now. Please try again.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="card mb-8 space-y-5 p-5 sm:p-7" aria-labelledby="tx-form-title">
      <h2 id="tx-form-title" className="text-2xl font-bold">{f.id ? "Edit transaction" : f.type === "income" ? "Add income" : "Add expense"}</h2>
      <fieldset>
        <legend className="label">Type</legend>
        <div className="inline-flex rounded-full border border-navy-200 p-1">
          {["income", "expense"].map((t) => (
            <label key={t} className={`flex min-h-10 cursor-pointer items-center rounded-full px-5 font-semibold has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-mint-500 ${f.type === t ? "bg-navy-900 text-white" : ""}`}>
              <input type="radio" name="type" value={t} checked={f.type === t} onChange={() => setType(t)} className="sr-only" />
              {t === "income" ? "Income" : "Expense"}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Description" id="tx-desc" error={errors.description}>
          <input ref={ref} id="tx-desc" className="input" value={f.description} aria-invalid={errors.description ? "true" : undefined} aria-describedby={errors.description ? "tx-desc-err" : undefined}
            onChange={(e) => { const v = e.target.value; setF((s) => ({ ...s, description: v, category: s.type === "expense" && !f.id && s.category === guessCategory(s.description) ? guessCategory(v) : s.category })); }} />
        </Field>
        <Field label="Date" id="tx-date" error={errors.date}><TextInput id="tx-date" type="date" value={f.date} onChange={set("date")} error={errors.date} /></Field>
        <Field label="Amount (£)" id="tx-amount" error={errors.amount}><TextInput id="tx-amount" type="number" inputMode="decimal" step="0.01" min="0" value={f.amount} onChange={set("amount")} error={errors.amount} /></Field>
        <Field label="VAT included (£)" id="tx-vat" error={errors.vat} help="Leave blank if there's none."><TextInput id="tx-vat" type="number" inputMode="decimal" step="0.01" min="0" value={f.vat} onChange={set("vat")} error={errors.vat} help="Leave blank if there's none." /></Field>
        <Field label="Category" id="tx-cat">
          <select id="tx-cat" className="input" value={f.category} onChange={set("category")}>{categoriesFor(f.type).map((c) => <option key={c}>{c}</option>)}</select>
        </Field>
        <Field label="Status" id="tx-status">
          <select id="tx-status" className="input" value={f.status} onChange={set("status")}><option value="confirmed">Confirmed</option><option value="review">Needs review</option></select>
        </Field>
      </div>
      <Field label="Attach a receipt or invoice (optional)" id="tx-file" error={fileError} help={initial.document ? "This transaction already has a document. Choosing a file replaces it." : "PDF, JPG or PNG, up to 10 MB."}>
        <input id="tx-file" type="file" accept="application/pdf,image/jpeg,image/png" className="input py-2" onChange={(e) => pickFile(e.target.files?.[0])} />
      </Field>
      {error && <Notice tone="error">{error}</Notice>}
      <div className="flex flex-col gap-3 sm:flex-row">
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save transaction"}</button>
        <button type="button" className="btn btn-ghost" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

export default function Transactions() {
  const tx = useRecords("transactions", "-date,-created");
  const docs = useRecords("documents", "-created");
  const [params, setParams] = useSearchParams();
  const [form, setForm] = useState(null);
  const [filter, setFilter] = useState("all");
  const [catFilter, setCatFilter] = useState("all");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [confirmId, setConfirmId] = useState("");

  useEffect(() => {
    const add = params.get("add");
    if (add === "income" || add === "expense") {
      setForm(blank(add));
      setParams({}, { replace: true });
    }
  }, [params, setParams]);

  const docById = useMemo(() => Object.fromEntries(docs.items.map((d) => [d.id, d])), [docs.items]);
  const rows = tx.items.filter((t) => (filter === "all" || t.type === filter) && (catFilter === "all" || t.category === catFilter) && (!fromDate || day(t.date) >= fromDate) && (!toDate || day(t.date) <= toDate));
  const filtering = filter !== "all" || catFilter !== "all" || fromDate || toDate;
  const clearFilters = () => { setFilter("all"); setCatFilter("all"); setFromDate(""); setToDate(""); };

  async function remove(id) {
    setErr("");
    try {
      await pb.collection("transactions").delete(id, { requestKey: null });
      setMsg("Transaction deleted.");
      setConfirmId("");
      tx.reload();
    } catch {
      setErr("We couldn't delete that just now. Please try again.");
    }
  }

  async function confirm(t) {
    try {
      await pb.collection("transactions").update(t.id, { status: "confirmed" }, { requestKey: null });
      tx.reload();
    } catch {
      setErr("We couldn't update that just now. Please try again.");
    }
  }

  const edit = (t) => setForm({ id: t.id, type: t.type, date: day(t.date), description: t.description, amount: String(t.amount ?? ""), vat: t.vat ? String(t.vat) : "", category: t.category || categoriesFor(t.type)[0], status: t.status || "confirmed", document: t.document || "" });

  return (
    <>
      <PageHead
        title="Transactions"
        text="Everything you've earned and spent, in one list."
        action={
          <div className="flex gap-3">
            <button type="button" className="btn btn-primary btn-sm" onClick={() => setForm(blank("income"))}><Plus width={18} height={18} aria-hidden="true" /> Add income</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setForm(blank("expense"))}><Plus width={18} height={18} aria-hidden="true" /> Add expense</button>
          </div>
        }
      />
      {form && <TxForm key={form.id || form.type} initial={form} onCancel={() => setForm(null)} onSaved={() => { setForm(null); setMsg("Saved."); tx.reload(); }} />}
      <div aria-live="polite">{msg && <div className="mb-4"><Notice tone="success">{msg}</Notice></div>}{(err || tx.error) && <div className="mb-4"><Notice tone="error">{err || tx.error}</Notice></div>}</div>

      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filter transactions">
        {[["all", "All"], ["income", "Income"], ["expense", "Expenses"]].map(([v, l]) => (
          <button key={v} type="button" aria-pressed={filter === v} onClick={() => setFilter(v)} className={`min-h-11 rounded-full border px-5 font-semibold ${filter === v ? "border-navy-900 bg-navy-900 text-white" : "border-navy-200 bg-white hover:border-navy-900"}`}>{l}</button>
        ))}
      </div>
      <div className="mb-5 grid gap-4 sm:grid-cols-3">
        <div><label htmlFor="f-cat" className="label">Category</label><select id="f-cat" className="input" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}><option value="all">All categories</option>{[...INCOME_CATEGORIES, ...EXPENSE_CATEGORIES].map((c) => <option key={c}>{c}</option>)}</select></div>
        <div><label htmlFor="f-from" className="label">From</label><input id="f-from" type="date" className="input" value={fromDate} onChange={(e) => setFromDate(e.target.value)} /></div>
        <div><label htmlFor="f-to" className="label">To</label><input id="f-to" type="date" className="input" value={toDate} onChange={(e) => setToDate(e.target.value)} /></div>
      </div>
      {filtering && <p className="mb-4 text-sm text-muted">Showing {rows.length} of {tx.items.length}. <button type="button" className="font-semibold text-ink underline underline-offset-4" onClick={clearFilters}>Clear filters</button></p>}

      {tx.loading ? <Loading /> : rows.length === 0 ? (
        <Empty title={tx.items.length ? "Nothing matches that filter" : "No transactions yet"} text={tx.items.length ? "Try a different filter." : "Add income or an expense, or upload a receipt, and it will show up here."}>
          {!tx.items.length && <button type="button" className="btn btn-primary btn-sm" onClick={() => setForm(blank("income"))}>Add income</button>}
        </Empty>
      ) : (
        <>
          <div className="card hidden overflow-x-auto md:block">
            <table className="w-full text-left">
              <caption className="sr-only">Your transactions</caption>
              <thead className="bg-navy-50 text-sm text-navy-700">
                <tr>{["Date", "Type", "Description", "Amount", "VAT", "Category", "Document", "Status", ""].map((h, i) => <th key={i} scope="col" className={`px-4 py-3 font-bold ${h === "Amount" || h === "VAT" ? "text-right" : ""}`}>{h || <span className="sr-only">Actions</span>}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-navy-100">
                {rows.map((t) => (
                  <tr key={t.id}>
                    <td className="whitespace-nowrap px-4 py-3">{niceDate(t.date)}</td>
                    <td className="px-4 py-3 capitalize">{t.type}</td>
                    <td className="max-w-[14rem] px-4 py-3 font-semibold">{t.description}</td>
                    <td className="num whitespace-nowrap px-4 py-3 text-right font-bold">{t.type === "income" ? "+" : "−"}{gbp(t.amount)}</td>
                    <td className="num px-4 py-3 text-right">{t.vat ? gbp(t.vat) : "—"}</td>
                    <td className="px-4 py-3">{t.category || "—"}</td>
                    <td className="px-4 py-3">{t.document ? <DocLink doc={docById[t.document]} /> : "—"}</td>
                    <td className="px-4 py-3"><StatusPill status={t.status} />{t.status === "review" && <button type="button" onClick={() => confirm(t)} className="ml-2 text-sm font-semibold underline underline-offset-4">Confirm</button>}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      {confirmId === t.id ? (
                        <span className="inline-flex items-center gap-2"><button type="button" className="btn btn-danger btn-sm" onClick={() => remove(t.id)}>Delete it</button><button type="button" className="font-semibold underline" onClick={() => setConfirmId("")}>Keep</button></span>
                      ) : (
                        <span className="inline-flex gap-3"><button type="button" className="min-h-9 font-semibold underline underline-offset-4" onClick={() => edit(t)}>Edit<span className="sr-only"> {t.description}</span></button><button type="button" className="min-h-9 font-semibold text-red-800 underline underline-offset-4" onClick={() => setConfirmId(t.id)}>Delete<span className="sr-only"> {t.description}</span></button></span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <ul className="space-y-3 md:hidden">
            {rows.map((t) => (
              <li key={t.id} className="card p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0"><p className="font-bold">{t.description}</p><p className="text-sm text-muted">{niceDate(t.date)} · <span className="capitalize">{t.type}</span></p></div>
                  <p className={`num shrink-0 font-display text-lg font-bold ${t.type === "income" ? "text-mint-800" : ""}`}>{t.type === "income" ? "+" : "−"}{gbp(t.amount)}</p>
                </div>
                <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                  <div><dt className="text-muted">Category</dt><dd className="font-semibold">{t.category || "—"}</dd></div>
                  <div><dt className="text-muted">VAT</dt><dd className="num font-semibold">{t.vat ? gbp(t.vat) : "—"}</dd></div>
                  <div><dt className="text-muted">Document</dt><dd>{t.document ? <DocLink doc={docById[t.document]} /> : "—"}</dd></div>
                  <div><dt className="text-muted">Status</dt><dd><StatusPill status={t.status} /></dd></div>
                </dl>
                <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-navy-100 pt-3">
                  {confirmId === t.id ? (
                    <><button type="button" className="btn btn-danger btn-sm" onClick={() => remove(t.id)}>Delete it</button><button type="button" className="btn btn-ghost btn-sm" onClick={() => setConfirmId("")}>Keep</button></>
                  ) : (
                    <>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => edit(t)}>Edit</button>
                      {t.status === "review" && <button type="button" className="btn btn-ghost btn-sm" onClick={() => confirm(t)}>Confirm</button>}
                      <button type="button" className="btn btn-danger btn-sm" onClick={() => setConfirmId(t.id)}>Delete</button>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
