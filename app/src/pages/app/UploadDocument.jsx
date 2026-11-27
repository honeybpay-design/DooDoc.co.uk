import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import Camera from "icon:camera";
import FileUp from "icon:file-up";
import { Field, Notice, TextInput } from "../../components/ui";
import { PageHead } from "../../components/app";
import { useAuth } from "../../lib/auth";
import { pb } from "../../lib/pb";
import { EXPENSE_CATEGORIES, guessCategory } from "../../lib/categories";
import { today } from "../../lib/format";
import { readReceipt } from "../../lib/ocr";

const MAX = 10 * 1024 * 1024;
const OK_TYPES = ["application/pdf", "image/jpeg", "image/png"];

export default function UploadDocument() {
  const { user } = useAuth();
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [fileError, setFileError] = useState("");
  const [form, setForm] = useState({ supplier: "", date: today(), amount: "", vat: "", category: "Other expenses" });
  const [catTouched, setCatTouched] = useState(false);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);
  const [reading, setReading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [readNote, setReadNote] = useState("");
  const runId = useRef(0);
  const cameraRef = useRef(null);
  const fileRef = useRef(null);

  useEffect(() => {
    if (file && file.type.startsWith("image/")) {
      const url = URL.createObjectURL(file);
      setPreview(url);
      return () => URL.revokeObjectURL(url);
    }
    setPreview("");
  }, [file]);

  function pick(f) {
    setFileError("");
    if (!f) return;
    if (!OK_TYPES.includes(f.type)) return setFileError("Please choose a PDF, JPG or PNG file.");
    if (f.size > MAX) return setFileError("That file is over 10 MB. Please choose a smaller one.");
    setFile(f);
    setReadNote("");
    const base = f.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
    setForm((s) => ({ ...s, supplier: s.supplier || base, category: catTouched ? s.category : guessCategory(base) }));
    scan(f);
  }

  async function scan(f) {
    const id = ++runId.current;
    setReading(true);
    setProgress(0);
    try {
      const { fields } = await readReceipt(f, (p) => id === runId.current && setProgress(p));
      if (id !== runId.current) return;
      const found = Object.values({ a: fields.supplier, b: fields.date, c: fields.amount }).filter(Boolean).length;
      setForm((s) => ({
        supplier: fields.supplier || s.supplier,
        date: fields.date || s.date,
        amount: fields.amount || s.amount,
        vat: fields.vat || s.vat,
        category: fields.category && fields.category !== "Other expenses" ? fields.category : s.category,
      }));
      setReadNote(found >= 2 ? "We read your receipt and filled in what we could. Please check it before saving." : "We couldn't read much from that receipt. Please fill in the details below.");
    } catch {
      if (id === runId.current) setReadNote("We couldn't read that receipt automatically. Please fill in the details below.");
    }
    if (id === runId.current) setReading(false);
  }

  const set = (k) => (e) => {
    const v = e.target.value;
    setForm((s) => {
      const next = { ...s, [k]: v };
      if (k === "supplier" && !catTouched) next.category = guessCategory(v);
      return next;
    });
  };

  async function save(e) {
    e.preventDefault();
    const errs = {};
    if (!form.supplier.trim()) errs.supplier = "Who was this from?";
    if (!form.date) errs.date = "Choose the date on the receipt.";
    if (form.amount === "" || Number(form.amount) <= 0) errs.amount = "Enter the total amount.";
    if (form.vat !== "" && Number(form.vat) < 0) errs.vat = "VAT can't be negative.";
    setErrors(errs);
    setError("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      const body = new FormData();
      body.append("owner", user.id);
      body.append("name", form.supplier.trim().slice(0, 200));
      body.append("file", file);
      const doc = await pb.collection("documents").create(body, { requestKey: null });
      await pb.collection("transactions").create(
        {
          owner: user.id,
          date: form.date,
          type: "expense",
          description: form.supplier.trim(),
          amount: Number(form.amount),
          vat: form.vat === "" ? 0 : Number(form.vat),
          category: form.category,
          status: "confirmed",
          document: doc.id,
        },
        { requestKey: null },
      );
      setDone(form.supplier.trim());
    } catch {
      setError("We couldn't save that just now. Please try again.");
    }
    setBusy(false);
  }

  function reset() {
    setFile(null);
    setDone(null);
    setReadNote("");
    setCatTouched(false);
    setForm({ supplier: "", date: today(), amount: "", vat: "", category: "Other expenses" });
  }

  if (done) {
    return (
      <>
        <PageHead title="Upload document" />
        <div role="status" className="card p-8 text-center">
          <p className="font-display text-3xl font-bold">Saved: {done}</p>
          <p className="mx-auto mt-3 max-w-md text-muted">Your receipt is stored safely and added to your expenses. Your dashboard and tax estimate are already up to date.</p>
          <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
            <button type="button" className="btn btn-primary" onClick={reset}>Upload another</button>
            <Link to="/transactions" className="btn btn-ghost">View transactions</Link>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <PageHead title="Upload document" text="Add a receipt or invoice, check the details and we'll file it under your expenses." />

      {!file ? (
        <div
          className={`rounded-3xl border-2 border-dashed p-8 text-center transition-colors sm:p-14 ${drag ? "border-mint-500 bg-mint-50" : "border-navy-200 bg-white"}`}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files?.[0]); }}
        >
          <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-mint-100 text-mint-800"><FileUp width={30} height={30} aria-hidden="true" /></span>
          <p className="mt-5 font-display text-2xl font-bold">Drop a receipt here</p>
          <p className="mt-1 text-muted">PDF, JPG or PNG, up to 10 MB</p>
          <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
            <button type="button" className="btn btn-primary" onClick={() => fileRef.current?.click()}>Choose a file</button>
            <button type="button" className="btn btn-ghost" onClick={() => cameraRef.current?.click()}><Camera width={20} height={20} aria-hidden="true" /> Take a photo</button>
          </div>
          <input ref={fileRef} type="file" accept="application/pdf,image/jpeg,image/png" className="sr-only" tabIndex={-1} aria-label="Choose a receipt file" onChange={(e) => pick(e.target.files?.[0])} />
          <input ref={cameraRef} type="file" accept="image/jpeg,image/png" capture="environment" className="sr-only" tabIndex={-1} aria-label="Take a photo of a receipt" onChange={(e) => pick(e.target.files?.[0])} />
          {fileError && <div className="mx-auto mt-5 max-w-md"><Notice tone="error">{fileError}</Notice></div>}
        </div>
      ) : (
        <form onSubmit={save} noValidate className="grid gap-6 lg:grid-cols-[0.8fr_1.2fr]">
          <div className="card self-start p-5">
            {preview ? <img src={preview} alt="Your receipt" className="max-h-96 w-full rounded-xl object-contain" /> : <div className="flex h-40 items-center justify-center rounded-xl bg-navy-50 font-semibold text-navy-700">PDF document</div>}
            <p className="mt-3 truncate text-sm font-semibold">{file.name}</p>
            <button type="button" className="mt-1 text-sm font-semibold underline underline-offset-4" onClick={() => { runId.current++; setReading(false); setFile(null); }}>Choose a different file</button>
          </div>
          <div className="card space-y-5 p-6 sm:p-8">
            <h2 className="text-2xl font-bold">Check the details</h2>
            {reading ? (
              <div role="status" className="rounded-xl bg-navy-50 p-4 text-navy-900">
                <p className="font-semibold">Reading your receipt… {Math.round(progress * 100)}%</p>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-white"><div className="h-full rounded-full bg-mint-600 transition-all" style={{ width: `${Math.max(5, progress * 100)}%` }} /></div>
              </div>
            ) : readNote ? <Notice>{readNote}</Notice> : null}
            <Field label="Supplier or description" id="supplier" error={errors.supplier}>
              <TextInput id="supplier" value={form.supplier} onChange={set("supplier")} error={errors.supplier} />
            </Field>
            <div className="grid gap-5 sm:grid-cols-3">
              <Field label="Date" id="date" error={errors.date}><TextInput id="date" type="date" value={form.date} onChange={set("date")} error={errors.date} /></Field>
              <Field label="Total (£)" id="amount" error={errors.amount}><TextInput id="amount" type="number" inputMode="decimal" step="0.01" min="0" value={form.amount} onChange={set("amount")} error={errors.amount} /></Field>
              <Field label="VAT (£)" id="vat" error={errors.vat}><TextInput id="vat" type="number" inputMode="decimal" step="0.01" min="0" value={form.vat} onChange={set("vat")} error={errors.vat} /></Field>
            </div>
            <Field label="Category" id="category" help="We suggested one. Change it if it's not right.">
              <select id="category" className="input" value={form.category} onChange={(e) => { setCatTouched(true); set("category")(e); }}>
                {EXPENSE_CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </Field>
            {error && <Notice tone="error">{error}</Notice>}
            <button type="submit" className="btn btn-primary w-full sm:w-auto" disabled={busy}>{busy ? "Saving…" : "Save as expense"}</button>
          </div>
        </form>
      )}
    </>
  );
}
