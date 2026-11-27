# Portable frontend build preparation

`prepare.mjs` copies the current frontend and required static assets to a new temporary directory. It generates a standalone Vite setup and a compatibility plugin for the platform's `icon:` imports. It does not change `app/` or install packages. Run it with `node tools/portable-build/prepare.mjs` from the workspace root; it prints the generated directory. The pinned package lock is copied into the prepared workspace; use `npm ci` there for future reproducible installs.

On 27 November 2026, a prepared copy built successfully with Vite 8.4.0 after `npm install`; the built output included the brand image and OCR language data. A subsequent preparation copied the same lockfile, but that new copy has not been installed or built.

The build has not been run in a browser or connected to a backend. The original application still uses PocketBase; the platform font endpoint is removed in the generated copy so CSS system font fallbacks apply. Do not deploy until dependencies, functionality, security, routing, and backend integration have been verified. Each run creates a new temporary directory; preserve any files you need before cleanup.
