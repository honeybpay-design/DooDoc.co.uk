// Estimates for England, Wales and Northern Ireland. The rates below are the same for every tax year listed.
export const TAX_YEARS = [
  { id: "2026-27", label: "2026/27", start: "2026-04-06", end: "2027-04-05" },
  { id: "2025-26", label: "2025/26", start: "2025-04-06", end: "2026-04-05" },
  { id: "2024-25", label: "2024/25", start: "2024-04-06", end: "2025-04-05" },
];

export function currentTaxYear(now = new Date()) {
  const iso = now.toISOString().slice(0, 10);
  return TAX_YEARS.find((y) => iso >= y.start && iso <= y.end) || TAX_YEARS[0];
}

export function estimateTax(profit) {
  const p = Math.max(0, Number(profit) || 0);
  const personalAllowance = p <= 100000 ? 12570 : Math.max(0, 12570 - (p - 100000) / 2);
  const taxable = Math.max(0, p - personalAllowance);
  const basic = Math.min(taxable, 37700) * 0.2;
  const higher = Math.min(Math.max(taxable - 37700, 0), 125140 - 37700) * 0.4;
  const additional = Math.max(taxable - 125140, 0) * 0.45;
  const incomeTax = basic + higher + additional;
  const class4 = Math.max(0, Math.min(p, 50270) - 12570) * 0.06 + Math.max(0, p - 50270) * 0.02;
  return { personalAllowance, incomeTax, class4, total: incomeTax + class4 };
}

// Amount that counts towards profit. VAT-registered businesses leave VAT out; others use the full amount.
export const netAmount = (t, vatRegistered) =>
  Math.max(0, (Number(t.amount) || 0) - (vatRegistered ? Number(t.vat) || 0 : 0));

export function summarise(transactions, vatRegistered, from, to) {
  let income = 0;
  let expenses = 0;
  for (const t of transactions) {
    const d = String(t.date).slice(0, 10);
    if (from && d < from) continue;
    if (to && d > to) continue;
    if (t.type === "income") income += netAmount(t, vatRegistered);
    else expenses += netAmount(t, vatRegistered);
  }
  const profit = income - expenses;
  return { income, expenses, profit, ...estimateTax(profit) };
}

// Key dates a self-employed person in the UK usually needs to know about.
export function keyDates(now = new Date()) {
  const iso = now.toISOString().slice(0, 10);
  const y = now.getFullYear();
  const dates = [];
  for (const yr of [y - 1, y, y + 1]) {
    dates.push({ date: `${yr}-01-31`, title: "Tax return and tax bill due", note: `For the ${yr - 1}/${String(yr).slice(2)} tax year` });
    dates.push({ date: `${yr}-07-31`, title: "Second payment on account", note: "Only if you make payments on account" });
    dates.push({ date: `${yr}-10-05`, title: "Register for Self Assessment", note: "If it's your first year self-employed" });
  }
  return dates.filter((d) => d.date >= iso).sort((a, b) => a.date.localeCompare(b.date)).slice(0, 3);
}
