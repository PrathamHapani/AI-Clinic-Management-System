import { format, parseISO } from "date-fns";

export function formatClinicDateTime(iso, timeZone = "Asia/Kolkata") {
  if (!iso) return "—";
  try {
    const d = typeof iso === "string" ? parseISO(iso) : iso;
    return new Intl.DateTimeFormat("en-IN", {
      timeZone,
      dateStyle: "medium",
      timeStyle: "short",
    }).format(d);
  } catch {
    return String(iso);
  }
}

export function formatClinicDate(iso, timeZone = "Asia/Kolkata") {
  if (!iso) return "—";
  try {
    const d = typeof iso === "string" ? parseISO(iso) : iso;
    return new Intl.DateTimeFormat("en-IN", {
      timeZone,
      dateStyle: "medium",
    }).format(d);
  } catch {
    return String(iso);
  }
}

export function toInputDate(iso) {
  if (!iso) return "";
  try {
    return format(parseISO(iso), "yyyy-MM-dd");
  } catch {
    return "";
  }
}
