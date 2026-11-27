import { Pdf } from "./pdf";
import { gbp, niceDate } from "./format";

const INK = "#0b0f0b";
const MUTED = "#4a5a48";
const GREEN = "#32cd32";

export function invoicePdf(inv) {
  const p = new Pdf();
  p.rect(0, 0, 595, 8, GREEN);
  p.text("Invoice", 50, 80, { size: 30, bold: true, color: INK });
  p.text(inv.number, 50, 102, { size: 12, color: MUTED });
  p.text(inv.from_name || "", 545, 80, { size: 13, bold: true, align: "right" });
  p.line(50, 125, 545, 125, { width: 1.5, color: "#32cd32" });
  const cols = [["Billed to", inv.client], ["Issued", niceDate(inv.issue_date)], ["Due", niceDate(inv.due_date)], ["Status", inv.status === "paid" ? "Paid" : "Unpaid"]];
  cols.forEach(([k, v], i) => {
    const x = 50 + i * 130;
    p.text(k.toUpperCase(), x, 155, { size: 8.5, bold: true, color: MUTED });
    p.wrap(v, 120, 12, true).slice(0, 2).forEach((l, j) => p.text(l, x, 173 + j * 15, { size: 12, bold: true }));
  });
  p.rect(50, 225, 495, 26, "#f1f8f0");
  p.text("DESCRIPTION", 60, 242, { size: 8.5, bold: true, color: MUTED });
  p.text("AMOUNT", 535, 242, { size: 8.5, bold: true, color: MUTED, align: "right" });
  let y = 275;
  p.wrap(inv.description || "Services", 380, 12).slice(0, 12).forEach((l) => { p.text(l, 60, y, { size: 12 }); y += 17; });
  p.text(gbp(inv.amount), 535, 275, { size: 12, align: "right" });
  y = Math.max(y, 300) + 10;
  p.line(50, y, 545, y);
  p.text("Total due", 400, y + 30, { size: 12, bold: true, align: "right" });
  p.text(gbp(inv.amount), 535, y + 32, { size: 20, bold: true, align: "right" });
  p.text("Created with DooDoc", 50, 800, { size: 9, color: MUTED });
  return p.blob();
}

export function summaryPdf({ name, from, to, summary, rows }) {
  const p = new Pdf();
  const head = () => {
    p.rect(0, 0, 595, 8, GREEN);
    p.text("DooDoc summary", 50, 70, { size: 26, bold: true });
    p.text(`${niceDate(from)} to ${niceDate(to)}`, 50, 90, { size: 11, color: MUTED });
    p.text(name || "", 545, 70, { size: 12, bold: true, align: "right" });
  };
  head();
  const boxes = [["Income", summary.income], ["Expenses", summary.expenses], ["Profit", summary.profit]];
  boxes.forEach(([k, v], i) => {
    const x = 50 + i * 168;
    p.rect(x, 115, 159, 58, "#f1f8f0");
    p.text(k.toUpperCase(), x + 12, 135, { size: 8.5, bold: true, color: MUTED });
    p.text(gbp(v), x + 12, 160, { size: 17, bold: true });
  });
  p.text("Estimated tax for this period", 50, 205, { size: 12, bold: true });
  p.text(`Income Tax ${gbp(summary.incomeTax)}   |   Class 4 National Insurance ${gbp(summary.class4)}   |   Total ${gbp(summary.total)}`, 50, 222, { size: 10, color: MUTED });
  let y = 255;
  const header = () => {
    p.rect(50, y - 14, 495, 22, "#f1f8f0");
    [["DATE", 58, "left"], ["TYPE", 130, "left"], ["DESCRIPTION", 180, "left"], ["CATEGORY", 330, "left"], ["VAT", 450, "right"], ["AMOUNT", 538, "right"]].forEach(([t, x, a]) => p.text(t, x, y, { size: 8, bold: true, color: MUTED, align: a }));
    y += 22;
  };
  header();
  for (const t of rows) {
    if (y > 785) { p.addPage(); head(); y = 125; header(); }
    p.text(niceDate(t.date), 58, y, { size: 9 });
    p.text(t.type === "income" ? "Income" : "Expense", 130, y, { size: 9 });
    p.text(p.wrap(t.description || "", 140, 9)[0] || "", 180, y, { size: 9 });
    p.text(p.wrap(t.category || "", 110, 9)[0] || "", 330, y, { size: 9 });
    p.text(t.vat ? gbp(t.vat) : "", 450, y, { size: 9, align: "right" });
    p.text(gbp(t.amount), 538, y, { size: 9, bold: true, align: "right" });
    p.line(50, y + 7, 545, y + 7);
    y += 20;
  }
  if (y > 760) { p.addPage(); head(); y = 125; }
  p.text("This is an estimate only and does not constitute tax advice. Produced by DooDoc.", 50, y + 25, { size: 9, color: MUTED });
  return p.blob();
}
