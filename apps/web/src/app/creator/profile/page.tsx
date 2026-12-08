"use client";

import * as React from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { api } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/api-error";
import { useProfile } from "@/hooks/use-profile";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { FieldError, Input, Label, Select, Textarea } from "@/components/ui/input";
import { QueryState } from "@/components/ui/query-state";

const NICHES = ["Beauty", "Skincare", "Fashion", "Food", "Tech", "Lifestyle", "Fitness", "Travel"];
const PLATFORMS = ["INSTAGRAM", "FACEBOOK", "YOUTUBE", "TIKTOK"] as const;

const schema = z.object({
  display_name: z.string().min(1, "Required."),
  handle: z.string().min(2, "Required."),
  niche: z.string().min(1, "Required."),
  platform: z.enum(PLATFORMS),
  rate_or_budget_bdt: z.coerce.number().int().min(0),
  followers_count: z.coerce.number().int().min(0),
  portfolio_url: z.string().url("Enter a valid URL.").optional().or(z.literal("")),
  bio: z.string().max(2000).optional().or(z.literal("")),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

export default function CreatorProfilePage() {
  const { data: profile, isLoading, isError, error, refetch } = useProfile();
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormInput, unknown, FormOutput>({ resolver: zodResolver(schema) });

  React.useEffect(() => {
    if (profile && "handle" in profile) {
      reset({
        display_name: profile.display_name,
        handle: profile.handle,
        niche: profile.niche,
        platform: profile.platform,
        rate_or_budget_bdt: profile.rate_or_budget_bdt,
        followers_count: profile.followers_count,
        portfolio_url: profile.portfolio_url ?? "",
        bio: profile.bio ?? "",
      });
    }
  }, [profile, reset]);

  async function onSubmit(values: FormOutput) {
    const { error: apiError } = await api.PUT("/api/v1/profiles/me", {
      body: {
        display_name: values.display_name,
        handle: values.handle,
        niche: values.niche,
        platform: values.platform,
        rate_or_budget_bdt: values.rate_or_budget_bdt,
        followers_count: values.followers_count,
        portfolio_url: values.portfolio_url || undefined,
        bio: values.bio || undefined,
      },
    });
    if (apiError) {
      toast.error(apiErrorMessage(apiError, "Couldn't save your profile."));
      return;
    }
    toast.success("Profile saved — match scores recalculated across the feed.");
    queryClient.invalidateQueries({ queryKey: ["profile"] });
    queryClient.invalidateQueries({ queryKey: ["campaigns"] });
  }

  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">
        Creator Portfolio &amp; Rate Builder
      </h1>
      <p className="mt-1 text-sm text-emerald-700">
        Updating your Niche, Platform, or Base Rate (৳) immediately recalculates your 50/25/25
        Match Scores across the feed.
      </p>

      <div className="mt-6">
        <QueryState isLoading={isLoading} isError={isError} error={error} onRetry={() => refetch()}>
          <Card>
            <form className="space-y-4" onSubmit={handleSubmit(onSubmit)}>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="display_name">Display Name</Label>
                  <Input id="display_name" {...register("display_name")} />
                  <FieldError message={errors.display_name?.message} />
                </div>
                <div>
                  <Label htmlFor="handle">Unique Handle</Label>
                  <Input id="handle" {...register("handle")} />
                  <FieldError message={errors.handle?.message} />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-4">
                <div>
                  <Label htmlFor="niche">Niche (50 pts)</Label>
                  <Select id="niche" {...register("niche")}>
                    {NICHES.map((n) => (
                      <option key={n} value={n}>
                        {n}
                      </option>
                    ))}
                  </Select>
                </div>
                <div>
                  <Label htmlFor="platform">Primary Platform (25 pts)</Label>
                  <Select id="platform" {...register("platform")}>
                    {PLATFORMS.map((p) => (
                      <option key={p} value={p}>
                        {p.charAt(0) + p.slice(1).toLowerCase()}
                      </option>
                    ))}
                  </Select>
                </div>
                <div>
                  <Label htmlFor="rate_or_budget_bdt">Base Rate ৳ (25 pts)</Label>
                  <Input id="rate_or_budget_bdt" type="number" {...register("rate_or_budget_bdt")} />
                  <FieldError message={errors.rate_or_budget_bdt?.message} />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="followers_count">Followers Count</Label>
                  <Input id="followers_count" type="number" {...register("followers_count")} />
                  <FieldError message={errors.followers_count?.message} />
                </div>
                <div>
                  <Label htmlFor="portfolio_url">Portfolio URL</Label>
                  <Input id="portfolio_url" {...register("portfolio_url")} />
                  <FieldError message={errors.portfolio_url?.message} />
                </div>
              </div>

              <div>
                <Label htmlFor="bio">Bio</Label>
                <Textarea id="bio" {...register("bio")} />
              </div>

              <Button type="submit" variant="primary" disabled={isSubmitting}>
                {isSubmitting ? "Saving…" : "Save & Recalculate Match Scores"}
              </Button>
            </form>
          </Card>
        </QueryState>
      </div>
    </div>
  );
}
