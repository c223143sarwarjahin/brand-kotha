import * as React from "react";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: "default" | "success" | "warning" | "error" | "match" | "dark";
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant = "default",
  children,
  ...props
}) => {
  const baseStyles =
    "inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border";

  const variants = {
    default: "bg-slate-100 text-slate-700 border-slate-200",
    success: "bg-emerald-50 text-emerald-700 border-emerald-200",
    warning: "bg-amber-50 text-amber-800 border-amber-200",
    error: "bg-rose-50 text-rose-700 border-rose-200",
    match: "bg-emerald-50 text-emerald-800 border-emerald-200",
    dark: "bg-ink-900 text-white border-ink-900",
  };

  return (
    <span className={twMerge(clsx(baseStyles, variants[variant], className))} {...props}>
      {children}
    </span>
  );
};

/** Match-score badge: color follows the same thresholds as the prototype
 * (>=75 emerald, >=50 amber, else slate) — `score` is 0-100. */
export function MatchScoreBadge({ score }: { score: number }) {
  const variant = score >= 75 ? "match" : score >= 50 ? "warning" : "default";
  return <Badge variant={variant}>{score}% Match</Badge>;
}
