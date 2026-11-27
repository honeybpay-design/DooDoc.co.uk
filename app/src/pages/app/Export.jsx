import { useState } from "react";
import { Field, Notice, TextInput } from "../../components/ui";
import { PageHead } from "../../components/app";
import { useAuth } from "../../lib/auth";
import { fileUrl, useRecords } from "../../lib/data";
import { csvCell, day, download } from "../../lib/format";
import { summaryPdf } from "../../lib/pdfs";
import { TAX_YEARS, currentTaxYear, summarise } from "../../lib/tax";
import { makeZip } from "../../lib/zip";

export default function Export() {
  const { user } = useAuth();
  const tx = useRecords("transactions", "date,created");
  const docs = useRecords("documents", "-created");
  const ty = currentTaxYear();
  const [from, setFrom] = useState(ty.start);
  const [to, setTo] = useState(ty.end);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const inRange = tx.items.filter((t) => day(t.date) >= from && day(t.date) <= to);
  const docById = Object.fromEntries(docs.items.map((d) => [d.id, d]));
  const valid = from && to && from <= to;
  const stamp = `${from}_to_${to}`;

  const csv = () => {
    const head = ["Date", "Type", "Description", "Amount", "VAT", "Category", "Document", "Status"];
    const lines = [head.join(",")].concat(
      inRange.map((t) => [day(t.date), t.type, t.description, Number(t.amount || 0).toFixed(2), Number(t.vat || 0).toFixed(2), t.category, docById[t.document]?.file || "", t.status].map(csvCell).join(",")),
    );
    return "\ufeff" + lines.join("\r\n");
  };

  async function run(kind) {
    setErr("");
    setMsg("");
    if (!valid) return setErr("Please choose a start date that is on or before the end date.");
    if (!inRange.length) return setErr("There are no transactions in that date range yet.");
    setBusy(kind);
    try {
      if (kind === "csv") {
        download(`doodoc-transactions-${stamp}.csv`, new Blob([csv()], { type: "text/csv;charset=utf-8" }));
      } else if (kind === "pdf") {
        const s = summarise(tx.items, !!user.vat_registered, from, to);
        download(`doodoc-summary-${stamp}.pdf`, summaryPdf({ name: user.name || user.email, from, to, summary: s, rows: inRange }));
      } else {
        const files = [{ name: "transactions.csv", data: csv() }];
        const wanted = [...new Set(inRange.map((t) => t.document).filter(Boolean))];
        let missed = 0;
        for (const id of wanted) {
          const d = docById[id];
          if (!d?.file) continue;
          try {
            const res = await fetch(await fileUrl(d, d.file));
            if (!res.ok) throw new Error("x");
            const ext = d.file.includes(".") ? d.file.slice(d.file.lastIndexOf(".")) : "";
            const safe = d.name.replace(/[^\w\- ]+/g, "").trim().slice(0, 60) || "document";
            files.push({ name: `documents/${safe}-${d.id}${ext}`, data: new Uint8Array(await res.arrayBuffer()) });
          } catch { missed++; }
        }
        download(`doodoc-export-${stamp}.zip`, makeZip(files));
        if (missed) setErr(`${missed} document${missed > 1 ? "s" : ""} couldn't be added to the ZIP.`);
      }
      setMsg("Your export has been downloaded.");
    } catch {
      setErr("We couldn't create that export just now. Please try again.");
    }
    setBusy("");
  }

  const options = [
    ["csv", "CSV spreadsheet", "Opens in Excel, Numbers or Google Sheets."],
    ["pdf", "PDF summary", "A tidy one-file summary with your totals and every transaction."],
    ["zip", "ZIP with documents", "Your transactions plus every linked receipt and invoice."],
  ];

  return (
    <>
      <PageHead title="Export" text="Download your records to share with your accountant or keep for yourself." />
      <div className="card mb-6 p-5 sm:p-7">
        <h2 className="mb-4 text-xl font-bold">Date range</h2>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="From" id="from"><TextInput id="from" type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
          <Field label="To" id="to"><TextInput id="to" type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
        </div>
        <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Quick date ranges">
          {TAX_YEARS.map((y) => <button key={y.id} type="button" className="btn btn-ghost btn-sm" onClick={() => { setFrom(y.start); setTo(y.end); }}>Tax year {y.label}</button>)}
        </div>
        <p className="mt-4 text-sm text-muted">{tx.loading ? "Checking your records…" : `${inRange.length} transaction${inRange.length === 1 ? "" : "s"} in this range.`}</p>
      </div>
      <div aria-live="polite" className="mb-4 space-y-3">{err && <Notice tone="error">{err}</Notice>}{msg && <Notice tone="success">{msg}</Notice>}</div>
      <ul className="grid gap-4 md:grid-cols-3">
        {options.map(([k, t, d]) => (
          <li key={k} className="card flex flex-col p-6">
            <h2 className="text-xl font-bold">{t}</h2>
            <p className="mt-2 flex-1 text-muted">{d}</p>
            <button type="button" className="btn btn-primary mt-5" disabled={!!busy || tx.loading} onClick={() => run(k)}>{busy === k ? "Preparing…" : `Download ${k.toUpperCase()}`}</button>
          </li>
        ))}
      </ul>
    </>
  );
}
