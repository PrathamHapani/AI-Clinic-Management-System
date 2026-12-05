const formatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
});

export function formatInr(value) {
  const n = Number(value);
  if (Number.isNaN(n)) return "—";
  return formatter.format(n);
}
