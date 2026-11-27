import { useState } from "react";
import { Link } from "react-router";
import { Loading, PageHead, Stat } from "../../components/app";
import { Notice } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { pb } from "../../lib/pb";
import { useRecords } from "../../lib/data";
import { gbp } from "../../lib/format";
import { TAX_YEARS, currentTaxYear, summarise } from "../../lib/tax";

export default function TaxEstimate() {
  const { user } = useAuth();
  const tx = useRecords("transactions", "-date");
  const [yearId, setYearId] = useState(currentTaxYear().id);
  const [vat, setVat] = useState(!!user.vat_registered);
  const [err, setErr] = useState("");
  const year = TAX_YEARS.find((y) => y.id === yearId);
  const s = summarise(tx.items, vat, year.start, year.end);

  async function changeVat(e) {
    const v = e.target.checked;
    setVat(v);
    setErr("");
    try { await pb.collection("members").update(user.id, { vat_registered: v }, { requestKey: null }); }
    catch { setVat(!v); setErr("We couldn't save that setting just now."); }
  }

  const rows = [
    ["Income", s.income],
    ["Expenses", -s.expenses],
    ["Taxable profit", s.profit, true],
    ["Income Tax", s.incomeTax],
    ["Class 4 National Insurance", s.class4],
  ];

  return (
    <>
      <PageHead title="Tax estimate" text="A guide to what you might owe, updated as you add records." />
      <div className="mb-6 flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div className="sm:w-60">
          <label htmlFor="year" className="label">Tax year</label>
          <select id="year" className="input" value={yearId} onChange={(e) => setYearId(e.target.value)}>{TAX_YEARS.map((y) => <option key={y.id} value={y.id}>{y.label} (6 Apr {y.start.slice(0, 4)} – 5 Apr {y.end.slice(0, 4)})</option>)}</select>
        </div>
        <label className="flex min-h-11 cursor-pointer items-center gap-3 font-semibold">
          <input type="checkbox" checked={vat} onChange={changeVat} className="h-5 w-5 accent-navy-900" />
          I'm VAT registered (leave VAT out of my figures)
        </label>
      </div>
      {err && <div className="mb-4"><Notice tone="error">{err}</Notice></div>}

      {tx.loading ? <Loading /> : (
        <>
          <Stat tone="dark" label={`Estimated total tax for ${year.label}`} value={gbp(s.total)} note="Income Tax plus Class 4 National Insurance" />
          <div className="card mt-5 overflow-hidden">
            <table className="w-full text-left">
              <caption className="sr-only">Tax estimate breakdown for {year.label}</caption>
              <thead className="sr-only"><tr><th scope="col">Item</th><th scope="col">Amount</th></tr></thead>
              <tbody className="divide-y divide-navy-100">
                {rows.map(([label, value, strong]) => (
                  <tr key={label} className={strong ? "bg-navy-50" : ""}>
                    <th scope="row" className={`px-5 py-4 text-left ${strong ? "font-bold" : "font-medium"}`}>{label}</th>
                    <td className={`num px-5 py-4 text-right font-display text-lg ${strong ? "font-bold" : "font-bold"}`}>{value < 0 ? "−" : ""}{gbp(Math.abs(value))}</td>
                  </tr>
                ))}
                <tr className="bg-mint-50"><th scope="row" className="px-5 py-4 text-left font-bold">Total tax</th><td className="num px-5 py-4 text-right font-display text-2xl font-bold">{gbp(s.total)}</td></tr>
              </tbody>
            </table>
          </div>
          {tx.items.length === 0 && <p className="mt-5 text-muted">Nothing here yet. <Link to="/transactions?add=income" className="font-semibold text-ink underline underline-offset-4">Add some income</Link> and your estimate will appear.</p>}
          <p className="mt-6 rounded-2xl bg-navy-50 p-5 text-sm text-navy-700"><strong>This is an estimate only and does not constitute tax advice.</strong> It is a guide to help you plan, not a tax bill. It uses {gbp(s.personalAllowance, { whole: true })} personal allowance and England, Wales and Northern Ireland rates, and doesn't include other income, Scottish rates, pension or Student Loan payments.</p>
        </>
      )}
    </>
  );
}
