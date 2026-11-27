# Project Setup

Last updated: 27 November 2026

Factual state of this project, for the assistant's reference. Record project
state here only — structure, installed packages, active patterns. Keep it brief.

## Stack

A **Vite + React** single-page app (JSX), styled with **Tailwind CSS v4**. The
dev server runs with live reload, so edits appear in the preview immediately —
no build or restart needed to see a change.

The app is rendered inside **React StrictMode** in dev. StrictMode
intentionally double-invokes components, effects, and state updaters (mounting
each component twice on the first render) to surface unsafe side effects. Write
code that tolerates this: effects must clean up after themselves (return a
teardown from `useEffect`), and rendering, reducers, and state updaters must be
pure — no side effects, mutation, or one-off work outside an effect. Don't treat
the double render as a bug or try to suppress it; just write idempotent,
effect-safe code and it behaves correctly in production (where StrictMode adds
no double-invocation).

Provided by the platform (available at runtime — never add these to
`package.json`): React, react-dom, react-router, Vite, @vitejs/plugin-react,
lucide-react, pocketbase, `tailwind-merge`, and the Tailwind v4 engine itself.
This project has **no dependencies of its own** — `package.json` is empty and
there is no `node_modules`. Do not `npm install` anything for styling.

## Tailwind v4 notes

This is Tailwind **v4**, not v3. Almost all utilities are identical, but:

- The stylesheet entry is `@import "tailwindcss";` (not the three `@tailwind`
  directives). Already set up in `src/index.css`.
- **Theme customization goes in `tailwind.config.cjs`** (custom colors, fonts,
  spacing under `theme.extend`). It is wired in via `@config` in `index.css` —
  edit the config file as you would in v3. You may instead define tokens with a
  `@theme { --color-brand: …; }` block in `index.css`.
- **Never add `postcss.config`, `postcss`, or `autoprefixer`** — vendor
  prefixing is built into the v4 engine. Adding them breaks the build.
- A few renamed utilities vs v3: `shadow` → `shadow-sm`, `shadow-sm` →
  `shadow-xs`, `rounded` → `rounded-sm`, `outline-none` → `outline-hidden`,
  `flex-shrink-0` → `shrink-0`, and `bg-opacity-50` → the `bg-black/50` slash
  syntax. The default border color is now `currentColor` (set one explicitly,
  e.g. `border border-gray-200`).
- Arbitrary values (`w-[473px]`, `text-[#1da1f2]`, `grid-cols-[1fr_2fr]`) work
  exactly as in v3.

## Structure

```
src/
  App.jsx        # AuthProvider + all routes (public site under SiteLayout, signed-in app under AppLayout)
  layouts/       # SiteLayout (header/footer), AppLayout (sidebar, redirects to /login when signed out)
  pages/         # Home, Features, HowItWorks, Pricing, FAQ, Contact, Signup, Login, ForgotPassword, NotFound
  pages/app/     # Dashboard, UploadDocument, Transactions, Invoices, TaxEstimate, Export
  components/    # ui.jsx (Logo, Field, Notice, FaqList, CtaBand...), app.jsx (Stat, Empty...), DocLink, AuthShell, icons
  data/content.js# marketing copy: FAQS, FEATURES, STEPS, PLANS
  lib/           # pb.js (env-configured client), auth.jsx (members login/signup), data.js (useRecords), tax.js, format.js, zip.js, categories.js
pb_hooks/account.pb.js  # welcome, receipt-saved and invoice-created emails to the member; 6-digit password reset (/api/solotax/reset-request and reset-confirm, codes kept in reset_codes)
pb_hooks/enquiry.pb.js  # emails a copy of each enquiry to site_settings key 'contact_email' (none set yet; enquiries are always saved)
public/favicon.svg
```

Brand: logo is the glossy white ball /static/doodoc-ball.png (transparent background). Palette is the logo's green + black: tokens --color-navy-* (now deep greens/neutrals, navy-900 = button green) and --color-mint-* (bright greens) in index.css @theme; Google Sans, weights 400-700. Ball component (ui.jsx) is the floating decorative ball; components/Demo.jsx is the auto-playing 4-step product demo on Home (pause button, respects reduced motion).
Data (owner-scoped, signed-in only): documents (file, name), transactions, invoices. members = accounts (name, vat_registered). enquiries = Contact form (visitor submit only).
Tax estimates use England/Wales/NI rates (lib/tax.js). Google/Apple sign-in buttons are disabled placeholders; bank feed is marketed as coming soon. Receipts are read in the browser (lib/ocr.js; engine files live in /static/) and the owner reviews the fields before saving. PDFs are written by lib/pdf.js + lib/pdfs.js. Transactions can carry an attached document and filter by type, category and dates.

`dist/` is committed (the deploy reads from it); `node_modules/` is ignored.

## Routing & asset paths

The published `dist/` is served from more than one base path (the live site at
`/`, and read-only history snapshots under a longer prefix). The build uses a
relative asset base plus a `<base href>` in `index.html` so the same output
works from any of them — so these rules keep links and assets from breaking:

- **Never hardcode root-absolute URLs** (a leading `/`) for in-app assets or
  links — `/logo.png`, `/about`, `fetch("/data.json")`. Import assets
  (`import logo from "./logo.png"`) or reference them relatively; they then
  resolve against the base automatically.
  - **Exception — `/static/…`.** Files in the project's `static/` directory are
    served by the platform at the fixed absolute URL `/static/<filename>`, which
    resolves the same on every base path (live, preview, snapshots) because it's
    mapped outside the app, not bundled into `dist/`. Reference these **exactly**
    as `/static/<file>` (e.g. `<img src="/static/photo.jpg">`) — leading slash and
    all. Never copy a `static/` asset into the app (`public/`, `src/`) and never
    reach it with a relative `../` path. (The get-image skill saves design images
    into `static/` and prints the `/static/<file>` path to use verbatim.)
  - **Exception — `/.sfs/…`, the fonts.** The platform serves Google Fonts at
    the fixed path `/.sfs/css2?family=…`, the same on every base path. Load
    them exactly as your instructions say: one
    `<link vite-ignore rel="stylesheet" href="/.sfs/css2?family=…&display=swap" />`
    in `index.html`, leading slash and `vite-ignore` included. Never make it
    relative.
  - These two are the only allowed root-absolute paths.
- **The router is already set up.** `src/main.jsx` wraps the app in one
  `<BrowserRouter>`, and the platform gives it the right basename for whichever
  base path the site is served from (live, preview, snapshots), so pass none.
  Add pages as `<Route>`s inside a `<Routes>` in `App.jsx`, and link with
  `<Link>`/`<NavLink>` from `react-router`. Never add a second router, and never
  swap this one for a `HashRouter`.
