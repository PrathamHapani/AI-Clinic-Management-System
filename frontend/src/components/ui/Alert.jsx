import { cn } from "@/lib/cn";

const tones = {
  error: "border-red-200 bg-red-50 text-red-800",
  warning: "border-amber-200 bg-amber-50 text-amber-900",
  info: "border-primary-100 bg-primary-50 text-primary-800",
  success: "border-emerald-200 bg-emerald-50 text-emerald-800",
};

export function Alert({ tone = "info", className, children, ...props }) {
  return (
    <div
      role="alert"
      className={cn("rounded-lg border px-3 py-2 text-sm", tones[tone], className)}
      {...props}
    >
      {children}
    </div>
  );
}
