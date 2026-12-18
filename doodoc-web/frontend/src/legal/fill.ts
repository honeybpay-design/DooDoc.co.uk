import { COMPANY, SUPPORT_EMAIL } from '../company'
import { LEGAL_VERSION, PRICE, monthlyEquivalent, pounds } from '../plans'

import terms from './terms.md?raw'
import privacy from './privacy.md?raw'
import refunds from './refunds.md?raw'
import complaints from './complaints.md?raw'

export const TEXTS = { terms, privacy, refunds, complaints } as const

const values: Record<string, string> = {
  version: LEGAL_VERSION, site: COMPANY.site, operator: COMPANY.operator, number: COMPANY.number,
  jurisdiction: COMPANY.jurisdiction, ico: COMPANY.ico, address: COMPANY.address.join(', '),
  support: SUPPORT_EMAIL, info: COMPANY.emails[0].address, phone: COMPANY.phone,
  standard_month: pounds(PRICE.standard.month), standard_year: pounds(PRICE.standard.year),
  pro_month: pounds(PRICE.pro.month), pro_year: pounds(PRICE.pro.year),
  standard_year_monthly: pounds(monthlyEquivalent('standard')), pro_year_monthly: pounds(monthlyEquivalent('pro')),
}

/** Replace {{tokens}} with company details and prices. Unknown tokens are left visible so a test can catch them. */
export const fill = (text: string): string => text.replace(/\{\{(\w+)\}\}/g, (m, k) => values[k] ?? m)
