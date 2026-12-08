"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";

import { api } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/api-error";

type State = "verifying" | "success" | "error";

export default function VerifyEmailPage() {
  return (
    <React.Suspense fallback={null}>
      <VerifyEmailContent />
    </React.Suspense>
  );
}

function VerifyEmailContent() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = React.useState<State>("verifying");
  const [message, setMessage] = React.useState("");

  React.useEffect(() => {
    if (!token) {
      setState("error");
      setMessage("This verification link is missing its token.");
      return;
    }
    let cancelled = false;
    (async () => {
      const { error } = await api.POST("/api/v1/auth/verify-email", { body: { token } });
      if (cancelled) return;
      if (error) {
        setState("error");
        setMessage(apiErrorMessage(error, "This verification link is invalid or has expired."));
      } else {
        setState("success");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-surface-card p-8 text-center shadow-sm">
      {state === "verifying" ? (
        <>
          <Loader2 className="mx-auto h-10 w-10 animate-spin text-slate-400" />
          <p className="mt-3 text-sm text-slate-500">Verifying your email…</p>
        </>
      ) : null}
      {state === "success" ? (
        <>
          <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
          <h1 className="mt-3 font-display text-xl font-extrabold text-ink-900">
            Email verified
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Your email is confirmed — you can now pitch and publish campaigns.
          </p>
        </>
      ) : null}
      {state === "error" ? (
        <>
          <XCircle className="mx-auto h-10 w-10 text-rose-600" />
          <h1 className="mt-3 font-display text-xl font-extrabold text-ink-900">
            Verification failed
          </h1>
          <p className="mt-2 text-sm text-slate-500">{message}</p>
        </>
      ) : null}

      <Link
        href="/login"
        className="mt-6 inline-block text-sm font-semibold text-emerald-700 hover:underline"
      >
        Back to sign in
      </Link>
    </div>
  );
}
