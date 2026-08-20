const DAY_MS = 24 * 60 * 60 * 1000;

/** Canvas timestamps are stored naive-UTC by the backend; re-attach the Z before parsing. */
export function parseUtc(value: string | null): Date | null {
  if (!value) return null;
  const normalized = value.endsWith("Z") || value.includes("+") ? value : `${value}Z`;
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDateTime(value: string | null): string {
  const date = parseUtc(value);
  if (!date) return "No due date";
  return date.toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatRelative(value: string | null): string {
  const date = parseUtc(value);
  if (!date) return "";
  const days = Math.round((date.getTime() - Date.now()) / DAY_MS);
  if (days < -1) return `${Math.abs(days)} days overdue`;
  if (days === -1) return "Due yesterday";
  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  return `Due in ${days} days`;
}

export function urgencyClass(value: string | null): string {
  const date = parseUtc(value);
  if (!date) return "border-slate-700";
  const days = (date.getTime() - Date.now()) / DAY_MS;
  if (days < 0) return "border-red-500";
  if (days < 1) return "border-orange-400";
  if (days < 3) return "border-amber-400";
  return "border-emerald-500";
}

export function toIsoDate(date: Date): string {
  const offset = date.getTimezoneOffset() * 60 * 1000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 10);
}

export function monthGrid(anchor: Date): Date[] {
  const firstOfMonth = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
  const start = new Date(firstOfMonth);
  start.setDate(start.getDate() - start.getDay());
  return Array.from({ length: 42 }, (_, index) => {
    const day = new Date(start);
    day.setDate(start.getDate() + index);
    return day;
  });
}
