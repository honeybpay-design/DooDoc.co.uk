"""Academy content (blueprint section 12). Every lesson carries official sources and a review date.

Figures are for 2026/27 and England, Wales and Northern Ireland unless stated. The income tax and
National Insurance figures were checked against GOV.UK on 2026-12-18. Lessons are general information,
not tax, legal or financial advice; a tax professional should approve them before wide release.
Block types: h (heading), p (paragraph), ul (list), note (callout).
"""
REVIEWED = "2026-12-18"
GOV = "https://www.gov.uk"

LESSONS = [
    {
        "slug": "sole-trader-tax-basics", "tier": "free", "minutes": 4,
        "title": "How tax works when you are a sole trader",
        "summary": "Profit, the tax year and what you actually pay tax on.",
        "sources": [{"title": "Income Tax rates and Personal Allowances", "url": f"{GOV}/income-tax-rates"},
                    {"title": "Working for yourself", "url": f"{GOV}/working-for-yourself"}],
        "blocks": [
            {"type": "p", "text": "As a sole trader you and your business are the same legal person. You pay Income Tax on your business profit, not on everything customers pay you."},
            {"type": "h", "text": "Profit is income minus allowable expenses"},
            {"type": "p", "text": "Add up what the business earned in the tax year, then take away costs that are wholly and exclusively for the business. The result is your taxable profit before allowances."},
            {"type": "h", "text": "The tax year"},
            {"type": "p", "text": "The UK tax year runs from 6 April to 5 April. 2026/27 starts on 6 April 2026 and ends on 5 April 2027."},
            {"type": "h", "text": "2026/27 rates (England, Wales and Northern Ireland)"},
            {"type": "ul", "items": ["Personal Allowance: £12,570 taxed at 0%", "Basic rate 20% on taxable income up to £37,700 above the allowance (income to £50,270)", "Higher rate 40% up to £125,140", "Additional rate 45% above £125,140", "The Personal Allowance reduces by £1 for every £2 of income over £100,000 and is nil at £125,140"]},
            {"type": "note", "text": "Scotland sets its own Income Tax bands. Check GOV.UK if you live in Scotland."},
        ],
    },
    {
        "slug": "national-insurance-class-2-4", "tier": "free", "minutes": 3,
        "title": "National Insurance for the self-employed",
        "summary": "What Class 2 and Class 4 mean, and what you pay on your profits.",
        "sources": [{"title": "Self-employed National Insurance rates", "url": f"{GOV}/self-employed-national-insurance-rates"}],
        "blocks": [
            {"type": "p", "text": "National Insurance (NI) is separate from Income Tax. It builds your entitlement to benefits such as the State Pension. Self-employed people can have Class 2 and Class 4."},
            {"type": "h", "text": "Class 4: a percentage of your profit"},
            {"type": "ul", "items": ["6% on profits between £12,570 and £50,270", "2% on profits above £50,270", "Nothing on profits at or below £12,570"]},
            {"type": "h", "text": "Class 2"},
            {"type": "p", "text": "If your profits are £7,105 or more, Class 2 is treated as paid so your record is protected and you do not have to pay it. Below £7,105 you do not have to pay, but you can choose to pay voluntary Class 2 (£3.65 a week in 2026/27) to protect your record."},
            {"type": "note", "text": "Class 4 is worked out on your profit, and is collected with your Income Tax through Self Assessment."},
        ],
    },
    {
        "slug": "allowable-expenses", "tier": "standard", "minutes": 5,
        "title": "Allowable expenses: what you can deduct",
        "summary": "Which costs reduce your profit, which do not, and how to keep proof.",
        "sources": [{"title": "Expenses if you're self-employed", "url": f"{GOV}/expenses-if-youre-self-employed"},
                    {"title": "Simplified expenses", "url": f"{GOV}/simpler-income-tax-simplified-expenses"},
                    {"title": "Keeping records", "url": f"{GOV}/self-employed-records"}],
        "blocks": [
            {"type": "p", "text": "An expense is allowable when it is wholly and exclusively for your business. Allowable expenses reduce your taxable profit, so they reduce your tax and your Class 4 National Insurance."},
            {"type": "h", "text": "Common allowable costs"},
            {"type": "ul", "items": ["Office costs such as stationery, phone and internet for the business", "Stock and materials you buy to sell or use", "Business travel (not ordinary commuting)", "Advertising, website and marketing", "Insurance, professional fees and bank charges for the business", "Training that maintains or updates skills you already use in the business"]},
            {"type": "h", "text": "Mixed personal and business use"},
            {"type": "p", "text": "If something is used for both, you can usually claim only the business share. Keep a simple note of how you worked the share out."},
            {"type": "h", "text": "Simplified expenses"},
            {"type": "p", "text": "Instead of tracking every actual cost you can use flat rates for vehicle mileage, working from home and living at your business premises. Rates change, so check the current figures on GOV.UK before you claim."},
            {"type": "h", "text": "Keep your records"},
            {"type": "p", "text": "Keep records for at least 5 years after the 31 January deadline for that tax year's return. Receipts, invoices and bank statements are the usual proof."},
            {"type": "note", "text": "Large purchases such as equipment are often handled through capital allowances rather than as a normal expense. Ask an adviser if you are unsure."},
        ],
    },
    {
        "slug": "self-assessment-calendar", "tier": "standard", "minutes": 4,
        "title": "Self Assessment: the dates that matter",
        "summary": "Register, file and pay on time. A simple calendar for the year.",
        "sources": [{"title": "Self Assessment tax returns", "url": f"{GOV}/self-assessment-tax-returns"},
                    {"title": "Register for Self Assessment", "url": f"{GOV}/register-for-self-assessment"},
                    {"title": "Self Assessment deadlines", "url": f"{GOV}/self-assessment-tax-returns/deadlines"}],
        "blocks": [
            {"type": "ul", "items": ["5 October after the end of the tax year in which you started trading: register with HMRC for Self Assessment", "31 October: deadline for a paper tax return", "31 January: deadline for an online tax return and for paying any tax you owe for the previous tax year", "31 July: second payment on account, if you pay on account"]},
            {"type": "h", "text": "For the 2026/27 tax year"},
            {"type": "p", "text": "The tax year ends on 5 April 2027. The online return and the balancing payment are normally due by 31 January 2028."},
            {"type": "note", "text": "If you file late there is an automatic penalty, and more penalties and interest can follow. Do not wait until the last week."},
        ],
    },
    {
        "slug": "payments-on-account", "tier": "standard", "minutes": 4,
        "title": "Payments on account explained",
        "summary": "Why your first big bill can feel like paying tax twice, and how to plan for it.",
        "sources": [{"title": "Understand your Self Assessment bill", "url": f"{GOV}/understand-self-assessment-bill"},
                    {"title": "Pay your Self Assessment tax bill", "url": f"{GOV}/pay-self-assessment-tax-bill"}],
        "blocks": [
            {"type": "p", "text": "Payments on account are advance payments towards next year's tax bill. They apply when your last Self Assessment bill was more than £1,000 and less than 80% of your tax was already collected at source (for example through PAYE)."},
            {"type": "ul", "items": ["Each payment is half of your previous year's bill", "The first is due on 31 January, in the tax year it relates to", "The second is due on 31 July", "A balancing payment (or refund) follows on the next 31 January once your actual figures are known"]},
            {"type": "h", "text": "Why the first year feels heavy"},
            {"type": "p", "text": "In your first January bill you can owe last year's balance plus the first payment on account, so the amount is larger than a single year's tax. Setting money aside every month avoids a shock."},
            {"type": "note", "text": "If you expect your income to fall, you can ask HMRC to reduce your payments on account. Only do this if you are confident, as wrong claims can lead to interest or penalties."},
        ],
    },
    {
        "slug": "tax-reserve-habit", "tier": "standard", "minutes": 4,
        "title": "Build a tax reserve habit",
        "summary": "Put tax money aside as you earn so the bill is never a surprise.",
        "sources": [{"title": "MoneyHelper: budgeting", "url": "https://www.moneyhelper.org.uk/en/money-troubles/budgeting"}],
        "blocks": [
            {"type": "p", "text": "Money in your business account is not all yours. Part of each payment is owed to HMRC. A tax reserve is a separate pot you fill as you earn."},
            {"type": "ul", "items": ["Use the DooDoc tax estimate to find a realistic yearly figure", "Divide it by 12 for a monthly amount, or set aside a fixed percentage of each invoice you are paid", "Keep the reserve in a separate savings account so you are not tempted to spend it", "Review it each quarter and adjust if your income changes"]},
            {"type": "note", "text": "Save in the months you are paid, not in the month the bill arrives. Planning for the 31 January and 31 July payments means no scramble."},
        ],
    },
    {
        "slug": "emergency-fund-and-budget", "tier": "standard", "minutes": 5,
        "title": "Emergency fund and a simple budget",
        "summary": "How much to keep as a cushion, and a rule of thumb for splitting your money.",
        "sources": [{"title": "MoneyHelper: how much emergency savings do you need?", "url": "https://www.moneyhelper.org.uk/en/savings/how-to-save/how-much-emergency-savings-do-you-need"},
                    {"title": "MoneyHelper: budget planner", "url": "https://www.moneyhelper.org.uk/en/everyday-money/budgeting/budget-planner"}],
        "blocks": [
            {"type": "p", "text": "Self-employed income can go up and down. An emergency fund gives you time to cope with a quiet month, an unexpected bill or a period off work."},
            {"type": "h", "text": "How much?"},
            {"type": "p", "text": "A common guide is three to six months of essential spending. Self-employed people often aim for the higher end because income is less predictable. Start with one month and build up."},
            {"type": "h", "text": "A simple budget rule of thumb"},
            {"type": "p", "text": "One popular rule splits take-home money roughly 50% needs, 30% wants and 20% savings and debt repayment. It is a starting point, not a requirement. Set aside your tax reserve first, then split what is left."},
            {"type": "note", "text": "If debts are getting out of control, free and impartial help is available from MoneyHelper, StepChange and Citizens Advice."},
        ],
    },
    {
        "slug": "making-tax-digital-itsa", "tier": "standard", "minutes": 6,
        "title": "Making Tax Digital for Income Tax",
        "summary": "Who must join, when, and what changes: digital records and quarterly updates.",
        "sources": [{"title": "Use Making Tax Digital for Income Tax", "url": f"{GOV}/guidance/use-making-tax-digital-for-income-tax"},
                    {"title": "Check when you can sign up", "url": f"{GOV}/guidance/check-if-you-can-use-making-tax-digital-for-income-tax"}],
        "blocks": [
            {"type": "p", "text": "Making Tax Digital for Income Tax (MTD for ITSA) changes how self-employed people and landlords report to HMRC: digital records, quarterly updates and a final declaration, using compatible software."},
            {"type": "h", "text": "Who and when"},
            {"type": "p", "text": "It depends on your qualifying income, which is your gross income (before expenses) from self-employment and property, not your profit."},
            {"type": "ul", "items": ["From 6 April 2026: qualifying income over £50,000", "From 6 April 2027: over £30,000", "From 6 April 2028: over £20,000"]},
            {"type": "h", "text": "What you do"},
            {"type": "ul", "items": ["Keep digital records of income and expenses", "Send an update to HMRC each quarter (the standard dates are 7 August, 7 November, 7 February and 7 May)", "Make a final declaration after the end of the tax year, normally by 31 January", "Quarterly updates are not the full return"]},
            {"type": "note", "text": "Exemptions and elections exist, and the rules are still developing. Always check the current position on GOV.UK. DooDoc does not file returns with HMRC today."},
        ],
    },
    {
        "slug": "marginal-rate-and-bands", "tier": "standard", "minutes": 5,
        "title": "Understanding your marginal rate",
        "summary": "Why an extra pound can be taxed more than you expect, especially near £100,000.",
        "sources": [{"title": "Income Tax rates and Personal Allowances", "url": f"{GOV}/income-tax-rates"},
                    {"title": "Self-employed National Insurance rates", "url": f"{GOV}/self-employed-national-insurance-rates"}],
        "blocks": [
            {"type": "p", "text": "Your marginal rate is the tax on your next £1 of profit. It is not the same as your average rate."},
            {"type": "ul", "items": ["Inside the basic band: 20% Income Tax plus 6% Class 4, so about 26%", "In the higher band: 40% Income Tax plus 2% Class 4, so about 42%", "Between £100,000 and £125,140 the Personal Allowance is withdrawn, which makes the effective Income Tax rate on that slice about 60%, plus 2% Class 4"]},
            {"type": "h", "text": "Why it matters"},
            {"type": "p", "text": "Understanding where you sit helps you judge decisions such as timing a large invoice, making pension contributions or buying equipment. Never spend money only to save tax: you still lose the money you spend."},
            {"type": "note", "text": "These are general illustrations. Pension contributions, Gift Aid and other reliefs can change the picture, so speak to a qualified adviser for personal decisions."},
        ],
    },
]

TIER_ORDER = {"free": 0, "standard": 1, "pro": 2}

# Tax-To-Grow knowledge room (free articles, separate track).
from .tax_to_grow import TAX_TO_GROW  # noqa: E402

LESSONS.extend(TAX_TO_GROW)

