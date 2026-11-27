import { guessCategory } from "./categories";

// Reads receipts in the browser, so the picture never leaves the customer's device to be read.
// The reading engine files are served from the site's own static folder.
const base = () => `${window.location.origin}/static/`;
const loaded = {};

function loadScript(name) {
  if (!loaded[name]) {
    loaded[name] = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = base() + name;
      s.async = true;
      s.onload = resolve;
      s.onerror = () => { delete loaded[name]; reject(new Error("Could not load " + name)); };
      document.head.appendChild(s);
    });
  }
  return loaded[name];
}

async function pdfToText(file) {
  await loadScript("pdfjs.min.js");
  const pdfjs = window.pdfjsLib;
  pdfjs.GlobalWorkerOptions.workerSrc = base() + "pdfjs.worker.min.js";
  const pdf = await pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) }).promise;
  let text = "";
  const pages = Math.min(pdf.numPages, 3);
  for (let i = 1; i <= pages; i++) {
    const page = await pdf.getPage(i);
    const content = await page.getTextContent();
    // Rebuild lines from the text positions.
    const rows = new Map();
    for (const it of content.items) {
      const y = Math.round(it.transform[5] / 3);
      rows.set(y, [...(rows.get(y) || []), it]);
    }
    [...rows.entries()]
      .sort((a, b) => b[0] - a[0])
      .forEach(([, items]) => { text += items.sort((a, b) => a.transform[4] - b.transform[4]).map((x) => x.str).join(" ") + "\n"; });
  }
  if (text.replace(/\s/g, "").length > 25) return { text };
  // A scanned PDF has no text inside, so read the first page as a picture instead.
  const page = await pdf.getPage(1);
  const viewport = page.getViewport({ scale: 2 });
  const canvas = document.createElement("canvas");
  canvas.width = viewport.width;
  canvas.height = viewport.height;
  await page.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
  return { image: canvas };
}

async function readImage(image, onProgress) {
  await loadScript("tesseract.min.js");
  const worker = await window.Tesseract.createWorker("eng", 1, {
    workerPath: base() + "tesseract-worker.min.js",
    corePath: base(),
    langPath: base(),
    logger: (m) => { if (m.status === "recognizing text" && onProgress) onProgress(m.progress); },
  });
  try {
    const { data } = await worker.recognize(image);
    return data.text || "";
  } finally {
    await worker.terminate();
  }
}

export async function readReceipt(file, onProgress) {
  let text = "";
  if (file.type === "application/pdf") {
    const r = await pdfToText(file);
    text = r.text ?? (await readImage(r.image, onProgress));
  } else {
    text = await readImage(file, onProgress);
  }
  return { text, fields: parseReceipt(text) };
}

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const pad = (n) => String(n).padStart(2, "0");

function validDate(y, m, d) {
  if (y < 100) y += 2000;
  if (y < 2000 || y > new Date().getFullYear() + 1 || m < 1 || m > 12 || d < 1 || d > 31) return "";
  const dt = new Date(Date.UTC(y, m - 1, d));
  if (dt.getUTCMonth() !== m - 1) return "";
  return `${y}-${pad(m)}-${pad(d)}`;
}

export function findDate(text) {
  let m;
  if ((m = text.match(/\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b/))) {
    const r = validDate(+m[1], +m[2], +m[3]);
    if (r) return r;
  }
  const re = /\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2}|\d{4})\b/g;
  while ((m = re.exec(text))) {
    const r = validDate(+m[3], +m[2], +m[1]); // UK order: day first
    if (r) return r;
  }
  const re2 = /\b(\d{1,2})(?:st|nd|rd|th)?[\s\-]+([A-Za-z]{3,9})[\s,\-]+(\d{2,4})\b/g;
  while ((m = re2.exec(text))) {
    const mi = MONTHS.indexOf(m[2].slice(0, 3).toLowerCase());
    if (mi >= 0) {
      const r = validDate(+m[3], mi + 1, +m[1]);
      if (r) return r;
    }
  }
  const re3 = /\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b/g;
  while ((m = re3.exec(text))) {
    const mi = MONTHS.indexOf(m[1].slice(0, 3).toLowerCase());
    if (mi >= 0) {
      const r = validDate(+m[3], mi + 1, +m[2]);
      if (r) return r;
    }
  }
  return "";
}

const AMOUNT = /(?:£|GBP|€)?\s?(\d{1,3}(?:,\d{3})+|\d+)[.,](\d{2})(?!\d)/g;

function amountsIn(line) {
  const out = [];
  let m;
  AMOUNT.lastIndex = 0;
  while ((m = AMOUNT.exec(line))) out.push(Number(m[1].replace(/,/g, "") + "." + m[2]));
  return out;
}

export function findTotal(lines) {
  const strong = /(grand\s*total|total\s*(?:due|to\s*pay|payable|gbp|£)|amount\s*(?:due|paid|payable)|balance\s*due|to\s*pay|card\s*payment|paid\b)/i;
  const total = /\btotal\b/i;
  const skip = /(sub\s*-?\s*total|net\b|vat|tax|change|cash\b|saving|discount|items?\b)/i;
  for (const re of [strong, total]) {
    const hits = [];
    lines.forEach((l, i) => {
      if (re.test(l) && !(re === total && skip.test(l))) {
        const a = amountsIn(l);
        const next = a.length ? a : amountsIn(lines[i + 1] || "");
        if (next.length) hits.push(Math.max(...next));
      }
    });
    if (hits.length) return Math.max(...hits);
  }
  const all = lines.flatMap(amountsIn);
  return all.length ? Math.max(...all) : 0;
}

export function findVat(lines, total) {
  let best = 0;
  lines.forEach((l, i) => {
    if (!/\bvat\b|\btax\b/i.test(l) || /vat\s*(?:no|number|reg)|gb\s?\d{3}/i.test(l)) return;
    let a = amountsIn(l.replace(/\d{1,2}(?:\.\d+)?\s*%/g, ""));
    if (!a.length) a = amountsIn((lines[i + 1] || "").replace(/\d{1,2}(?:\.\d+)?\s*%/g, ""));
    a = a.filter((x) => x > 0 && (!total || x < total));
    if (a.length) best = Math.max(best, a[a.length - 1] > 0 && a.length > 1 ? Math.min(...a.filter((x) => x > 0)) : a[0]);
  });
  return best;
}

export function findMerchant(lines) {
  const bad = /(receipt|invoice|tax invoice|vat\b|tel\b|phone|www\.|http|@|date|order|table|thank|welcome|customer|copy|^\d)/i;
  for (const raw of lines.slice(0, 10)) {
    const l = raw.replace(/[^A-Za-z0-9&'.,\- ]/g, " ").replace(/\s+/g, " ").trim();
    const letters = (l.match(/[A-Za-z]/g) || []).length;
    if (l.length >= 3 && l.length <= 48 && letters >= 3 && letters / l.length > 0.6 && !bad.test(l)) return l;
  }
  return "";
}

export function parseReceipt(text) {
  const lines = String(text || "").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const total = findTotal(lines);
  const merchant = findMerchant(lines);
  return {
    supplier: merchant,
    date: findDate(text || ""),
    amount: total ? total.toFixed(2) : "",
    vat: findVat(lines, total) ? findVat(lines, total).toFixed(2) : "",
    category: (() => { const g = guessCategory(merchant); return g !== "Other expenses" ? g : guessCategory(lines.slice(0, 40).join(" ")); })(),
  };
}
