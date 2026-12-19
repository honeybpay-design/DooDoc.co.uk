/** Warn before unsaved work is lost. A page that holds unsaved changes registers a guard; the router asks it before it
 * leaves (hash links), and the browser asks it on reload or close (beforeunload). */
let guard: (() => boolean) | null = null

export const MESSAGE = 'You have unsaved changes. If you leave this page they will be lost. Leave anyway?'

/** Register (or with null remove) a function that says whether there is unsaved work. */
export function setUnsavedGuard(hasUnsaved: (() => boolean) | null) { guard = hasUnsaved }

/** True when it is fine to navigate away: nothing unsaved, or the person chose to discard it. */
export function confirmLeave(ask: (m: string) => boolean = m => window.confirm(m)): boolean {
  if (!guard || !guard()) return true
  const ok = ask(MESSAGE)
  if (ok) guard = null
  return ok
}
