"use client";

import * as React from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";

import { apiErrorMessage } from "@/lib/api-error";
import { Button } from "@/components/ui/button";

/** The four-state pattern (B0) every data screen renders through: loading,
 * error, empty, or the real content — so no screen has to hand-roll its
 * own spinner/error copy. */
export interface QueryStateProps {
  isLoading: boolean;
  isError: boolean;
  error?: unknown;
  isEmpty?: boolean;
  onRetry?: () => void;
  emptyTitle?: string;
  emptyDescription?: string;
  emptyIcon?: React.ReactNode;
  children: React.ReactNode;
}

export function QueryState({
  isLoading,
  isError,
  error,
  isEmpty,
  onRetry,
  emptyTitle = "Nothing here yet",
  emptyDescription,
  emptyIcon,
  children,
}: QueryStateProps) {
  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-slate-400">
        <Loader2 className="h-6 w-6 animate-spin" />
        <p className="text-sm">Loading…</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-rose-200 bg-rose-50 py-16 text-center">
        <AlertTriangle className="h-6 w-6 text-rose-500" />
        <p className="max-w-sm text-sm font-medium text-rose-700">
          {apiErrorMessage(error, "Couldn't load this right now.")}
        </p>
        {onRetry ? (
          <Button variant="outline" size="sm" onClick={onRetry}>
            Try again
          </Button>
        ) : null}
      </div>
    );
  }

  if (isEmpty) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-slate-300 py-16 text-center">
        {emptyIcon ?? <Inbox className="h-6 w-6 text-slate-400" />}
        <p className="font-display text-sm font-bold text-ink-800">{emptyTitle}</p>
        {emptyDescription ? (
          <p className="max-w-sm text-sm text-slate-500">{emptyDescription}</p>
        ) : null}
      </div>
    );
  }

  return <>{children}</>;
}
