"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { Briefcase, Sparkles } from "lucide-react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { api } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/api-error";
import { useAuthStore } from "@/stores/auth-store";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";

const schema = z.object({
  role: z.enum(["CREATOR", "BRAND"]),
  display_name: z.string().min(1, "Tell us your name or brand name."),
  email: z.string().email("Enter a valid email address."),
  password: z
    .string()
    .min(8, "At least 8 characters.")
    .regex(/[A-Za-z]/, "Must include a letter.")
    .regex(/\d/, "Must include a digit."),
});
type FormValues = z.infer<typeof schema>;

const ROLE_CARDS = [
  {
    value: "CREATOR" as const,
    icon: Sparkles,
    title: "I'm a Creator",
    description: "Browse briefs, pitch rates in ৳ & get hired.",
  },
  {
    value: "BRAND" as const,
    icon: Briefcase,
    title: "I'm a Brand",
    description: "Post content briefs & hire vetted influencers.",
  },
];

function RegisterForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const setAuth = useAuthStore((s) => s.setAuth);
  const initialRole = searchParams.get("role") === "BRAND" ? "BRAND" : "CREATOR";

  const {
    register,
    handleSubmit,
    control,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { role: initialRole },
  });

  const selectedRole = watch("role");

  async function onSubmit(values: FormValues) {
    const { data, error } = await api.POST("/api/v1/auth/register", { body: values });
    if (error) {
      toast.error(apiErrorMessage(error, "Could not create your account."));
      return;
    }
    setAuth(data.access_token, data.user);
    toast.success("Welcome to BrandKotha! Let's finish setting up your profile.");
    router.push("/onboarding");
  }

  return (
    <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-surface-card p-8 shadow-sm">
      <div className="mb-6 text-center">
        <h1 className="font-display text-2xl font-extrabold text-ink-900">Join BrandKotha</h1>
        <p className="mt-1 text-sm text-slate-500">
          Select your account role to begin. Roles enforce strict RBAC permissions.
        </p>
      </div>

      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)}>
        <Controller
          control={control}
          name="role"
          render={({ field }) => (
            <div className="grid grid-cols-2 gap-3">
              {ROLE_CARDS.map((card) => {
                const Icon = card.icon;
                const isActive = field.value === card.value;
                return (
                  <button
                    key={card.value}
                    type="button"
                    onClick={() => field.onChange(card.value)}
                    className={`rounded-xl border-2 p-4 text-left transition-colors ${
                      isActive
                        ? "border-emerald-600 bg-emerald-50"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <Icon
                      className={`h-5 w-5 ${isActive ? "text-emerald-600" : "text-slate-400"}`}
                    />
                    <p className="mt-2 font-display text-sm font-bold text-ink-900">
                      {card.title}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-500">{card.description}</p>
                  </button>
                );
              })}
            </div>
          )}
        />

        <div>
          <Label htmlFor="display_name">
            {selectedRole === "BRAND" ? "Brand Name" : "Full Display Name"}
          </Label>
          <Input
            id="display_name"
            placeholder={selectedRole === "BRAND" ? "e.g. Aarong Glow Botanicals" : "e.g. Nadia Rahman"}
            {...register("display_name")}
          />
          <FieldError message={errors.display_name?.message} />
        </div>

        <div>
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            placeholder="you@brandkotha.com"
            autoComplete="email"
            {...register("email")}
          />
          <FieldError message={errors.email?.message} />
        </div>

        <div>
          <Label htmlFor="password">Password (min 8 characters)</Label>
          <Input
            id="password"
            type="password"
            placeholder="Create a strong password"
            autoComplete="new-password"
            {...register("password")}
          />
          <FieldError message={errors.password?.message} />
        </div>

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? "Creating account…" : "Continue to Profile Setup →"}
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-slate-500">
        Already have an account?{" "}
        <Link href="/login" className="font-semibold text-emerald-700 hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <React.Suspense fallback={null}>
      <RegisterForm />
    </React.Suspense>
  );
}
