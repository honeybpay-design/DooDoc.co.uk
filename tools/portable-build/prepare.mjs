import { cpSync, existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// Prepare an isolated build workspace without changing the platform-owned app.
const project = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const source = join(project, 'app');
const staging = mkdtempSync(join(tmpdir(), 'doodoc-build-'));
cpSync(join(source, 'src'), join(staging, 'src'), { recursive: true });
cpSync(join(source, 'public'), join(staging, 'public'), { recursive: true });
cpSync(join(project, 'static'), join(staging, 'public', 'static'), { recursive: true });
cpSync(join(source, 'tailwind.config.cjs'), join(staging, 'tailwind.config.cjs'));
// Platform font endpoint is not available outside the original host. CSS has system font fallbacks.
const html = readFileSync(join(source, 'index.html'), 'utf8')
  .replace(/^\s*<link vite-ignore rel="stylesheet" href="\/\.sfs\/[^\"]+"\s*\/>\s*$/m, '');
writeFileSync(join(staging, 'index.html'), html);
const manifest = {
  name: 'doodoc-portable-build', private: true, type: 'module',
  scripts: { build: 'vite build' },
  dependencies: { react: '19.3.1', 'react-dom': '19.3.1', 'react-router': '8.5.3', pocketbase: '0.29.0', 'lucide-react': '1.82.0' },
  devDependencies: { vite: '8.4.0', '@vitejs/plugin-react': '6.3.0', tailwindcss: '4.3.5', '@tailwindcss/vite': '4.3.5' }
};
writeFileSync(join(staging, 'package.json'), JSON.stringify(manifest, null, 2) + '\n');
const lockfile = join(project, 'tools', 'portable-build', 'package-lock.json');
if (existsSync(lockfile)) cpSync(lockfile, join(staging, 'package-lock.json'));
const config = `import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
const icons = {
  name: 'platform-icon-compat',
  resolveId(id) { if (/^icon:[a-z0-9-]+$/.test(id)) return '\\0doodoc-icon:' + id.slice(5); },
  load(id) {
    if (!id.startsWith('\\0doodoc-icon:')) return;
    const name = id.slice(13).split('-').map(part => part.charAt(0).toUpperCase() + part.slice(1)).join('');
    return 'export { ' + name + ' as default } from "lucide-react";';
  }
};
export default defineConfig({ plugins: [icons, react(), tailwindcss()] });
`;
writeFileSync(join(staging, 'vite.config.js'), config);
console.log(staging);

