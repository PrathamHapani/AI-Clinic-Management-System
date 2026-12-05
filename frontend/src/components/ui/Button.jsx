import { Slot } from "@radix-ui/react-slot";
import { cn } from "@/lib/cn";

const variants = {
  primary:
    "bg-primary-600 text-white hover:bg-primary-700 disabled:bg-slate-300",
  secondary:
    "bg-white text-slate-800 border border-slate-200 hover:bg-slate-50",
  accent: "bg-accent-600 text-white hover:bg-accent-700",
  ghost: "bg-transparent text-slate-700 hover:bg-slate-100",
  danger: "bg-red-600 text-white hover:bg-red-700",
};

const sizes = {
  sm: "h-8 px-3 text-sm",
  md: "h-10 px-4 text-sm",
  lg: "h-11 px-5 text-base",
};

export function Button({
  className,
  variant = "primary",
  size = "md",
  asChild = false,
  ...props
}) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg font-medium transition disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    />
  );
}
