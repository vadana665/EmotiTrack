import axios from "axios";

export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const TOKEN_KEY = "emotitrack.token";

// The JWT is kept in sessionStorage so it is cleared when the tab closes.
export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (token) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

const client = axios.create({ baseURL: API_URL, timeout: 60000 });

client.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (fn) => {
  onUnauthorized = fn;
};

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const isAuthCall = error.config?.url?.startsWith("/auth/login");
    if (error.response?.status === 401 && !isAuthCall) onUnauthorized();
    return Promise.reject(error);
  },
);

/** Human-readable message from the backend's {success:false, error:{message}} shape. */
export function errorMessage(error, fallback = "Something went wrong. Please try again.") {
  if (!error?.response) return "Cannot reach the EmotiTrack server. Is the backend running?";
  const data = error.response.data;
  const details = data?.error?.details;
  if (Array.isArray(details) && details.length) {
    return details.map((d) => d.message || d.msg).filter(Boolean).join(" ");
  }
  return data?.error?.message || data?.detail || fallback;
}

const body = (promise) => promise.then((r) => r.data);

export const api = {
  health: () => body(client.get("/health")),

  register: (payload) => body(client.post("/auth/register", payload)),
  login: (username, password) => body(client.post("/auth/login", { username, password })),
  logout: () => body(client.post("/auth/logout")),
  me: () => body(client.get("/auth/me")),

  createEntry: (payload) => body(client.post("/journal", payload)),
  listEntries: (limit = 50, offset = 0) => body(client.get("/journal", { params: { limit, offset } })),
  getEntry: (id) => body(client.get(`/journal/${id}`)),
  deleteEntry: (id) => client.delete(`/journal/${id}`),

  analyze: (payload) => body(client.post("/analysis/analyze", payload)),
  classifyText: (text) => body(client.post("/analysis/emotion", { text })),
  trends: (days = 30) => body(client.get("/analysis/trends", { params: { days } })),
  detectTriggers: () => body(client.post("/analysis/trigger")),
  storedTriggers: () => body(client.get("/analysis/triggers")),

  chat: (message, history, useJournalPatterns = true) =>
    body(client.post("/chat", { message, history, use_journal_patterns: useJournalPatterns })),

  insightCandidates: (periodStart, periodEnd) =>
    body(client.get("/insights", { params: { period_start: periodStart || undefined, period_end: periodEnd || undefined } })),
  shareInsights: (payload) => body(client.post("/insights/share", payload)),
  sharedInsights: () => body(client.get("/shared-insights")),
  sharedInsight: (id) => body(client.get(`/shared-insights/${id}`)),
  revokeInsight: (id) => body(client.post(`/shared-insights/${id}/revoke`)),
};
