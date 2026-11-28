const API_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");
const TOKEN_KEY = "doodoc.access_token";

export function getAccessToken() { return window.localStorage.getItem(TOKEN_KEY) || ""; }
export function setAccessToken(token) { if (token) window.localStorage.setItem(TOKEN_KEY, token); else window.localStorage.removeItem(TOKEN_KEY); }

export async function apiRequest(path, options = {}) {
  const { body, ...rest } = options;
  const headers = new Headers(rest.headers || {});
  const token = getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (body && !(body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_URL}${path}`, { ...rest, headers, body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined });
  if (!response.ok) {
    let payload = null;
    try { payload = await response.json(); } catch { /* keep the HTTP status */ }
    const error = new Error(payload?.detail || `Request failed with ${response.status}`);
    error.status = response.status; error.response = payload; throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

const endpoints = { documents: "/v1/documents", transactions: "/v1/transactions", invoices: "/v1/invoices" };
function normalizeDocument(item) { return { ...item, file: item.storage_key, filename: item.original_filename, created: item.created_at }; }
function normalizeTransaction(item) { return { ...item, date: item.transaction_date, document: item.document_id, created: item.created_at }; }
function normalizeInvoice(item) { return { ...item, created: item.created_at }; }
function normalize(name, item) { return name === "documents" ? normalizeDocument(item) : name === "transactions" ? normalizeTransaction(item) : normalizeInvoice(item); }

export async function listRecords(name, { signal } = {}) { return (await apiRequest(endpoints[name], { signal })).map((item) => normalize(name, item)); }
export async function createRecord(name, payload) { return normalize(name, await apiRequest(endpoints[name], { method: "POST", body: payload })); }
export async function updateRecord(name, id, payload) { return normalize(name, await apiRequest(`${endpoints[name]}/${id}`, { method: "PUT", body: payload })); }
export function deleteRecord(name, id) { return apiRequest(`${endpoints[name]}/${id}`, { method: "DELETE" }); }
export async function uploadDocument(file, name) { const body = new FormData(); body.append("name", name); body.append("file", file); return normalizeDocument(await apiRequest("/v1/documents/upload", { method: "POST", body })); }
export async function fileUrl(document) {
  const response = await fetch(`${API_URL}/v1/documents/${document.id}/download`, { headers: { Authorization: `Bearer ${getAccessToken()}` } });
  if (!response.ok) throw new Error("Document could not be opened");
  return URL.createObjectURL(await response.blob());
}

export const authApi = {
  login: (email, password) => apiRequest("/v1/auth/login", { method: "POST", body: { email, password } }),
  signup: (payload) => apiRequest("/v1/auth/signup", { method: "POST", body: payload }),
  me: () => apiRequest("/v1/me"),
};
