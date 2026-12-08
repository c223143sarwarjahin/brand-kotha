"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { api } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/api-error";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";

const schema = z
  .object({
    new_password: z
      .string()
      .min(8, "At least 8 characters.")
      .regex(/[A-Za-z]/, "Must include a letter.")
      .regex(/\d/, "Must include a digit."),
    confirm_password: z.string(),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Passwords don't match.",
    path: ["confirm_password"],
  });
type FormValues = z.infer<typeof schema>;

export default function ResetPasswordPage() {
  return (
    <React.Suspense fallback={null}>
      <ResetPasswordForm />
    </React.Suspense>
  );
}

function ResetPasswordForm() {
  const router = useRouter();
  const token = useSearchParams().get("token") ?? "";

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  async function onSubmit(values: FormValues) {
    if (!token) {
      toast.error("This reset link is missing its token — request a new one.");
      return;
    }
    const { error } = await api.POST("/api/v1/auth/reset-password", {
      body: { token, new_password: values.new_password },
    });
    if (error) {
      toast.error(apiErrorMessage(error, "This reset link is invalid or has expired."));
      return;
    }
    toast.success("Password reset — sign in with your new password.");
    router.push("/login");
  }

  return (
    <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-surface-card p-8 shadow-sm">
      <div className="mb-6 text-center">
        <h1 className="font-display text-2xl font-extrabold text-ink-900">Set a new password</h1>
      </div>

      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)}>
        <div>
          <Label htmlFor="new_password">New Password</Label>
          <Input id="new_password" type="password" {...register("new_password")} />
          <FieldError message={errors.new_password?.message} />
        </div>
        <div>
          <Label htmlFor="confirm_password">Confirm Password</Label>
          <Input id="confirm_password" type="password" {...register("confirm_password")} />
          <FieldError message={errors.confirm_password?.message} />
        </div>

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? "Resetting…" : "Reset Password"}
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
