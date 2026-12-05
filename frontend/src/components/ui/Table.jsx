import { cn } from "@/lib/cn";

export function Table({ className, children }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className={cn("min-w-full text-left text-sm", className)}>{children}</table>
    </div>
  );
}

export function THead({ children }) {
  return <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">{children}</thead>;
}

export function Th({ children, className }) {
  return <th className={cn("px-4 py-3 font-medium", className)}>{children}</th>;
}

export function Td({ children, className }) {
  return <td className={cn("border-t border-slate-100 px-4 py-3 text-slate-700", className)}>{children}</td>;
}
