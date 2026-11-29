export const gbp = (n, opts = {}) =>
  new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "GBP",
    minimumFractionDigits: opts.whole ? 0 : 2,
    maximumFractionDigits: opts.whole ? 0 : 2,
  }).format(Number(n) || 0);

export const isoDay = (d) => {
  const x = new Date(d);
  const p = (v) => String(v).padStart(2, "0");
  return `${x.getFullYear()}-${p(x.getMonth() + 1)}-${p(x.getDate())}`;
};

export const today = () => isoDay(new Date());
export const addDays = (iso, days) => {
  const d = new Date(iso + "T12:00:00");
  d.setDate(d.getDate() + days);
  return isoDay(d);
};

// Records come back as "2026-11-26 00:00:00.000Z"; we only ever want the day.
export const day = (v) => (v ? String(v).slice(0, 10) : "");

export const niceDate = (v) => {
  const s = day(v);
  if (!s) return "";
  return new Date(s + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
};

export const shortDate = (v) => {
  const s = day(v);
  if (!s) return "";
  return new Date(s + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" });
};

export const csvCell = (v) => {
  const s = String(v ?? "");
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

export function download(filename, blob) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export const esc = (v) =>
  String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// Opens the browser's print dialog for a block of HTML — "Save as PDF" is one of its options.
export function printHtml(title, body) {
  const frame = document.createElement("iframe");
  frame.setAttribute("title", "Print preview");
  frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;";
  document.body.appendChild(frame);
  const doc = frame.contentWindow.document;
  doc.open();
  doc.write(`<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>${esc(title)}</title>
<style>
*{box-sizing:border-box}body{font-family:Helvetica,Arial,sans-serif;color:#0b0f0b;margin:40px;font-size:13px;line-height:1.5}
h1{font-size:28px;margin:0 0 4px}h2{font-size:15px;margin:28px 0 8px}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid #dcebd9;vertical-align:top}
th{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#2e4a2c}
.r{text-align:right}.muted{color:#4a5a48}.brand{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:3px solid #84cc16;padding-bottom:16px;margin-bottom:24px}
.tot td{font-weight:700;border-bottom:0}.big{font-size:22px;font-weight:700}
</style></head><body>${body}</body></html>`);
  doc.close();
  setTimeout(() => {
    frame.contentWindow.focus();
    frame.contentWindow.print();
    setTimeout(() => frame.remove(), 60000);
  }, 300);
}
