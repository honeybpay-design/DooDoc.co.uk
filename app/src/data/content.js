export const FAQS = [
  {
    q: "Is DooDoc suitable for sole traders?",
    a: "Yes — sole traders are who we built it for. Keep your receipts, income and expenses in one place and see an estimate of your Income Tax and Class 4 National Insurance as you go.",
  },
  {
    q: "Can I use it if I am a freelancer?",
    a: "Absolutely. Whether you design, write, code, film, deliver or fix things, if you're self-employed in the UK and send invoices or get paid for your work, DooDoc fits.",
  },
  {
    q: "Does it replace my accountant?",
    a: "No. DooDoc keeps your records tidy and gives you an estimate, so you know roughly where you stand. Your accountant (or you, when filing) still make the final call. The 'Export for accountant' button hands them everything in a format they can use.",
  },
  {
    q: "Is my data secure?",
    a: "Your documents and figures sit behind your own account, and only you can see them. We keep your files private and never show them to other customers.",
  },
  {
    q: "Can I export my data?",
    a: "Any time. Download your transactions as a CSV, a PDF summary, or a ZIP with your transactions and every attached document, for any date range you choose.",
  },
  {
    q: "Does it support Making Tax Digital?",
    a: "DooDoc is not HMRC-recognised software and doesn't send anything to HMRC for you. It keeps digital records you can export, which makes life easier whichever way you file. If Making Tax Digital applies to you, check HMRC's guidance or ask your accountant.",
  },
  {
    q: "Do I need to be VAT registered?",
    a: "No. Most sole traders aren't. If you are VAT registered, you can log the VAT on each transaction and switch on a setting so your profit and tax estimate leave VAT out.",
  },
  {
    q: "How is my tax estimate worked out?",
    a: "We take your income minus your expenses for the tax year, then apply the current Income Tax and Class 4 National Insurance rates for England, Wales and Northern Ireland. It's a helpful guide, not a tax bill: Scottish rates, other income, pension and Student Loan payments aren't included.",
  },
];

export const FEATURES = [
  { icon: "upload", title: "Upload receipts and invoices", text: "Add PDFs, JPGs and PNGs, or snap a photo with your phone the moment you get a receipt.", plan: "Free" },
  { icon: "scan-text", title: "Automatic details from receipts (coming soon)", text: "Coming soon: we'll read the date, supplier and amount from your receipts for you. Until then, adding them takes a few seconds.", plan: "Plus" },
  { icon: "tags", title: "Expense categorisation", text: "Plain-English categories like Travel & fuel or Equipment & tools, suggested for you to confirm in one tap.", plan: "Plus" },
  { icon: "trending-up", title: "Income tracking", text: "Log what you earn as it lands, and see this month's income at a glance.", plan: "Free" },
  { icon: "file-text", title: "Invoice creation", text: "Create a clean invoice in under a minute, mark it paid or unpaid, and download it as a PDF.", plan: "Pro" },
  { icon: "layout-dashboard", title: "Simple dashboard", text: "Income, expenses, profit and your estimated tax on one calm screen.", plan: "Free" },
  { icon: "calculator", title: "Tax estimate", text: "See your estimated Income Tax and Class 4 National Insurance update as you add records.", plan: "Plus" },
  { icon: "send", title: "Export for accountant", text: "One click gives you a CSV, a PDF summary, or a ZIP with every document, for any date range.", plan: "Plus" },
  { icon: "calendar-clock", title: "Deadline reminders", text: "The next Self Assessment dates sit on your dashboard, so January never sneaks up on you.", plan: "Free" },
  { icon: "lock-keyhole", title: "Secure document storage", text: "Your receipts are kept private behind your account, available whenever you need them.", plan: "Free" },
];

export const STEPS = [
  { title: "Upload or photograph a receipt", text: "Snap it on your phone or upload a PDF, JPG or PNG. It takes a few seconds, and the original is stored safely." },
  { title: "Check the key details", text: "Add or review the date, supplier and amount. It only takes a few seconds, and automatic reading is on its way." },
  { title: "Confirm the category", text: "We suggest a plain-English category. Agree with one tap, or pick a better fit." },
  { title: "See your income, expenses and estimated tax", text: "Your dashboard updates straight away, so you always know where you stand." },
  { title: "Export everything for your accountant", text: "Choose a date range and download a CSV, a PDF summary or a ZIP with every document." },
];

export const PLANS = [
  {
    name: "Free",
    price: "£0",
    blurb: "A tidy home for your receipts while you get started.",
    cta: "Get started free",
    features: ["Upload receipts and invoices", "Photograph receipts on your phone", "Simple dashboard", "Income and expense tracking", "Key deadline dates"],
  },
  {
    name: "Plus",
    price: "£7",
    blurb: "Everything you need to stay on top of your tax.",
    cta: "Start with Plus",
    popular: true,
    features: ["Everything in Free", "Automatic receipt reading (coming soon)", "Expense categorisation", "Live tax estimate", "Export for your accountant"],
  },
  {
    name: "Pro",
    price: "£14",
    blurb: "For busy businesses that invoice and want extra support.",
    cta: "Start with Pro",
    features: ["Everything in Plus", "Invoice creation and PDFs", "Bank feed (coming soon)", "Priority support"],
  },
];

export const AUDIENCE = [
  { icon: "laptop", label: "Freelancers" },
  { icon: "bike", label: "Delivery riders" },
  { icon: "video", label: "Content creators" },
  { icon: "hammer", label: "Tradespeople" },
  { icon: "store", label: "Small service businesses" },
];
