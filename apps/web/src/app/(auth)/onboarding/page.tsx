"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { api } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/api-error";
import { useAuthStore } from "@/stores/auth-store";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label, Select, Textarea } from "@/components/ui/input";

const NICHES = ["Beauty", "Skincare", "Fashion", "Food", "Tech", "Lifestyle", "Fitness", "Travel"];
const CITIES = ["Dhaka", "Chattogram", "Sylhet", "Khulna", "Rajshahi", "Barishal", "Rangpur"];
const PLATFORMS = ["INSTAGRAM", "FACEBOOK", "YOUTUBE", "TIKTOK"] as const;

const creatorSchema = z.object({
  handle: z.string().min(2, "Pick a handle.").max(80),
  city: z.string().min(1, "Select a city."),
  niche: z.string().min(1, "Select your primary niche."),
  platform: z.enum(PLATFORMS),
  followers_count: z.coerce.number().int().min(0, "Enter your follower count."),
  rate_or_budget_bdt: z.coerce.number().int().min(0, "Enter your base rate."),
  bio: z.string().max(2000).optional(),
  portfolio_url: z.string().url("Enter a valid URL.").optional().or(z.literal("")),
});
type CreatorFormValues = z.input<typeof creatorSchema>;
type CreatorFormOutput = z.output<typeof creatorSchema>;

const brandSchema = z.object({
  brand_name: z.string().min(1, "Enter your brand name."),
  industry: z.string().min(1, "Select an industry."),
  website_url: z.string().url("Enter a valid URL.").optional().or(z.literal("")),
  budget_min_bdt: z.coerce.number().int().min(0),
  budget_max_bdt: z.coerce.number().int().min(0),
  bio: z.string().max(2000).optional(),
  logo_url: z.string().url("Enter a valid URL.").optional().or(z.literal("")),
});
type BrandFormValues = z.input<typeof brandSchema>;
type BrandFormOutput = z.output<typeof brandSchema>;

const CREATOR_STEPS: { title: string; fields: (keyof CreatorFormValues)[] }[] = [
  { title: "Identity & Primary Niche", fields: ["handle", "city", "niche"] },
  { title: "Platform & Reach", fields: ["platform", "followers_count", "rate_or_budget_bdt"] },
  { title: "Portfolio & Bio", fields: ["bio", "portfolio_url"] },
];

const BRAND_STEPS: { title: string; fields: (keyof BrandFormValues)[] }[] = [
  { title: "Brand Identity", fields: ["brand_name", "industry", "website_url"] },
  { title: "Budget Range", fields: ["budget_min_bdt", "budget_max_bdt"] },
  { title: "About Your Brand", fields: ["bio", "logo_url"] },
];

