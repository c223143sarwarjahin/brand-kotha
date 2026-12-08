"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { api } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/api-error";
import { useAuthStore } from "@/stores/auth-store";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";

const schema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});
type FormValues = z.infer<typeof schema>;

const DASHBOARD_BY_ROLE: Record<string, string> = {
  CREATOR: "/creator/dashboard",
  BRAND: "/brand/dashboard",
  ADMIN: "/admin/overview",
};

export default function LoginPage() {
  const router = useRouter();
  const setAuth = useAuthStore((s) => s.setAuth);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const user = useAuthStore((s) => s.user);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  React.useEffect(() => {
    if (isAuthenticated && user) {
      router.replace(DASHBOARD_BY_ROLE[user.role] ?? "/");
    }
  }, [isAuthenticated, user, router]);

  async function onSubmit(values: FormValues) {
    const { data, error } = await api.POST("/api/v1/auth/login", { body: values });
    if (error) {
      toast.error(apiErrorMessage(error, "Incorrect email or password."));
      return;
    }
    setAuth(data.access_token, data.user);
    router.push(DASHBOARD_BY_ROLE[data.user.role] ?? "/");
  }

  return (
    <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-surface-card p-8 shadow-sm">
      <div className="mb-6 text-center">
        <h1 className="font-display text-2xl font-extrabold text-ink-900">
          Sign in to BrandKotha
        </h1>
        <p className="mt-1 text-sm text-slate-500">Access your Creator or Brand dashboard</p>
      </div>

      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)}>
        <div>
          <Label htmlFor="email">Email Address</Label>
          <Input
            id="email"
            type="email"
            placeholder="you@domain.com"
            autoComplete="email"
            {...register("email")}
          />
          <FieldError message={errors.email?.message} />
        </div>

        <div>
          <div className="flex items-center justify-between">
            <Label htmlFor="password">Password</Label>
            <Link
              href="/forgot-password"
              className="mb-1.5 text-xs font-semibold text-emerald-700 hover:underline"
            >
              Forgot password?
            </Link>
          </div>
          <Input
            id="password"
            type="password"
            placeholder="••••••••"
            autoComplete="current-password"
            {...register("password")}
          />
          <FieldError message={errors.password?.message} />
        </div>

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? "Signing in…" : "Sign In"}
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-slate-500">
        New to BrandKotha?{" "}
        <Link href="/register" className="font-semibold text-emerald-700 hover:underline">
          Create an account
        </Link>
      </p>
    </div>
  );
}
