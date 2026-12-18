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

/** Counts up to `to` the first time it is on screen. Screen readers always get the final value. */
export function CountUp({ to, format, ms = 1300 }: { to: number; format: (n: number) => string; ms?: number }) {
  const [v, setV] = useState(to)
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el || reducedMotion() || !('IntersectionObserver' in window)) return
    let raf = 0
    const run = () => {
      const t0 = performance.now()
      const tick = (t: number) => {
        const p = Math.min(1, (t - t0) / ms)
        setV(to * (1 - Math.pow(1 - p, 3)))
        if (p < 1) raf = requestAnimationFrame(tick)
      }
      raf = requestAnimationFrame(tick)
    }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { run(); io.disconnect() } })
    io.observe(el)
    return () => { io.disconnect(); cancelAnimationFrame(raf) }
  }, [to, ms])
  return (<>
    <span ref={ref} aria-hidden="true">{format(v)}</span>
    <span className="sr-only">{format(to)}</span>
  </>)
}

/** Typed helper for CSS custom properties, e.g. style={css({ '--i': 2 })}. */
export const css = (vars: Record<string, string | number>) => vars as React.CSSProperties
