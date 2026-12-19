import { useState } from 'react'

const GOV = 'https://www.gov.uk'
type Source = { title: string; path: string }
export type Item = { id: string; who: string; what: string; steps: string[]; read: string; sources: Source[] }

/** Each situation below is covered by a Tax-To-Grow article that was checked against GOV.UK (see tax_to_grow.py). The
 * amounts are the ones in those articles and are repeated here only for Marriage Allowance. Nothing on this page is stored. */
export const ITEMS: Item[] = [
  { id: 'jobs', who: 'I started or left a job, or had two jobs, in a tax year',
    what: 'Tax is worked out job by job as you are paid. If you stopped work part-way through the year, or were paid by two employers, you can end up having paid too much.',
    steps: ['Look for a tax calculation letter (P800) from HMRC. They are sent between June and the end of November.', 'No letter? Use the claim a tax refund service on GOV.UK. It asks about your situation and takes you to the right route.'],
    read: 'when-you-can-get-a-tax-refund', sources: [{ title: 'Claim a tax refund', path: '/claim-tax-refund' }] },
  { id: 'code', who: 'I was on an emergency or wrong tax code',
    what: 'A wrong tax code can mean you pay too much for months before it is corrected.',
    steps: ['Sign in to your personal tax account to see your tax codes and how much tax you paid.', 'If the code is wrong, tell HMRC. If you already paid too much, ask for it back.'],
    read: 'when-you-can-get-a-tax-refund', sources: [{ title: 'Tax codes', path: '/tax-codes' }, { title: 'Personal tax account', path: '/personal-tax-account' }] },
  { id: 'marriage', who: 'I am married or in a civil partnership, and one of us earns less than the Personal Allowance',
    what: 'Marriage Allowance lets you transfer £1,260 of your Personal Allowance to your spouse or civil partner. It can cut their tax by up to £252 in a tax year. It is not applied unless you apply, and you may be able to claim for earlier years.',
    steps: ['Apply on GOV.UK. It is free.', 'Check the conditions, including the rules if you live in Scotland, and how far back you can claim.'],
    read: 'marriage-allowance-and-reliefs', sources: [{ title: 'Marriage Allowance', path: '/marriage-allowance' }] },
  { id: 'work-costs', who: 'I am employed and pay for work costs my employer does not repay',
    what: 'Some employees can claim tax relief on certain costs, such as some professional fees and subscriptions, uniform cleaning and some tools.',
    steps: ['Read the GOV.UK page for your kind of cost before you claim.', 'Only claim what you are genuinely entitled to. Wrong claims can mean repayments and penalties.'],
    read: 'marriage-allowance-and-reliefs', sources: [{ title: 'Tax relief for employees', path: '/tax-relief-for-employees' }] },
  { id: 'poa', who: 'I am self-employed and my payments on account turned out to be more than my final bill',
    what: 'Payments on account are advance payments towards next year’s bill, based on this year’s. If your income fell, you may have paid too much, and you can ask HMRC to reduce them.',
    steps: ['Work out what you expect to owe this year.', 'Reduce your payments on account only if you are confident, because a wrong claim can lead to interest or penalties.'],
    read: 'when-you-can-get-a-tax-refund', sources: [{ title: 'Understand your Self Assessment bill', path: '/understand-self-assessment-bill' }] },
  { id: 'pension', who: 'Tax was taken from a pension payment, annuity or redundancy payment, and it seems too high',
    what: 'Tax taken from a pension payment, annuity or redundancy payment can sometimes be more than you owe for the year.',
    steps: ['Use the claim a tax refund service on GOV.UK. Pension payments have their own route there.'],
    read: 'how-to-claim-a-tax-refund', sources: [{ title: 'Claim a tax refund', path: '/claim-tax-refund' }, { title: 'Tax overpayments and underpayments', path: '/tax-overpayments-and-underpayments' }] },
]

export default function TaxBack() {
  const [ticked, setTicked] = useState<Set<string>>(new Set())
  const toggle = (id: string) => setTicked(s => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n })
  const shown = ITEMS.filter(i => ticked.has(i.id))
  return (
    <>
      <h1>Tax you may be able to get back</h1>
      <p className="lead">Many people pay more tax than they need to and never find out, because HMRC does not always spot it for you. Tick anything that sounds like you to see what to check. This page stores nothing.</p>

      <fieldset className="tb-list">
        <legend>Does any of this sound like you?</legend>
        {ITEMS.map(i => (
          <label key={i.id} className="tb-row"><input type="checkbox" checked={ticked.has(i.id)} onChange={() => toggle(i.id)} /> <span>{i.who}</span></label>
        ))}
      </fieldset>

      <div aria-live="polite">
        {shown.length === 0 ? <p className="hint">Tick a box above to see what to check and how to claim.</p> : shown.map(i => (
          <section key={i.id} className="tb-card" aria-labelledby={`tb-${i.id}`}>
            <h2 id={`tb-${i.id}`}>{i.who}</h2>
            <p>{i.what}</p>
            <ul>{i.steps.map(s => <li key={s}>{s}</li>)}</ul>
            <p>
              {i.sources.map(s => <span key={s.path}><a href={`${GOV}${s.path}`} target="_blank" rel="noopener noreferrer">{s.title} on GOV.UK<span className="sr-only"> (opens in a new tab)</span></a>{' · '}</span>)}
              <a href={`#/tax-to-grow/${i.read}`}>Read the plain-English guide</a>
            </p>
          </section>
        ))}
      </div>

      <section className="notice">
        <h2>Deadlines and scams</h2>
        <p><strong>Do not wait.</strong> To claim for an earlier tax year with form R40 you generally need to claim within 4 years of the end of that tax year. For example, the 2022/23 year ended on 5 April 2023, so its window runs until 5 April 2027.</p>
        <p><strong>Claiming is free.</strong> HMRC does not tell people about refunds by text, email, app message or phone call. Be wary of anyone who asks for a fee to claim for you. <a href="#/tax-to-grow/refund-scams-and-claims-companies">How to spot refund scams</a>.</p>
      </section>
      <p><a href="#/tax-to-grow">All Tax-To-Grow articles →</a></p>
    </>
  )
}
