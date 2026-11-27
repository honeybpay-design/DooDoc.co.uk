import { Link } from "react-router";
import Upload from "icon:upload";
import Plus from "icon:plus";
import FileText from "icon:file-text";
import Download from "icon:download";
import { Empty, Loading, PageHead, Stat, StatusPill } from "../../components/app";
import DocLink from "../../components/DocLink";
import { useAuth } from "../../lib/auth";
import { useRecords } from "../../lib/data";
import { gbp, isoDay, niceDate, shortDate } from "../../lib/format";
import { currentTaxYear, keyDates, summarise } from "../../lib/tax";

export default function Dashboard() {
  const { user } = useAuth();
  const tx = useRecords("transactions", "-date,-created");
  const docs = useRecords("documents", "-created");
  const vat = !!user.vat_registered;

  const now = new Date();
  const monthStart = isoDay(new Date(now.getFullYear(), now.getMonth(), 1));
  const monthEnd = isoDay(new Date(now.getFullYear(), now.getMonth() + 1, 0));
  const year = currentTaxYear(now);
  const month = summarise(tx.items, vat, monthStart, monthEnd);
  const ytd = summarise(tx.items, vat, year.start, year.end);
  const docById = Object.fromEntries(docs.items.map((d) => [d.id, d]));
  const first = (user.name || "").split(" ")[0];

  const actions = [
    { to: "/upload", label: "Upload receipt", icon: Upload },
    { to: "/transactions?add=income", label: "Add income", icon: Plus },
    { to: "/invoices?new=1", label: "Create invoice", icon: FileText },
    { to: "/export", label: "Export data", icon: Download },
  ];

  return (
    <>
      <PageHead title={first ? `Hello, ${first}` : "Your dashboard"} text={`Here's how ${now.toLocaleDateString("en-GB", { month: "long" })} is looking.`} />

      <ul className="mb-8 grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4" aria-label="Quick actions">
        {actions.map((a) => (
          <li key={a.label}>
            <Link to={a.to} className="card flex min-h-[4.5rem] items-center gap-3 p-4 font-display font-bold transition hover:-translate-y-0.5 hover:border-navy-300">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-mint-100 text-mint-800"><a.icon width={20} height={20} aria-hidden="true" /></span>
              {a.label}
            </Link>
          </li>
        ))}
      </ul>

      {(tx.error || docs.error) && <p role="alert" className="mb-6 rounded-xl bg-red-50 p-4 text-red-900">{tx.error || docs.error}</p>}

      <h2 className="mb-3 text-xl font-bold">This month</h2>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3">
        <Stat label="Income" value={gbp(month.income)} />
        <Stat label="Expenses" value={gbp(month.expenses)} />
        <div className="col-span-2 lg:col-span-1"><Stat label="Net profit" value={gbp(month.profit)} /></div>
      </div>

      <h2 className="mb-3 mt-10 text-xl font-bold">Tax so far in {year.label}</h2>
      <div className="grid gap-3 sm:grid-cols-2 sm:gap-4">
        <Stat tone="dark" label="Estimated Income Tax" value={gbp(ytd.incomeTax)} note={`Based on ${gbp(ytd.profit)} profit this tax year`} />
        <Stat tone="dark" label="Estimated Class 4 National Insurance" value={gbp(ytd.class4)} note="An estimate, not a bill" />
      </div>
      <p className="mt-3 text-sm text-muted">Together that's about {gbp(ytd.total)}. This is an estimate only and does not constitute tax advice. <Link to="/tax-estimate" className="font-semibold text-ink underline underline-offset-4">See the full estimate</Link></p>

      <div className="mt-10 grid gap-8 lg:grid-cols-[1.4fr_1fr]">
        <section aria-labelledby="recent-tx">
          <div className="mb-3 flex items-center justify-between"><h2 id="recent-tx" className="text-xl font-bold">Recent transactions</h2><Link to="/transactions" className="font-semibold underline underline-offset-4">View all</Link></div>
          {tx.loading ? <Loading /> : tx.items.length === 0 ? (
            <Empty title="No transactions yet" text="Add your first bit of income or an expense and your figures will appear here.">
              <Link to="/transactions?add=income" className="btn btn-primary btn-sm">Add income</Link>
              <Link to="/upload" className="btn btn-ghost btn-sm">Upload receipt</Link>
            </Empty>
          ) : (
            <ul className="card divide-y divide-navy-100">
              {tx.items.slice(0, 5).map((t) => (
                <li key={t.id} className="flex items-center justify-between gap-3 p-4">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{t.description}</p>
                    <p className="text-sm text-muted">{shortDate(t.date)} · {t.category || "Uncategorised"}</p>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className={`num font-bold ${t.type === "income" ? "text-mint-800" : ""}`}>{t.type === "income" ? "+" : "−"}{gbp(t.amount)}</p>
                    <StatusPill status={t.status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="recent-docs">
          <h2 id="recent-docs" className="mb-3 text-xl font-bold">Recent documents</h2>
          {docs.loading ? <Loading /> : docs.items.length === 0 ? (
            <Empty title="No documents yet" text="Upload a receipt or invoice to keep it safe.">
              <Link to="/upload" className="btn btn-primary btn-sm">Upload a document</Link>
            </Empty>
          ) : (
            <ul className="card divide-y divide-navy-100">
              {docs.items.slice(0, 5).map((d) => (
                <li key={d.id} className="flex items-center justify-between gap-3 p-4">
                  <div className="min-w-0"><p className="truncate font-semibold">{d.name}</p><p className="text-sm text-muted">Added {niceDate(d.created)}</p></div>
                  <DocLink doc={d} />
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="mt-10" aria-labelledby="dates">
        <h2 id="dates" className="mb-3 text-xl font-bold">Dates to remember</h2>
        <ul className="grid gap-3 sm:grid-cols-3">
          {keyDates(now).map((d) => (
            <li key={d.date} className="card p-4">
              <p className="font-display text-lg font-bold">{niceDate(d.date)}</p>
              <p className="mt-1 font-semibold">{d.title}</p>
              <p className="text-sm text-muted">{d.note}</p>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
