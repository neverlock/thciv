export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  const sign = n < 0 ? "−" : "";
  const body = (div, digits, unit) => sign + (a / div).toFixed(digits).replace(/\.0$/, "") + unit;
  if (a >= 1e12) return body(1e12, a >= 1e13 ? 1 : 2, " ล้านล้าน");
  if (a >= 1e9) return body(1e9, a >= 1e11 ? 0 : 1, " พันล้าน");
  if (a >= 1e6) return body(1e6, a >= 1e8 ? 0 : 1, " ล้าน");
  if (a >= 1e3) return body(1e3, a >= 1e5 ? 0 : 1, " พัน");
  return sign + String(Math.round(a));
}

export const money = (n) => (n == null ? "–" : "฿" + compact(n));
export const dollars = (n) => (n == null ? "–" : "฿" + Math.round(n).toLocaleString("th-TH"));
export const int = (n) => (n == null ? "–" : Math.round(n).toLocaleString("th-TH"));
export const pct = (x, d = 1) => (x == null ? "–" : (x * 100).toFixed(d) + "%");

export function yieldValue(y, v) {
  return y.unit === "usd" || y.unit === "thb" ? money(v) : compact(v);
}

export function popShort(n) {
  if (n >= 1e7) return Math.round(n / 1e6) + "M";
  if (n >= 1e6) return (n / 1e6).toFixed(1) + "M";
  return Math.round(n / 1e3) + "K";
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
