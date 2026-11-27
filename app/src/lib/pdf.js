// A small PDF writer, so invoices and summaries download as real PDF files straight away.
const W = {};
const widths = "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 278 278 584 584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 667 944 667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 556 556 333 500 278 556 500 722 500 500 500 334 260 334 584".split(" ").map(Number);
widths.forEach((w, i) => { W[32 + i] = w; });

const MAP = { "–": 0x96, "—": 0x97, "‘": 0x91, "’": 0x92, "“": 0x93, "”": 0x94, "…": 0x85, "•": 0x95, "€": 0x80, "−": 0x2d };
const byte = (ch) => {
  if (MAP[ch]) return MAP[ch];
  const c = ch.charCodeAt(0);
  if (c < 32) return 32;
  return c <= 255 ? c : 63;
};
const clean = (s) => Array.from(String(s ?? "")).map((ch) => String.fromCharCode(byte(ch))).join("");
const esc = (s) => clean(s).replace(/([\\()])/g, "\\$1");
const hex = (h) => [1, 3, 5].map((i) => (parseInt(h.slice(i, i + 2), 16) / 255).toFixed(3)).join(" ");

export class Pdf {
  constructor() {
    this.pages = [];
    this.width = 595;
    this.height = 842;
    this.addPage();
  }
  addPage() {
    this.pages.push([]);
    return this;
  }
  get ops() {
    return this.pages[this.pages.length - 1];
  }
  measure(str, size = 11, bold = false) {
    let w = 0;
    for (const ch of clean(str)) w += W[ch.charCodeAt(0)] ?? 556;
    return (w / 1000) * size * (bold ? 1.06 : 1);
  }
  // y is measured from the top of the page.
  text(str, x, y, { size = 11, bold = false, align = "left", color = "#0b0f0b" } = {}) {
    const w = this.measure(str, size, bold);
    const px = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
    this.ops.push(`BT ${hex(color)} rg /${bold ? "F2" : "F1"} ${size} Tf ${px.toFixed(2)} ${(this.height - y).toFixed(2)} Td (${esc(str)}) Tj ET`);
  }
  line(x1, y1, x2, y2, { width = 0.7, color = "#dcebd9" } = {}) {
    this.ops.push(`${hex(color)} RG ${width} w ${x1} ${this.height - y1} m ${x2} ${this.height - y2} l S`);
  }
  rect(x, y, w, h, color = "#f1f8f0") {
    this.ops.push(`${hex(color)} rg ${x} ${this.height - y - h} ${w} ${h} re f`);
  }
  wrap(str, maxW, size = 11, bold = false) {
    const out = [];
    for (const para of String(str ?? "").split(/\r?\n/)) {
      let line = "";
      for (const word of para.split(/\s+/).filter(Boolean)) {
        const test = line ? line + " " + word : word;
        if (this.measure(test, size, bold) > maxW && line) { out.push(line); line = word; } else line = test;
      }
      out.push(line);
    }
    return out;
  }
  blob() {
    const objs = [];
    const add = (s) => objs.push(s) && objs.length;
    add("<< /Type /Catalog /Pages 2 0 R >>");
    const kids = this.pages.map((_, i) => `${5 + i * 2} 0 R`).join(" ");
    add(`<< /Type /Pages /Kids [${kids}] /Count ${this.pages.length} >>`);
    add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>");
    add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>");
    this.pages.forEach((ops, i) => {
      const content = ops.join("\n");
      add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${this.width} ${this.height}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${6 + i * 2} 0 R >>`);
      add(`<< /Length ${content.length} >>\nstream\n${content}\nendstream`);
    });
    let out = "%PDF-1.4\n";
    const offsets = [];
    objs.forEach((o, i) => { offsets.push(out.length); out += `${i + 1} 0 obj\n${o}\nendobj\n`; });
    const xref = out.length;
    out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offsets.map((o) => String(o).padStart(10, "0") + " 00000 n \n").join("");
    out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
    const bytes = new Uint8Array(out.length);
    for (let i = 0; i < out.length; i++) bytes[i] = out.charCodeAt(i) & 255;
    return new Blob([bytes], { type: "application/pdf" });
  }
}
