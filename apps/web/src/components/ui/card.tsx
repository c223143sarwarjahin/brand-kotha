import * as React from "react";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export const Card: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({ className, ...props }) => (
  <div
    className={twMerge(
      clsx("rounded-2xl border border-slate-200 bg-surface-card p-5 shadow-sm", className),
    )}
    {...props}
  />
);

export const CardHeader: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className,
  ...props
}) => <div className={twMerge(clsx("mb-4", className))} {...props} />;

export const CardTitle: React.FC<React.HTMLAttributes<HTMLHeadingElement>> = ({
  className,
  ...props
}) => (
  <h3
    className={twMerge(clsx("font-display text-base font-bold text-ink-900", className))}
    {...props}
  />
);
