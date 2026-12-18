"""Tax-To-Grow knowledge room: plain-English UK tax, and your rights when you have overpaid.

Every article is free to read and carries official GOV.UK sources. Facts below were checked against the live
GOV.UK pages on 2026-12-18 (see REVIEWED in lessons.py): the 30-day appeal window, the 4-year refund window, HMRC
scam guidance (60599 and phishing@hmrc.gov.uk), tax-code letters, VAT threshold and rates, allowances and the
Marriage Allowance amounts. General information only, not tax, legal or financial advice; a tax professional
should approve these before wide release. Block types: h, p, ul, note.
"""
GOV = "https://www.gov.uk"
SIMPLE = "UK tax made simple"
REFUNDS = "Tax refunds and your rights"

_NOT_ADVICE = {"type": "note", "text": "General information only, not tax, legal or financial advice. Rules change and your situation may differ, so check GOV.UK or speak to a qualified adviser."}


def _a(slug, group, minutes, title, summary, sources, blocks):
    return {"slug": slug, "track": "tax-to-grow", "group": group, "tier": "free", "minutes": minutes,
            "title": title, "summary": summary,
            "sources": [{"title": t, "url": f"{GOV}{p}"} for t, p in sources], "blocks": blocks}


TAX_TO_GROW = [
    _a("uk-tax-in-plain-english", SIMPLE, 5, "The UK tax system in plain English",
       "Who collects tax, the main taxes, and how you pay them.",
       [("Income Tax rates and Personal Allowances", "/income-tax-rates"), ("Corporation Tax rates", "/corporation-tax-rates"),
        ("VAT rates", "/vat-rates"), ("Capital Gains Tax", "/capital-gains-tax"), ("Inheritance Tax", "/inheritance-tax")],
       [{"type": "p", "text": "In the UK, tax is collected by HM Revenue and Customs (HMRC). Most of what you pay falls into a few main taxes. Knowing which one applies to you is the first step to keeping more of what you earn, legally."},
        {"type": "h", "text": "The main taxes"},
        {"type": "ul", "items": [
            "Income Tax: on what you earn from a job, self-employment, pensions, savings interest and rental income.",
            "National Insurance: paid by employees and the self-employed. It builds your entitlement to benefits such as the State Pension.",
            "VAT: a tax on most goods and services that businesses add to their prices. Businesses above a turnover limit must register.",
            "Corporation Tax: paid by limited companies on their profits. The main rate is 25%, with a 19% small profits rate for profits of £50,000 or less.",
            "Capital Gains Tax: on the gain when you sell certain assets, such as shares or a second property, above a yearly tax-free amount.",
            "Inheritance Tax: on some estates after someone dies, above a tax-free threshold."]},
        {"type": "h", "text": "The tax year"},
        {"type": "p", "text": "The UK tax year runs from 6 April to 5 April. The 2026/27 tax year runs from 6 April 2026 to 5 April 2027."},
        {"type": "h", "text": "How you pay"},
        {"type": "ul", "items": [
            "PAYE (Pay As You Earn): your employer or pension provider takes Income Tax and National Insurance from your pay and sends it to HMRC.",
            "Self Assessment: you report your income in a tax return and pay what you owe. This applies to many self-employed people and to people with other untaxed income.",
            "Company payroll and returns: if you run a limited company, the company has its own filing and payment rules."]},
        {"type": "note", "text": "Scotland sets its own Income Tax bands for most income. Check the Scottish rates on GOV.UK if you live there."},
        _NOT_ADVICE]),

    _a("paye-and-your-tax-code", SIMPLE, 4, "PAYE and your tax code",
       "What the numbers and letters mean, and why a wrong code can cost you money.",
       [("Tax codes", "/tax-codes"), ("Check your Income Tax", "/check-income-tax-current-year"), ("Personal tax account", "/personal-tax-account")],
       [{"type": "p", "text": "If you are employed or get a pension, your tax code tells your employer or pension provider how much tax-free income to give you before taking Income Tax. HMRC sets your code."},
        {"type": "h", "text": "Reading a tax code"},
        {"type": "p", "text": "1257L is the tax code used for most people with one job or pension. The number is based on your tax-free Personal Allowance (£12,570 means 1257), and the letter gives extra information. For example L means you get the standard Personal Allowance."},
        {"type": "h", "text": "Emergency tax codes"},
        {"type": "p", "text": "You are on an emergency tax code if your code ends in W1, M1 or X, or your payslip shows NONCUM. This can happen when you start a new job and your employer does not yet have your previous income details. Emergency codes can mean you pay too much tax for a while."},
        {"type": "h", "text": "What to do"},
        {"type": "ul", "items": [
            "Check the code on your payslip against the one shown in your personal tax account.",
            "If it looks wrong, or you were put on an emergency code, tell HMRC so they can correct it.",
            "Keep your payslips and your P60 (given to you after the tax year ends), as they help you check what you paid."]},
        {"type": "note", "text": "A correct code does not guarantee the right tax. Changes in your income during the year can still lead to over- or underpayment. See the refund lessons in this room."},
        _NOT_ADVICE]),

    _a("income-tax-step-by-step", SIMPLE, 5, "How Income Tax is worked out, step by step",
       "Personal Allowance, tax bands and a worked example.",
       [("Income Tax rates and Personal Allowances", "/income-tax-rates"), ("Income over £100,000", "/income-tax-rates/income-over-100000"),
        ("Tax-free allowances", "/income-tax/tax-free-allowances"), ("National Insurance rates", "/national-insurance-rates-letters")],
       [{"type": "p", "text": "Income Tax is only charged on the part of your income above your tax-free Personal Allowance, and each slice is taxed at its own rate. That is why earning more never means your whole income is taxed at the higher rate."},
        {"type": "h", "text": "2026/27 rates (England, Wales and Northern Ireland)"},
        {"type": "ul", "items": [
            "Personal Allowance: £12,570 taxed at 0%",
            "Basic rate: 20% on the next £37,700 of taxable income (up to £50,270 of income)",
            "Higher rate: 40% on income above that, up to £125,140",
            "Additional rate: 45% on income above £125,140"]},
        {"type": "h", "text": "Worked example: £30,000 salary"},
        {"type": "ul", "items": [
            "Income: £30,000",
            "Minus Personal Allowance: £12,570, leaving £17,430 taxable",
            "Tax at 20% on £17,430: £3,486 for the year"]},
        {"type": "p", "text": "National Insurance is separate and is worked out on its own thresholds. Check the current employee rates on GOV.UK."},
        {"type": "h", "text": "Above £100,000"},
        {"type": "p", "text": "Your Personal Allowance goes down by £1 for every £2 your adjusted net income is above £100,000, so it is zero at £125,140. This is why the effective rate on income in that range is higher than it looks."},
        {"type": "note", "text": "The example is an illustration for a salary only. Pension contributions, benefits in kind, other income and Scottish rates change the answer."},
        _NOT_ADVICE]),

    _a("vat-in-plain-english", SIMPLE, 4, "VAT in plain English",
       "What VAT is, the rates, and when a small business must register.",
       [("VAT rates", "/vat-rates"), ("Register for VAT", "/register-for-vat")],
       [{"type": "p", "text": "VAT (Value Added Tax) is added to most goods and services. VAT-registered businesses charge it to customers, and pay the VAT they collect to HMRC, after deducting VAT they paid on business purchases."},
        {"type": "h", "text": "The rates"},
        {"type": "ul", "items": ["Standard rate: 20% on most goods and services", "Reduced rate: 5% on some things, for example children's car seats and home energy", "Zero rate: 0% on some things, such as most food and children's clothes"]},
        {"type": "h", "text": "When you must register"},
        {"type": "p", "text": "You must register for VAT if your total taxable turnover for the last 12 months goes over £90,000 (the VAT threshold), or you expect it to go over £90,000 in the next 30 days. You can also register voluntarily below the threshold."},
        {"type": "h", "text": "Why it matters"},
        {"type": "ul", "items": [
            "Registered businesses must add VAT to their prices (unless the goods or services are zero-rated or exempt), keep digital records and send VAT returns.",
            "Turnover is your sales, not your profit. Watch it through the year so a big invoice does not push you over unnoticed.",
            "Customers who are not VAT registered cannot reclaim VAT, so registering can make you effectively dearer to them."]},
        {"type": "note", "text": "Special schemes and exemptions exist. Ask an adviser before registering or deciding not to."},
        _NOT_ADVICE]),

    _a("tax-free-allowances-worth-knowing", SIMPLE, 4, "Tax-free allowances worth knowing about",
       "Trading and property allowances, savings interest and the Capital Gains allowance.",
       [("Tax-free allowances on property and trading income", "/guidance/tax-free-allowances-on-property-and-trading-income"),
        ("Tax-free interest on savings", "/apply-tax-free-interest-on-savings"), ("Capital Gains Tax", "/capital-gains-tax")],
       [{"type": "p", "text": "Several allowances let you earn or gain a certain amount each tax year without paying tax on it. Using them properly is legal tax saving, not avoidance."},
        {"type": "h", "text": "Trading and property allowances"},
        {"type": "p", "text": "You can get up to £1,000 each tax year in tax-free allowances for trading income or property income. If your gross trading income is within the allowance you may not need to report it, and if you have both types you can get an allowance for each. Check the GOV.UK rules, as some situations are excluded."},
        {"type": "h", "text": "Personal Savings Allowance"},
        {"type": "p", "text": "Depending on your Income Tax band you may earn some savings interest tax-free:"},
        {"type": "ul", "items": ["Basic-rate taxpayers: up to £1,000", "Higher-rate taxpayers: up to £500", "Additional-rate taxpayers: £0"]},
        {"type": "h", "text": "Capital Gains Tax allowance"},
        {"type": "p", "text": "You only pay Capital Gains Tax on your total gains above your tax-free allowance, called the Annual Exempt Amount. For 2026/27 it is £3,000 for individuals."},
        {"type": "note", "text": "ISAs are a separate way to keep savings and investment returns tax-free. See GOV.UK for the yearly limits."},
        _NOT_ADVICE]),

    _a("when-you-can-get-a-tax-refund", REFUNDS, 5, "When you can get a tax refund",
       "The common reasons people overpay tax, and how to spot yours.",
       [("Tax overpayments and underpayments", "/tax-overpayments-and-underpayments"), ("Claim a tax refund", "/claim-tax-refund"), ("Tax codes", "/tax-codes")],
       [{"type": "p", "text": "You are owed a refund when you have paid more tax than you should have for a tax year. It is more common than people think, and HMRC does not always spot it for you."},
        {"type": "h", "text": "Common reasons"},
        {"type": "ul", "items": [
            "You were put on the wrong tax code, for example because HMRC had the wrong information about your income.",
            "You finished one job, started another, and were paid by both in the same tax year.",
            "You were on an emergency tax code for a while.",
            "You stopped working part-way through the tax year, so you paid tax as if you earned a full year.",
            "You paid tax on a pension payment, an annuity or a redundancy payment that was too high.",
            "You are self-employed and made payments on account that turned out to be more than your final bill.",
            "You did not claim an allowance or relief you were entitled to, such as Marriage Allowance."]},
        {"type": "h", "text": "How you find out"},
        {"type": "ul", "items": [
            "If you are employed or get a pension, HMRC usually sends a tax calculation letter (P800) after the tax year ends if you have overpaid or underpaid. These letters are sent out between June and the end of November.",
            "Your personal tax account shows your tax codes, income and tax paid, so you can check yourself.",
            "If you complete a Self Assessment return, the return itself works out any overpayment."]},
        {"type": "note", "text": "Not every overpayment gets a letter. If you think you have paid too much, check and claim. See the next lessons for how and by when."},
        _NOT_ADVICE]),

    _a("how-to-claim-a-tax-refund", REFUNDS, 5, "How to claim a tax refund",
       "The steps for each situation, and what to have ready.",
       [("Claim a tax refund", "/claim-tax-refund"), ("Claim for previous tax years", "/claim-tax-refund/previous-tax-years"),
        ("Tax overpayments and underpayments", "/tax-overpayments-and-underpayments"), ("Personal tax account", "/personal-tax-account")],
       [{"type": "p", "text": "How you claim depends on how you paid the tax and which tax year it is for. Claiming directly with HMRC is free."},
        {"type": "h", "text": "If you got a tax calculation letter (P800)"},
        {"type": "p", "text": "The letter tells you how to get your refund. Follow the instructions on it. Do not use a link in an unexpected email or text, because HMRC does not tell people about rebates that way (see the scams lesson)."},
        {"type": "h", "text": "If you think you overpaid and have no letter"},
        {"type": "ul", "items": [
            "Use the claim a tax refund service on GOV.UK. It asks about your work situation and guides you to the right route.",
            "For overpayments in earlier tax years, the route is form R40 for each tax year you think you overpaid."]},
        {"type": "h", "text": "If you send a Self Assessment return"},
        {"type": "p", "text": "You do not need a separate form for most claims. Put the right figures in your return and HMRC will work out the refund. For past years, you can ask HMRC to correct an earlier return."},
        {"type": "h", "text": "Have ready"},
        {"type": "ul", "items": ["Your National Insurance number", "Payslips, P60s or P45s from the years in question", "Details of any pension payments, or of work you stopped doing", "Your HMRC online account sign-in details, if you claim online"]},
        {"type": "note", "text": "There is a different way to claim back tax taken from a pension payment, explained on the claim a tax refund page of GOV.UK."},
        _NOT_ADVICE]),

    _a("marriage-allowance-and-reliefs", REFUNDS, 4, "Allowances and reliefs people forget to claim",
       "Marriage Allowance, job expenses and why unclaimed relief is money left behind.",
       [("Marriage Allowance", "/marriage-allowance"), ("Tax relief for employees", "/tax-relief-for-employees"), ("Tax-free allowances", "/income-tax/tax-free-allowances")],
       [{"type": "p", "text": "Some reliefs are not applied automatically. If you never asked, you may be owed money from past years."},
        {"type": "h", "text": "Marriage Allowance"},
        {"type": "p", "text": "Marriage Allowance lets you transfer £1,260 of your Personal Allowance to your husband, wife or civil partner. This reduces their tax by up to £252 in the tax year. It is usually for couples where one earns less than the Personal Allowance and the other is a basic-rate taxpayer. Check the full conditions on GOV.UK, including the rules if you live in Scotland."},
        {"type": "ul", "items": [
            "You apply online on GOV.UK. It is free.",
            "You may be able to backdate your claim for earlier tax years in which you were eligible. GOV.UK currently allows backdating to 6 April 2022, and this date moves on over time, so check before relying on it.",
            "If you receive the transfer, your tax code will usually show an M. If you give it, the code shows an N."]},
        {"type": "h", "text": "Job expenses for employees"},
        {"type": "p", "text": "Some employees can claim tax relief on certain work costs that their employer does not pay back, such as some professional fees and subscriptions, work uniform cleaning and some tools. The rules are specific and change, so read the GOV.UK page for your situation before claiming."},
        {"type": "note", "text": "Only claim what you are genuinely entitled to. Wrong claims can lead to repayments and penalties."},
        _NOT_ADVICE]),

    _a("your-rights-and-deadlines", REFUNDS, 5, "Your rights, deadlines and what to do if you disagree",
       "Time limits for claiming, how to challenge a decision and how to complain.",
       [("Claim for previous tax years", "/claim-tax-refund/previous-tax-years"), ("Appeal against a tax decision", "/tax-appeals"),
        ("HMRC Charter", "/government/publications/hmrc-charter"), ("Complain about HMRC", "/complain-about-hmrc"),
        ("How to complain to the Adjudicator's Office", "/guidance/how-to-complain-to-the-adjudicators-office-about-hmrc-or-the-voa"), ("Contact HMRC", "/contact-hmrc")],
       [{"type": "p", "text": "You have rights when you deal with HMRC, and you have deadlines. Knowing both helps you get the money you are owed."},
        {"type": "h", "text": "The time limit for claiming"},
        {"type": "p", "text": "For a claim on an earlier tax year using form R40, you need to claim within 4 years of the end of the tax year you are claiming for. For example, the 2022/23 tax year ended on 5 April 2023, so the claim window for it runs until 5 April 2027. Do not wait. Missing the window can mean losing the refund."},
        {"type": "h", "text": "Your rights"},
        {"type": "ul", "items": [
            "The HMRC Charter sets out how HMRC says it will treat you, including being respectful, fair and helpful.",
            "You can ask for a decision to be explained, and you can appeal or ask for a review if you disagree.",
            "You can complain about HMRC's service or conduct, and it is free to do so."]},
        {"type": "h", "text": "If you disagree with a decision"},
        {"type": "p", "text": "HMRC's decision letter will tell you what to do. You usually have 30 days from the date of the decision letter to either appeal or accept a review. If you miss the deadline you will need to give a reasonable excuse, so act quickly."},
        {"type": "h", "text": "If you want to complain"},
        {"type": "ul", "items": [
            "Start with the HMRC team that dealt with you, and use HMRC's complaints process.",
            "If you are still not satisfied, you can take your complaint to the Adjudicator's Office, which looks at HMRC complaints independently and for free.",
            "After that, your MP can refer your case to the Parliamentary and Health Service Ombudsman."]},
        {"type": "note", "text": "Keep copies of everything you send and receive, with dates. Write down the date and the name of anyone you speak to."},
        _NOT_ADVICE]),

    _a("refund-scams-and-claims-companies", REFUNDS, 4, "Refund scams and claims companies",
       "How to spot fake HMRC refund messages, and why you do not need to pay to claim.",
       [("Avoid and report internet scams and phishing", "/report-suspicious-emails-websites-phishing"),
        ("Examples of HMRC phishing and bogus emails", "/government/publications/phishing-and-bogus-emails-hm-revenue-and-customs-examples"),
        ("Claim a tax refund", "/claim-tax-refund")],
       [{"type": "p", "text": "Fake tax refund messages are one of the most common scams in the UK. They look official and ask you to click a link and enter your bank or card details."},
        {"type": "h", "text": "What HMRC will not do"},
        {"type": "p", "text": "You will never get an email, text message, message in an app (for example WhatsApp) or a phone call from HMRC that tells you about a tax rebate or penalty, or asks for your personal or payment information."},
        {"type": "h", "text": "If you get a suspicious message"},
        {"type": "ul", "items": [
            "Do not click links, open attachments or give any details.",
            "Forward suspicious texts to 60599 (you are charged your network rate).",
            "Forward suspicious emails to phishing@hmrc.gov.uk.",
            "If you already shared bank details, contact your bank straight away, and use the Report Fraud service."]},
        {"type": "h", "text": "Tax refund companies"},
        {"type": "p", "text": "Some companies offer to claim a refund for you and take a share of it. You do not need one: you can claim yourself directly with HMRC for free, using the same GOV.UK services. If you do use an agent, get the fee in writing first, and check how much of your refund you would actually receive."},
        {"type": "note", "text": "If a claim sounds too easy or too urgent, stop and go to GOV.UK by typing the address yourself, not by following a link."},
        _NOT_ADVICE]),
]
