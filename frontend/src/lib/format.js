const arabicNumbers = new Intl.NumberFormat("ar-DZ");

export function formatNumber(value) {
  const number = Number(value || 0);
  return Number.isFinite(number) ? arabicNumbers.format(number) : "٠";
}

export function formatRelativeTime(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const now = new Date();
  const diffSeconds = Math.max(0, Math.round((now.getTime() - date.getTime()) / 1000));
  if (diffSeconds < 45) return "الآن";
  const minutes = Math.round(diffSeconds / 60);
  if (minutes < 60) return `منذ ${minutes === 1 ? "دقيقة" : minutes === 2 ? "دقيقتين" : minutes <= 10 ? `${minutes} دقائق` : `${minutes} دقيقة`}`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `منذ ${hours === 1 ? "ساعة" : hours === 2 ? "ساعتين" : hours <= 10 ? `${hours} ساعات` : `${hours} ساعة`}`;
  const days = Math.round(hours / 24);
  if (days < 7) return `منذ ${days === 1 ? "يوم" : days === 2 ? "يومين" : days <= 10 ? `${days} أيام` : `${days} يوماً`}`;
  const sameYear = date.getFullYear() === now.getFullYear();
  return new Intl.DateTimeFormat("ar-DZ", {
    day: "numeric",
    month: "short",
    ...(sameYear ? {} : { year: "numeric" }),
  }).format(date);
}

export function formatLatency(ms) {
  if (ms == null) return "";
  if (ms < 1000) return `${Math.round(ms)} مللي ثانية`;
  return `${(ms / 1000).toFixed(1)} ثانية`;
}

export function truncate(text, limit = 120) {
  const value = (text || "").replace(/\s+/g, " ").trim();
  if (value.length <= limit) return value;
  return `${value.slice(0, limit).replace(/\s+\S*$/, "")}…`;
}

export async function copyToClipboard(text) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // fall through to legacy path
  }
  try {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    document.body.removeChild(area);
    return true;
  } catch {
    return false;
  }
}
