import { cn } from "@/lib/cn";

export function Spinner({ className }) {
  return (
    <div
      role="status"
      aria-label="Loading"
      className={cn(
        "h-5 w-5 animate-spin rounded-full border-2 border-slate-200 border-t-primary-600",
        className,
      )}
    />
  );
}
