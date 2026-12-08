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

const schema = z.object({
  brand_name: z.string().min(1, "Required."),
  industry: z.string().min(1, "Required."),
  website_url: z.string().url("Enter a valid URL.").optional().or(z.literal("")),
  budget_min_bdt: z.coerce.number().int().min(0),
  budget_max_bdt: z.coerce.number().int().min(0),
  bio: z.string().max(2000).optional().or(z.literal("")),
  logo_url: z.string().url("Enter a valid URL.").optional().or(z.literal("")),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

export default function BrandSettingsPage() {
  const { data: profile, isLoading, isError, error, refetch } = useProfile();
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormInput, unknown, FormOutput>({ resolver: zodResolver(schema) });

  React.useEffect(() => {
    if (profile && "brand_name" in profile) {
      reset({
        brand_name: profile.brand_name,
        industry: profile.industry,
        website_url: profile.website_url ?? "",
        budget_min_bdt: profile.budget_min_bdt,
        budget_max_bdt: profile.budget_max_bdt,
        bio: profile.bio ?? "",
        logo_url: profile.logo_url ?? "",
      });
    }
  }, [profile, reset]);

  async function onSubmit(values: FormOutput) {
    const { error: apiError } = await api.PUT("/api/v1/profiles/me", {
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
    if (apiError) {
      toast.error(apiErrorMessage(apiError, "Couldn't save your brand profile."));
      return;
    }
    toast.success("Brand profile saved.");
    queryClient.invalidateQueries({ queryKey: ["profile"] });
  }

  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">Brand Profile &amp; Settings</h1>
      <p className="mt-1 text-sm text-slate-500">Manage your public brand profile.</p>

      <div className="mt-6">
        <QueryState isLoading={isLoading} isError={isError} error={error} onRetry={() => refetch()}>
          <Card>
            <form className="space-y-4" onSubmit={handleSubmit(onSubmit)}>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="brand_name">Brand Name</Label>
                  <Input id="brand_name" {...register("brand_name")} />
                  <FieldError message={errors.brand_name?.message} />
                </div>
                <div>
                  <Label htmlFor="industry">Industry Category</Label>
                  <Select id="industry" {...register("industry")}>
                    {NICHES.map((n) => (
                      <option key={n} value={n}>
                        {n}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <div>
                <Label htmlFor="website_url">Website / Social URL</Label>
                <Input id="website_url" placeholder="https://" {...register("website_url")} />
                <FieldError message={errors.website_url?.message} />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="budget_min_bdt">Minimum Budget (৳)</Label>
                  <Input id="budget_min_bdt" type="number" {...register("budget_min_bdt")} />
                </div>
                <div>
                  <Label htmlFor="budget_max_bdt">Maximum Budget (৳)</Label>
                  <Input id="budget_max_bdt" type="number" {...register("budget_max_bdt")} />
                </div>
              </div>

              <div>
                <Label htmlFor="logo_url">Logo URL</Label>
                <Input id="logo_url" placeholder="https://" {...register("logo_url")} />
                <FieldError message={errors.logo_url?.message} />
              </div>

              <div>
                <Label htmlFor="bio">Brand Bio</Label>
                <Textarea id="bio" {...register("bio")} />
              </div>

              <Button type="submit" variant="secondary" disabled={isSubmitting}>
                {isSubmitting ? "Saving…" : "Save Changes"}
              </Button>
            </form>
          </Card>
        </QueryState>
      </div>
    </div>
  );
}
