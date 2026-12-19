import { useEffect, useState } from 'react'

export type Session = { enabled: boolean; signed_in: boolean; email: string | null; tier: string }

/** Who is looking and what they have paid for. `null` while loading. The server decides; this only drives what is shown. */
export function useSession(): { session: Session | null; failed: boolean; reload: () => void } {
  const [session, setSession] = useState<Session | null>(null)
  const [failed, setFailed] = useState(false)
  const [n, setN] = useState(0)
  useEffect(() => {
    let live = true
    fetch('/v1/auth/status').then(r => r.json()).then(d => { if (live) { setSession(d); setFailed(false) } }).catch(() => { if (live) setFailed(true) })
    return () => { live = false }
  }, [n])
  return { session, failed, reload: () => setN(x => x + 1) }
}

export const loginUrl = (next: string, mode: 'signin' | 'signup' = 'signin') => `/v1/auth/login?mode=${mode}&next=${encodeURIComponent(next)}`

export const TIER_NAME: Record<string, string> = { free: 'Free', standard: 'Plus', pro: 'Pro' }
