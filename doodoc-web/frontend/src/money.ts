export const gbp = (v: string | number) =>
  new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' }).format(Number(v))

/** Accepts "40,000", "£40000", "40000.5"; returns a 2dp string or null if not a valid non-negative amount. */
export function parseAmount(raw: string): string | null {
  const cleaned = raw.replace(/[£,\s]/g, '')
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) return null
  return Number(cleaned).toFixed(2)
}
