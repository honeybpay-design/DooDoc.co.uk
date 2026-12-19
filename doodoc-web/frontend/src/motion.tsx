import { useEffect, useRef, useState } from 'react'

const reducedMotion = () => typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/**
 * Fades elements with the `reveal` class in as they scroll into view. Content is always visible without JS,
 * without IntersectionObserver, and for people who ask their device for reduced motion.
 */
export function useReveal() {
  useEffect(() => {
    if (reducedMotion() || !('IntersectionObserver' in window)) return
    const root = document.documentElement
    root.classList.add('reveal-on')
    const io = new IntersectionObserver(
      entries => entries.forEach(e => {
        if (!e.isIntersecting) return
        const el = e.target as HTMLElement
        el.classList.add('in'); io.unobserve(el)
        // Once it has faded in, hand the element back to its normal styles so hover effects and timings work.
        const done = () => { el.classList.remove('reveal', 'in'); el.style.removeProperty('--d') }
        el.addEventListener('transitionend', done, { once: true })
        window.setTimeout(done, 1600)
      }),
      { threshold: 0.12, rootMargin: '0px 0px -6% 0px' },
    )
    document.querySelectorAll('.reveal').forEach(el => io.observe(el))
    return () => { io.disconnect(); root.classList.remove('reveal-on') }
  }, [])
}

/** Value shown `p` (0 to 1) of the way through the count-up. Reaches `to` exactly at the end and never goes past it. */
export const countAt = (to: number, p: number) => (p >= 1 ? to : p <= 0 ? 0 : to * (1 - Math.pow(1 - p, 3)))

/**
 * Counts up to `to` the first time it is on screen. The real value is what is rendered on the server, on first paint,
 * with reduced motion, without IntersectionObserver and once the animation ends (or is interrupted).
 * The animating number is hidden from assistive tech, which always gets the true value as visually-hidden text.
 */
export function CountUp({ to, format, ms = 1300 }: { to: number; format: (n: number) => string; ms?: number }) {
  const [v, setV] = useState<number | null>(null) // null: show the real value
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    setV(null)
    const el = ref.current
    if (!el || reducedMotion() || !('IntersectionObserver' in window)) return
    let raf = 0, timer = 0
    const finish = () => { cancelAnimationFrame(raf); window.clearTimeout(timer); setV(null) }
    const run = () => {
      const t0 = performance.now()
      const tick = (t: number) => {
        const p = Math.min(1, (t - t0) / ms)
        if (p >= 1) { finish(); return }
        setV(countAt(to, p))
        raf = requestAnimationFrame(tick)
      }
      raf = requestAnimationFrame(tick)
      timer = window.setTimeout(finish, ms + 250) // frames are paused in background tabs: still land on the real value
    }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { run(); io.disconnect() } })
    io.observe(el)
    return () => { io.disconnect(); cancelAnimationFrame(raf); window.clearTimeout(timer) }
  }, [to, ms])
  return (<>
    <span ref={ref} aria-hidden="true">{format(v ?? to)}</span>
    <span className="sr-only">{format(to)}</span>
  </>)
}

/** Typed helper for CSS custom properties, e.g. style={css({ '--i': 2 })}. */
export const css = (vars: Record<string, string | number>) => vars as React.CSSProperties
