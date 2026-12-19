import { describe, expect, it } from 'vitest'
import { addDays, buildUbl, emptyLine, emptyParty, fileSafe, fmt, isoDate, parseQty, totals, validate, xmlDownloadedMessage, type Invoice } from './einvoice'

const party = (name: string, email: string) => ({ ...emptyParty(), name, email, street: '1 High Street', city: 'London', postcode: 'EC2A 4NE' })
const base = (): Invoice => ({
  number: 'INV-0001', issueDate: '2026-12-18', dueDate: '2027-01-17', buyerRef: 'PO-77', note: '',
  vatRegistered: false, seller: party('Sam Smith Design', 'sam@example.com'), buyer: party('Acme Ltd', 'ap@acme.example'),
  lines: [{ ...emptyLine(), description: 'Logo design', qty: '2', unitCode: 'HUR', unitPrice: '62.50' }, { ...emptyLine(), description: 'Fonts', qty: '1', unitPrice: '19.99' }],
  accountName: 'S Smith', sortCode: '12-34-56', accountNumber: '12345678',
})

/** Minimal well-formedness check: tags nest and close correctly. */
function balanced(xml: string) {
  const stack: string[] = []
  for (const m of xml.replace(/<\?[^>]*\?>/g, '').matchAll(/<(\/?)([A-Za-z:]+)[^>]*?(\/?)>/g)) {
    if (m[3]) continue
    if (m[1]) { if (stack.pop() !== m[2]) return false } else stack.push(m[2])
  }
  return stack.length === 0
}

describe('invoice maths', () => {
  it('works in whole pence', () => {
    const t = totals(base())
    expect(t.lines).toEqual([12500, 1999])
    expect(t).toMatchObject({ net: 14499, vat: 0, gross: 14499 })
  })
  it('adds 20% VAT rounded to the penny', () => {
    const t = totals({ ...base(), vatRegistered: true })
    expect(t.vat).toBe(2900) // 14499 * 0.2 = 2899.8
    expect(t.gross).toBe(17399)
  })
  it('avoids floating-point drift', () => {
    const i = base(); i.lines = [{ ...emptyLine(), description: 'x', qty: '3', unitPrice: '0.10' }]
    expect(totals(i).net).toBe(30)
  })
  it('formats pence and dates', () => {
    expect(fmt(5)).toBe('0.05'); expect(fmt(14499)).toBe('144.99')
    expect(isoDate(new Date(2026, 0, 5))).toBe('2026-01-05')
    expect(addDays('2026-12-18', 30)).toBe('2027-01-17')
  })
  it('parses quantities', () => {
    expect(parseQty('1.5')).toBe(1.5); expect(parseQty('0')).toBeNull(); expect(parseQty('-1')).toBeNull(); expect(parseQty('1.234')).toBeNull()
  })
})

describe('validation', () => {
  it('accepts a complete invoice', () => expect(validate(base())).toEqual([]))
  it('lists what is missing', () => {
    const i = base(); i.number = ''; i.buyerRef = ''; i.buyer.email = 'nope'; i.lines[0].unitPrice = 'abc'
    const e = validate(i).join(' | ')
    expect(e).toMatch(/invoice number/); expect(e).toMatch(/reference/); expect(e).toMatch(/valid email/); expect(e).toMatch(/Line 1: enter a price/)
  })
  it('rejects a due date before the issue date', () => {
    expect(validate({ ...base(), dueDate: '2026-12-01' })).toContain('The due date cannot be before the issue date.')
  })
  it('needs a VAT number when charging VAT', () => {
    expect(validate({ ...base(), vatRegistered: true }).join()).toMatch(/VAT number/)
  })
  it('checks bank details', () => {
    expect(validate({ ...base(), sortCode: '12', accountNumber: '1' }).join()).toMatch(/Bank details/)
    expect(validate({ ...base(), sortCode: '', accountNumber: '' })).toEqual([])
  })
})

describe('UBL export', () => {
  it('is well-formed and uses the Peppol BIS 3.0 identifiers', () => {
    const x = buildUbl(base())
    expect(balanced(x)).toBe(true)
    expect(x).toContain('urn:fdc:peppol.eu:2017:poacc:billing:3.0')
    expect(x).toContain('<cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>')
    expect(x).toContain('<cbc:PayableAmount currencyID="GBP">144.99</cbc:PayableAmount>')
    expect(x).toContain('<cbc:InvoicedQuantity unitCode="HUR">2</cbc:InvoicedQuantity>')
    expect(x).toContain('<cbc:ID>123456</cbc:ID>')
  })
  it('marks non-VAT-registered invoices as category O', () => {
    const x = buildUbl(base())
    expect(x).toContain('<cbc:ID>O</cbc:ID><cbc:TaxExemptionReason>Not VAT registered</cbc:TaxExemptionReason>')
    expect(x).not.toContain('PartyTaxScheme')
    expect(x).toContain('<cbc:TaxAmount currencyID="GBP">0.00</cbc:TaxAmount>')
    // exemption reason belongs on the invoice-level category only, not each line
    expect(x.match(/TaxExemptionReason/g)).toHaveLength(2)
  })
  it('adds the seller VAT id and 20% category when VAT is charged', () => {
    const i = base(); i.vatRegistered = true; i.seller.vatId = 'GB123456789'
    const x = buildUbl(i)
    expect(balanced(x)).toBe(true)
    expect(x).toContain('<cbc:CompanyID>GB123456789</cbc:CompanyID>')
    expect(x).toContain('<cbc:ID>S</cbc:ID><cbc:Percent>20.00</cbc:Percent>')
    expect(x).toContain('<cbc:TaxInclusiveAmount currencyID="GBP">173.99</cbc:TaxInclusiveAmount>')
  })
  it('escapes special characters so the XML cannot be broken or injected into', () => {
    const i = base(); i.buyer.name = 'Smith & Sons <Ltd> "Co"'; i.note = "</cbc:Note><x/>"
    const x = buildUbl(i)
    expect(x).toContain('Smith &amp; Sons &lt;Ltd&gt; &quot;Co&quot;')
    expect(x).not.toContain('<x/>')
    expect(balanced(x)).toBe(true)
  })
  it('omits payment means without bank details', () => {
    expect(buildUbl({ ...base(), sortCode: '', accountNumber: '' })).not.toContain('PaymentMeans')
  })
  it('makes safe file names', () => {
    expect(fileSafe('INV 0001/../x')).toBe('INV-0001-..-x'); expect(fileSafe('   ')).toBe('invoice')
  })
})

