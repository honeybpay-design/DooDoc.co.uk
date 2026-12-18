/** Single source of truth for the company and contact details shown on the site (checked against Companies House, 2026-12-18). */
export const COMPANY = {
  brand: 'DooDoc',
  site: 'DooDoc.co.uk',
  operator: 'Honey-B2024 Ltd',
  number: '15744305',
  jurisdiction: 'England & Wales',
  ico: 'ZC178845',
  address: ['3rd Floor, 86–90 Paul Street', 'London EC2A 4NE', 'United Kingdom'],
  phone: '+44 20 4632 6244',
  phoneTel: '+442046326244',
  companiesHouse: 'https://find-and-update.company-information.service.gov.uk/company/15744305',
  emails: [
    { label: 'General enquiries', address: 'info@doodoc.co.uk' },
    { label: 'Customer support and membership', address: 'hello@doodoc.co.uk' },
    { label: 'Net zero and sustainability', address: 'netzero@doodoc.co.uk' },
  ],
} as const

export const SUPPORT_EMAIL = COMPANY.emails[1].address

export const EXPLORE = [
  ['/calculator', 'Tax estimate'], ['/invoices', 'Invoices'], ['/tax-to-grow', 'Tax-To-Grow knowledge room'],
  ['/updates', 'Tax and money updates'], ['/learn', 'Lessons'], ['/tools', 'Money tools'], ['/pricing', 'Membership'],
] as const

export const LEGAL = [
  ['/privacy', 'Privacy'], ['/terms', 'Terms'], ['/refunds', 'Refunds'], ['/complaints', 'Complaints'], ['/accessibility', 'Accessibility'],
] as const