function CreatorWizard() {
  const router = useRouter();
  const [step, setStep] = React.useState(0);
  const {
    register,
    handleSubmit,
    trigger,
    formState: { errors, isSubmitting },
  } = useForm<CreatorFormValues, unknown, CreatorFormOutput>({
    resolver: zodResolver(creatorSchema),
    defaultValues: { handle: "", followers_count: 0, rate_or_budget_bdt: 0 },
  });

  async function goNext() {
    const valid = await trigger(CREATOR_STEPS[step].fields);
    if (valid) setStep((s) => Math.min(s + 1, CREATOR_STEPS.length - 1));
  }

  async function onSubmit(values: CreatorFormOutput) {
    const { error } = await api.PUT("/api/v1/profiles/me", {
      body: {
        handle: values.handle.startsWith("@") ? values.handle : `@${values.handle}`,
        city: values.city,
        niche: values.niche,
        platform: values.platform,
        followers_count: values.followers_count,
        rate_or_budget_bdt: values.rate_or_budget_bdt,
        bio: values.bio || undefined,
        portfolio_url: values.portfolio_url || undefined,
      },
    });
    if (error) {
      toast.error(apiErrorMessage(error, "Couldn't save your profile."));
      return;
    }
    toast.success("Profile complete — welcome to BrandKotha!");
    router.push("/creator/dashboard");
  }

  return (
    <OnboardingShell
      title="Creator Profile Onboarding"
      step={step}
      steps={CREATOR_STEPS}
      onBack={() => setStep((s) => Math.max(s - 1, 0))}
      onNext={step < CREATOR_STEPS.length - 1 ? goNext : undefined}
      onSubmit={step === CREATOR_STEPS.length - 1 ? handleSubmit(onSubmit) : undefined}
      isSubmitting={isSubmitting}
    >
      {step === 0 ? (
        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label htmlFor="handle">Unique Handle</Label>
            <Input id="handle" placeholder="@nadiaglows" {...register("handle")} />
            <FieldError message={errors.handle?.message} />
          </div>
          <div>
            <Label htmlFor="city">City</Label>
            <Select id="city" {...register("city")} defaultValue="">
              <option value="" disabled>
                Select city
              </option>
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </Select>
            <FieldError message={errors.city?.message} />
          </div>
          <div className="col-span-2">
            <Label htmlFor="niche">Primary Niche (50 pts in Match Score)</Label>
            <Select id="niche" {...register("niche")} defaultValue="">
              <option value="" disabled>
                Select niche
              </option>
              {NICHES.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </Select>
            <FieldError message={errors.niche?.message} />
          </div>
        </div>
      ) : null}

      {step === 1 ? (
        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label htmlFor="platform">Primary Platform (25 pts in Match Score)</Label>
            <Select id="platform" {...register("platform")} defaultValue="">
              <option value="" disabled>
                Select platform
              </option>
              {PLATFORMS.map((p) => (
                <option key={p} value={p}>
                  {p.charAt(0) + p.slice(1).toLowerCase()}
                </option>
              ))}
            </Select>
            <FieldError message={errors.platform?.message} />
          </div>
          <div>
            <Label htmlFor="followers_count">Follower Count</Label>
            <Input id="followers_count" type="number" {...register("followers_count")} />
            <FieldError message={errors.followers_count?.message} />
          </div>
          <div className="col-span-2">
            <Label htmlFor="rate_or_budget_bdt">Base Rate (৳)</Label>
            <Input id="rate_or_budget_bdt" type="number" {...register("rate_or_budget_bdt")} />
            <FieldError message={errors.rate_or_budget_bdt?.message} />
          </div>
        </div>
      ) : null}

      {step === 2 ? (
        <div className="space-y-4">
          <div>
            <Label htmlFor="bio">Short Bio</Label>
            <Textarea id="bio" placeholder="Tell brands what you create…" {...register("bio")} />
            <FieldError message={errors.bio?.message} />
          </div>
          <div>
            <Label htmlFor="portfolio_url">Portfolio URL (optional)</Label>
            <Input id="portfolio_url" placeholder="https://" {...register("portfolio_url")} />
            <FieldError message={errors.portfolio_url?.message} />
          </div>
        </div>
      ) : null}
    </OnboardingShell>
  );
}

function BrandWizard() {
  const router = useRouter();
  const [step, setStep] = React.useState(0);
  const {
    register,
    handleSubmit,
    trigger,
    formState: { errors, isSubmitting },
  } = useForm<BrandFormValues, unknown, BrandFormOutput>({
    resolver: zodResolver(brandSchema),
    defaultValues: { budget_min_bdt: 0, budget_max_bdt: 0 },
  });

  async function goNext() {
    const valid = await trigger(BRAND_STEPS[step].fields);
    if (valid) setStep((s) => Math.min(s + 1, BRAND_STEPS.length - 1));
  }

  async function onSubmit(values: BrandFormOutput) {
    const { error } = await api.PUT("/api/v1/profiles/me", {
      body: {
        brand_name: values.brand_name,
        industry: values.industry,
        website_url: values.website_url || undefined,
        budget_min_bdt: values.budget_min_bdt,
        budget_max_bdt: values.budget_max_bdt,
        bio: values.bio || undefined,
        logo_url: values.logo_url || undefined,
      },
    });
    if (error) {
      toast.error(apiErrorMessage(error, "Couldn't save your brand profile."));
      return;
    }
    toast.success("Brand profile complete — welcome to BrandKotha!");
    router.push("/brand/dashboard");
  }

  return (
    <OnboardingShell
      title="Brand Profile Onboarding"
      step={step}
      steps={BRAND_STEPS}
      onBack={() => setStep((s) => Math.max(s - 1, 0))}
      onNext={step < BRAND_STEPS.length - 1 ? goNext : undefined}
      onSubmit={step === BRAND_STEPS.length - 1 ? handleSubmit(onSubmit) : undefined}
      isSubmitting={isSubmitting}
    >
      {step === 0 ? (
        <div className="space-y-4">
          <div>
            <Label htmlFor="brand_name">Brand Name</Label>
            <Input id="brand_name" placeholder="e.g. Aarong Glow Botanicals" {...register("brand_name")} />
            <FieldError message={errors.brand_name?.message} />
          </div>
          <div>
            <Label htmlFor="industry">Industry</Label>
            <Select id="industry" {...register("industry")} defaultValue="">
              <option value="" disabled>
                Select industry
              </option>
              {NICHES.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </Select>
            <FieldError message={errors.industry?.message} />
          </div>
          <div>
            <Label htmlFor="website_url">Website (optional)</Label>
            <Input id="website_url" placeholder="https://" {...register("website_url")} />
            <FieldError message={errors.website_url?.message} />
          </div>
        </div>
      ) : null}

      {step === 1 ? (
        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label htmlFor="budget_min_bdt">Minimum Budget (৳)</Label>
            <Input id="budget_min_bdt" type="number" {...register("budget_min_bdt")} />
            <FieldError message={errors.budget_min_bdt?.message} />
          </div>
          <div>
            <Label htmlFor="budget_max_bdt">Maximum Budget (৳)</Label>
            <Input id="budget_max_bdt" type="number" {...register("budget_max_bdt")} />
            <FieldError message={errors.budget_max_bdt?.message} />
          </div>
        </div>
      ) : null}

      {step === 2 ? (
        <div className="space-y-4">
          <div>
            <Label htmlFor="bio">About Your Brand</Label>
            <Textarea id="bio" placeholder="What does your brand do?" {...register("bio")} />
            <FieldError message={errors.bio?.message} />
          </div>
          <div>
            <Label htmlFor="logo_url">Logo URL (optional)</Label>
            <Input id="logo_url" placeholder="https://" {...register("logo_url")} />
            <FieldError message={errors.logo_url?.message} />
          </div>
        </div>
      ) : null}
    </OnboardingShell>
  );
}

function OnboardingShell({
  title,
  step,
  steps,
  onBack,
  onNext,
  onSubmit,
  isSubmitting,
  children,
}: {
  title: string;
  step: number;
  steps: { title: string }[];
  onBack: () => void;
  onNext?: () => void;
  onSubmit?: () => void;
  isSubmitting: boolean;
  children: React.ReactNode;
}) {
  const percent = Math.round(((step + 1) / steps.length) * 100);

  return (
    <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-surface-card p-8 shadow-sm">
      <div className="mb-4 flex items-center justify-between text-xs font-semibold text-slate-500">
        <span>
          {title} &middot; Step {step + 1} of {steps.length}
        </span>
        <span className="text-emerald-700">{percent}% Complete</span>
      </div>
      <div className="mb-6 h-1.5 w-full rounded-full bg-slate-200">
        <div
          className="h-1.5 rounded-full bg-emerald-600 transition-all"
          style={{ width: `${percent}%` }}
        />
      </div>

      <h1 className="mb-6 font-display text-xl font-extrabold text-ink-900">
        {steps[step].title}
      </h1>

      {children}

      <div className="mt-8 flex items-center justify-between">
        <Button type="button" variant="outline" onClick={onBack} disabled={step === 0}>
          ← Back
        </Button>
        {onNext ? (
          <Button type="button" variant="secondary" onClick={onNext}>
            Next Step →
          </Button>
        ) : (
          <Button type="button" variant="secondary" onClick={onSubmit} disabled={isSubmitting}>
            {isSubmitting ? "Saving…" : "Finish Setup"}
          </Button>
        )}
      </div>
    </div>
  );
}

export default function OnboardingPage() {
  const role = useAuthStore((s) => s.user?.role);
  const isHydrating = useAuthStore((s) => s.isHydrating);

  if (isHydrating) return null;
  if (role === "BRAND") return <BrandWizard />;
  return <CreatorWizard />;
}