describe('VAT categories', () => {
  const reg = (vats: Invoice['lines'][number]['vat'][], prices: string[] = vats.map(() => '100')): Invoice => {
    const i = base(); i.vatRegistered = true; i.seller.vatId = 'GB123456789'
    i.lines = vats.map((v, k) => ({ ...emptyLine(), description: `Line ${k + 1}`, qty: '1', unitPrice: prices[k], vat: v }))
    return i
  }
  it('adds 5% VAT and uses category S with 5.00', () => {
    const i = reg(['S5']); const t = totals(i)
    expect(t).toMatchObject({ net: 10000, vat: 500, gross: 10500 })
    const x = buildUbl(i)
    expect(x).toContain('<cbc:ID>S</cbc:ID><cbc:Percent>5.00</cbc:Percent>')
    expect(x).toContain('<cbc:TaxInclusiveAmount currencyID="GBP">105.00</cbc:TaxInclusiveAmount>')
  })
  it('zero rated is category Z with no VAT and no exemption reason', () => {
    const i = reg(['Z']); const x = buildUbl(i)
    expect(totals(i)).toMatchObject({ vat: 0, gross: 10000 })
    expect(x).toContain('<cbc:ID>Z</cbc:ID><cbc:Percent>0.00</cbc:Percent>')
    expect(x).not.toContain('TaxExemptionReason')
  })
  it('exempt is category E with a reason on the breakdown only', () => {
    const i = reg(['E']); const x = buildUbl(i)
    expect(totals(i).vat).toBe(0)
    expect(x).toContain('<cbc:ID>E</cbc:ID><cbc:Percent>0.00</cbc:Percent><cbc:TaxExemptionReason>Exempt from VAT</cbc:TaxExemptionReason>')
    expect(x.match(/<cbc:TaxExemptionReason>/g)).toHaveLength(1)
  })
  it('reverse charge is category AE with a reason and needs the customer VAT number', () => {
    const i = reg(['AE']); const x = buildUbl(i)
    expect(totals(i)).toMatchObject({ vat: 0, gross: 10000 })
    expect(x).toContain('<cbc:ID>AE</cbc:ID><cbc:Percent>0.00</cbc:Percent><cbc:TaxExemptionReason>Reverse charge')
    expect(validate(i).join()).toMatch(/customer's VAT number/)
    i.buyer.vatId = 'GB987654321'
    expect(validate(i)).toEqual([])
    expect(buildUbl(i)).toContain('<cbc:CompanyID>GB987654321</cbc:CompanyID>')
  })
  it('breaks mixed lines down per category and totals add up exactly', () => {
    const i = reg(['S20', 'S5', 'Z', 'E', 'S20'], ['100', '33.33', '10', '10', '0.10'])
    const t = totals(i)
    expect(t.groups.map(g => [g.key, g.net, g.vat])).toEqual([['S20', 10010, 2002], ['S5', 3333, 167], ['Z', 1000, 0], ['E', 1000, 0]])
    expect(t.net).toBe(15343); expect(t.vat).toBe(2169); expect(t.gross).toBe(17512)
    const x = buildUbl(i)
    expect(balanced(x)).toBe(true)
    expect(x.match(/<cac:TaxSubtotal>/g)).toHaveLength(4)
    expect(x).toContain('<cbc:TaxAmount currencyID="GBP">21.69</cbc:TaxAmount>')
    expect(x).toContain('<cbc:PayableAmount currencyID="GBP">175.12</cbc:PayableAmount>')
  })
  it('ignores line VAT choices when not VAT registered (category O)', () => {
    const i = base(); i.lines[0].vat = 'S5'
    const x = buildUbl(i)
    expect(totals(i).vat).toBe(0)
    expect(x).not.toContain('<cbc:ID>S</cbc:ID>')
    expect(x).toContain('<cbc:ID>O</cbc:ID><cbc:TaxExemptionReason>Not VAT registered</cbc:TaxExemptionReason>')
  })
})

describe('download confirmation', () => {
  it('names the file and reminds the user to check the recipient', () => {
    expect(xmlDownloadedMessage('INV-0001.xml')).toMatch(/^UBL XML downloaded as INV-0001\.xml\./)
  })
})
