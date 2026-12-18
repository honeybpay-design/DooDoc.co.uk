// Invoice maths and e-invoice export. Everything is whole pence (no floating-point drift) and runs in the browser.
// Output is UBL 2.1 following the Peppol BIS Billing 3.0 profile (EN 16931). It is generated offline and has not been
// run through an official Peppol validator, so users should confirm their customer's system accepts it.
import { parseAmount } from './money'

export type Party = { name: string; email: string; street: string; city: string; postcode: string; vatId: string; companyNo: string }
export type Line = { description: string; qty: string; unitCode: 'C62' | 'HUR' | 'DAY'; unitPrice: string }
export type Invoice = {
  number: string; issueDate: string; dueDate: string; buyerRef: string; note: string
  vatRate: 0 | 20
  seller: Party; buyer: Party; lines: Line[]
  accountName: string; sortCode: string; accountNumber: string
}

export const UNIT_LABEL: Record<Line['unitCode'], string> = { C62: 'Item', HUR: 'Hour', DAY: 'Day' }

export const emptyParty = (): Party => ({ name: '', email: '', street: '', city: '', postcode: '', vatId: '', companyNo: '' })
export const emptyLine = (): Line => ({ description: '', qty: '1', unitCode: 'C62', unitPrice: '' })

/** yyyy-mm-dd in local time. */
export const isoDate = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export const addDays = (iso: string, days: number) => {
  const [y, m, d] = iso.split('-').map(Number)
  return isoDate(new Date(y, m - 1, d + days))
}

export const fmt = (pence: number) => `${pence < 0 ? '-' : ''}${Math.floor(Math.abs(pence) / 100)}.${String(Math.abs(pence) % 100).padStart(2, '0')}`

/** Quantity: positive number with up to 2 decimal places. */
export const parseQty = (raw: string): number | null => (/^\d+(\.\d{1,2})?$/.test(raw.trim()) && Number(raw) > 0 ? Number(raw) : null)

export const penceOf = (raw: string): number | null => { const a = parseAmount(raw); return a === null ? null : Math.round(Number(a) * 100) }

export type Totals = { lines: number[]; net: number; vat: number; gross: number }

export function totals(inv: Pick<Invoice, 'lines' | 'vatRate'>): Totals {
  const lines = inv.lines.map(l => {
    const q = parseQty(l.qty), p = penceOf(l.unitPrice)
    return q === null || p === null ? 0 : Math.round(q * p)
  })
  const net = lines.reduce((a, b) => a + b, 0)
  const vat = Math.round((net * inv.vatRate) / 100)
  return { lines, net, vat, gross: net + vat }
}

const validDate = (s: string) => /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(s))
const emailOk = (s: string) => /^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(s)

