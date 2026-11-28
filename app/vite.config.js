import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const icons = {
  name: "doodoc-icon-compat",
  resolveId(id) {
    if (/^icon:[a-z0-9-]+$/.test(id)) return `\0doodoc-icon:${id.slice(5)}`;
  },
  load(id) {
    if (!id.startsWith("\0doodoc-icon:")) return;
    const name = id
      .slice(13)
      .split("-")
      .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
      .join("");
    return `export { ${name} as default } from "lucide-react";`;
  },
};

export default defineConfig({ plugins: [icons, react(), tailwindcss()] });
