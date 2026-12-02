export const formatDate = (iso, opts = { day: "numeric", month: "short", year: "numeric" }) =>
  iso ? new Date(iso).toLocaleDateString(undefined, opts) : "";

export const formatDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";

export const pct = (value, digits = 0) => `${((value || 0) * 100).toFixed(digits)}%`;

export const isoDay = (date) => date.toISOString().slice(0, 10);
