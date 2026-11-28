# DooDoc UI design QA

Date: 2026-11-28
Reference: `500 MB  DooDoc.co.uk Sphere Logo.png`

## Verification

- `npm.cmd run build`: passed.
- Homepage `http://127.0.0.1:5173/`: HTTP 200.
- Sphere asset `/static/doodoc-ball.png`: HTTP 200, 1577990 bytes, 1254x1254 RGBA PNG.
- Background check: top-left pixel alpha is `0`, confirming transparent background.
- Browser accessibility snapshot exposes the brand image as `DooDoc.co.uk`.
- Browser accessibility snapshot exposes the adjacent `DooDoc` wordmark in the header and footer.
- `prefers-reduced-motion` disables the logo animation and keeps content usable.
- Diagnostics: no errors in modified UI files.

## Result

Final result: passed

The refreshed UI uses the supplied Sphere as the primary logo and animated decorative mark, with larger responsive typography, wider enterprise layout, and accessible image/focus behavior.