export function validate(inv: Invoice): string[] {
  const e: string[] = []
  if (!inv.number.trim()) e.push('Add an invoice number.')
  if (!validDate(inv.issueDate)) e.push('Add a valid issue date.')
  if (!validDate(inv.dueDate)) e.push('Add a valid due date.')
  else if (validDate(inv.issueDate) && inv.dueDate < inv.issueDate) e.push('The due date cannot be before the issue date.')
  for (const [who, p] of [['your', inv.seller], ["your customer's", inv.buyer]] as const) {
    if (!p.name.trim()) e.push(`Add ${who} name.`)
    if (!p.street.trim() || !p.city.trim() || !p.postcode.trim()) e.push(`Add ${who} full address (street, town/city and postcode).`)
    if (!emailOk(p.email)) e.push(`Add a valid email for ${who} business (used as the e-invoice address).`)
  }
  if (!inv.buyerRef.trim()) e.push("Add your customer's reference (for example their PO number or contact name). E-invoices require one.")
  if (inv.vatRate > 0 && !inv.seller.vatId.trim()) e.push('Add your VAT number, or choose "Not VAT registered".')
  if (inv.lines.length === 0) e.push('Add at least one line.')
  inv.lines.forEach((l, i) => {
    if (!l.description.trim()) e.push(`Line ${i + 1}: add a description.`)
    if (parseQty(l.qty) === null) e.push(`Line ${i + 1}: quantity must be a number above 0 (up to 2 decimals).`)
    if (penceOf(l.unitPrice) === null) e.push(`Line ${i + 1}: enter a price in pounds, for example 250 or 62.50.`)
  })
  if ((inv.sortCode || inv.accountNumber) && !(/^\d{2}-?\d{2}-?\d{2}$/.test(inv.sortCode.trim()) && /^\d{8}$/.test(inv.accountNumber.trim())))
    e.push('Bank details: sort code needs 6 digits and account number 8 digits (or leave both blank).')
  return e
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&apos;')
const clean = (s: string) => esc(s.trim().replace(/\s+/g, ' '))

function party(tag: 'AccountingSupplierParty' | 'AccountingCustomerParty', p: Party, withVat: boolean): string {
  return `  <cac:${tag}>
    <cac:Party>
      <cbc:EndpointID schemeID="EM">${clean(p.email)}</cbc:EndpointID>
      <cac:PartyName><cbc:Name>${clean(p.name)}</cbc:Name></cac:PartyName>
      <cac:PostalAddress>
        <cbc:StreetName>${clean(p.street)}</cbc:StreetName>
        <cbc:CityName>${clean(p.city)}</cbc:CityName>
        <cbc:PostalZone>${clean(p.postcode)}</cbc:PostalZone>
        <cac:Country><cbc:IdentificationCode>GB</cbc:IdentificationCode></cac:Country>
      </cac:PostalAddress>${withVat && p.vatId.trim() ? `
      <cac:PartyTaxScheme>
        <cbc:CompanyID>${clean(p.vatId)}</cbc:CompanyID>
        <cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>
      </cac:PartyTaxScheme>` : ''}
      <cac:PartyLegalEntity>
        <cbc:RegistrationName>${clean(p.name)}</cbc:RegistrationName>${p.companyNo.trim() ? `
        <cbc:CompanyID>${clean(p.companyNo)}</cbc:CompanyID>` : ''}
      </cac:PartyLegalEntity>
    </cac:Party>
  </cac:${tag}>`
}

/** Build the UBL 2.1 / Peppol BIS Billing 3.0 invoice. Call validate() first; this assumes valid input. */
export function buildUbl(inv: Invoice): string {
  const t = totals(inv)
  const cur = 'currencyID="GBP"'
  const vat = inv.vatRate > 0
  const category = vat
    ? `<cbc:ID>S</cbc:ID><cbc:Percent>${inv.vatRate}.00</cbc:Percent>`
    : `<cbc:ID>O</cbc:ID><cbc:TaxExemptionReason>Not VAT registered</cbc:TaxExemptionReason>`
  const bank = inv.sortCode.trim() && inv.accountNumber.trim() ? `
  <cac:PaymentMeans>
    <cbc:PaymentMeansCode>30</cbc:PaymentMeansCode>
    <cbc:PaymentID>${clean(inv.number)}</cbc:PaymentID>
    <cac:PayeeFinancialAccount>
      <cbc:ID>${esc(inv.accountNumber.trim())}</cbc:ID>${inv.accountName.trim() ? `
      <cbc:Name>${clean(inv.accountName)}</cbc:Name>` : ''}
      <cac:FinancialInstitutionBranch><cbc:ID>${esc(inv.sortCode.replace(/-/g, '').trim())}</cbc:ID></cac:FinancialInstitutionBranch>
    </cac:PayeeFinancialAccount>
  </cac:PaymentMeans>` : ''
  const lines = inv.lines.map((l, i) => `  <cac:InvoiceLine>
    <cbc:ID>${i + 1}</cbc:ID>
    <cbc:InvoicedQuantity unitCode="${l.unitCode}">${Number(l.qty)}</cbc:InvoicedQuantity>
    <cbc:LineExtensionAmount ${cur}>${fmt(t.lines[i])}</cbc:LineExtensionAmount>
    <cac:Item>
      <cbc:Name>${clean(l.description)}</cbc:Name>
      <cac:ClassifiedTaxCategory>${category.replace('<cbc:TaxExemptionReason>Not VAT registered</cbc:TaxExemptionReason>', '')}<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory>
    </cac:Item>
    <cac:Price><cbc:PriceAmount ${cur}>${fmt(penceOf(l.unitPrice)!)}</cbc:PriceAmount></cac:Price>
  </cac:InvoiceLine>`).join('\n')

  return `<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2" xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0</cbc:CustomizationID>
  <cbc:ProfileID>urn:fdc:peppol.eu:2017:poacc:billing:01:1.0</cbc:ProfileID>
  <cbc:ID>${clean(inv.number)}</cbc:ID>
  <cbc:IssueDate>${inv.issueDate}</cbc:IssueDate>
  <cbc:DueDate>${inv.dueDate}</cbc:DueDate>
  <cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>${inv.note.trim() ? `
  <cbc:Note>${clean(inv.note)}</cbc:Note>` : ''}
  <cbc:DocumentCurrencyCode>GBP</cbc:DocumentCurrencyCode>
  <cbc:BuyerReference>${clean(inv.buyerRef)}</cbc:BuyerReference>
${party('AccountingSupplierParty', inv.seller, vat)}
${party('AccountingCustomerParty', inv.buyer, false)}${bank}
  <cac:TaxTotal>
    <cbc:TaxAmount ${cur}>${fmt(t.vat)}</cbc:TaxAmount>
    <cac:TaxSubtotal>
      <cbc:TaxableAmount ${cur}>${fmt(t.net)}</cbc:TaxableAmount>
      <cbc:TaxAmount ${cur}>${fmt(t.vat)}</cbc:TaxAmount>
      <cac:TaxCategory>${category}<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:TaxCategory>
    </cac:TaxSubtotal>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount ${cur}>${fmt(t.net)}</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount ${cur}>${fmt(t.net)}</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount ${cur}>${fmt(t.gross)}</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount ${cur}>${fmt(t.gross)}</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
${lines}
</Invoice>
`
}

export const fileSafe = (s: string) => s.trim().replace(/[^A-Za-z0-9._-]+/g, '-').replace(/^-+|-+$/g, '') || 'invoice'
