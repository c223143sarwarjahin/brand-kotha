"use client";

import * as React from "react";
import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";

const schema = z.object({ email: z.string().email("Enter a valid email address.") });
type FormValues = z.infer<typeof schema>;

export default function ForgotPasswordPage() {
  const [sent, setSent] = React.useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  async function onSubmit(values: FormValues) {
    // Always a generic success (app/modules/auth/router.py never reveals
    // whether the account exists), so the UI doesn't need to branch either.
    await api.POST("/api/v1/auth/forgot-password", { body: values });
    setSent(true);
  }

  if (sent) {
    return (
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-surface-card p-8 text-center shadow-sm">
        <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
        <h1 className="mt-3 font-display text-xl font-extrabold text-ink-900">Check your email</h1>
        <p className="mt-2 text-sm text-slate-500">
          If an account exists for that email, we&apos;ve sent a link to reset your password.
        </p>
        <Link
          href="/login"
          className="mt-6 inline-block text-sm font-semibold text-emerald-700 hover:underline"
        >
          Back to sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-surface-card p-8 shadow-sm">
      <div className="mb-6 text-center">
        <h1 className="font-display text-2xl font-extrabold text-ink-900">Reset your password</h1>
        <p className="mt-1 text-sm text-slate-500">
          Enter your account email and we&apos;ll send you a reset link.
        </p>
      </div>

      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)}>
        <div>
          <Label htmlFor="email">Email Address</Label>
          <Input id="email" type="email" placeholder="you@domain.com" {...register("email")} />
          <FieldError message={errors.email?.message} />
        </div>

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? "Sending…" : "Send Reset Link"}
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-slate-500">
        <Link href="/login" className="font-semibold text-emerald-700 hover:underline">
          Back to sign in
        </Link>
      </p>
    </div>
  );
}
