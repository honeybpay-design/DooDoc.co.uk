export function PageHead({ title, text, action }) {
  return (
    <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-3xl font-bold sm:text-4xl">{title}</h1>
        {text && <p className="mt-2 max-w-xl text-muted">{text}</p>}
      </div>
      {action}
    </div>
  );
}

export function Stat({ label, value, note, tone = "light" }) {
  const dark = tone === "dark";
  const wrap = dark ? "on-dark bg-navy-900 text-white" : "card";
  const lab = dark ? "text-navy-200" : "text-muted";
  const val = dark ? "text-mint-300" : "";
  return (
    <div className={`rounded-2xl p-5 ${wrap}`}>
      <p className={`text-sm font-semibold ${dark ? "text-navy-200" : "text-muted"}`}>{label}</p>
      <p className={`num mt-1.5 font-display text-3xl font-bold ${dark ? "text-mint-300" : ""}`}>{value}</p>
      {note && <p className={`mt-1 text-xs ${dark ? "text-navy-200" : "text-muted"}`}>{note}</p>}
    </div>
  );
}

export function Empty({ title, text, children }) {
  return (
    <div className="rounded-2xl border-2 border-dashed border-navy-200 bg-white px-6 py-10 text-center">
      <p className="font-display text-xl font-bold">{title}</p>
      {text && <p className="mx-auto mt-2 max-w-sm text-muted">{text}</p>}
      {children && <div className="mt-5 flex flex-wrap justify-center gap-3">{children}</div>}
    </div>
  );
}

export function Loading({ children = "Loading…" }) {
  return <p role="status" className="py-10 text-center font-medium text-muted">{children}</p>;
}

export function StatusPill({ status }) {
  const map = {
    confirmed: ["pill-green", "Confirmed"],
    review: ["pill-amber", "Needs review"],
    paid: ["pill-green", "Paid"],
    unpaid: ["pill-amber", "Unpaid"],
  };
  const [cls, label] = map[status] || ["pill-navy", status || "—"];
  return <span className={`pill ${cls}`}>{label}</span>;
}
