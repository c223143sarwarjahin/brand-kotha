"use client";

import * as React from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { apiErrorMessage } from "@/lib/api-error";
import { useAdminSettings, useUpdateAdminSettings } from "@/hooks/use-admin";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { QueryState } from "@/components/ui/query-state";

const schema = z.object({
  commission_pct: z.coerce.number().min(0).max(100),
  lead_fee_bdt: z.coerce.number().int().min(0),
  creator_membership_bdt: z.coerce.number().int().min(0),
  brand_membership_bdt: z.coerce.number().int().min(0),
  brand_premium_bdt: z.coerce.number().int().min(0),
  profile_boost_bdt: z.coerce.number().int().min(0),
  campaign_boost_bdt: z.coerce.number().int().min(0),
  sponsored_banner_bdt: z.coerce.number().int().min(0),
  verified_badge_bdt: z.coerce.number().int().min(0),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

const PRICING_FIELDS: Array<{ name: keyof FormOutput; label: string }> = [
  { name: "creator_membership_bdt", label: "Creator Membership (৳)" },
  { name: "brand_membership_bdt", label: "Brand Standard (৳)" },
  { name: "brand_premium_bdt", label: "Brand Premium (৳)" },
  { name: "commission_pct", label: "Deal Commission (%)" },
  { name: "lead_fee_bdt", label: "Pay-Per-Lead Fee (৳)" },
  { name: "campaign_boost_bdt", label: "Campaign Boost 7d (৳)" },
  { name: "profile_boost_bdt", label: "Profile Boost 7d (৳)" },
  { name: "sponsored_banner_bdt", label: "Sponsored Banner 7d (৳)" },
  { name: "verified_badge_bdt", label: "Verified Badge (৳)" },
];

export default function AdminSettingsPage() {
  const { data: settings, isLoading, isError, error, refetch } = useAdminSettings();
  const updateSettings = useUpdateAdminSettings();

  const {
    register,
    handleSubmit,
    reset,
    formState: { isSubmitting },
  } = useForm<FormInput, unknown, FormOutput>({ resolver: zodResolver(schema) });

  React.useEffect(() => {
    if (settings) {
      reset({
        commission_pct: Number(settings.commission_pct),
        lead_fee_bdt: settings.lead_fee_bdt,
        creator_membership_bdt: settings.creator_membership_bdt,
        brand_membership_bdt: settings.brand_membership_bdt,
        brand_premium_bdt: settings.brand_premium_bdt,
        profile_boost_bdt: settings.profile_boost_bdt,
        campaign_boost_bdt: settings.campaign_boost_bdt,
        sponsored_banner_bdt: settings.sponsored_banner_bdt,
        verified_badge_bdt: settings.verified_badge_bdt,
      });
    }
  }, [settings, reset]);

  async function onSubmit(values: FormOutput) {
    try {
      await updateSettings.mutateAsync(values);
      toast.success("Platform settings saved — logged to the audit trail.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't save platform settings."));
    }
  }

  async function toggleCharge() {
    if (!settings) return;
    try {
      await updateSettings.mutateAsync({ charge_enabled: !settings.charge_enabled });
      toast.success(settings.charge_enabled ? "Monetization switched off." : "Monetization switched on.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't toggle monetization."));
    }
  }

  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">
        Monetization Master Switch &amp; Settings
      </h1>
      <p className="mt-1 text-sm text-slate-500">
        Singleton <code>platform_settings</code> row. Toggling <code>charge_enabled</code> takes effect
        immediately, with zero downtime or migrations.
      </p>

      <div className="mt-6">
        <QueryState isLoading={isLoading} isError={isError} error={error} onRetry={() => refetch()}>
          {settings ? (
            <div className="space-y-6">
              <div
                className={`flex items-center justify-between rounded-2xl border p-5 ${
                  settings.charge_enabled
                    ? "border-amber-200 bg-amber-50"
                    : "border-emerald-200 bg-emerald-50"
                }`}
              >
                <div>
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Server-Side Flag: CHARGE_ENABLED
                  </p>
                  <p className="mt-1 font-display text-lg font-extrabold text-ink-900">
                    {settings.charge_enabled
                      ? "Monetization Live"
                      : "Free Launch Trial Mode (charge_enabled = false)"}
                  </p>
                  <p className="mt-1 text-sm text-slate-600">
                    {settings.charge_enabled
                      ? "Brands and creators are billed per the pricing below."
                      : "All brands and creators use BrandKotha 100% free to build marketplace liquidity."}
                  </p>
                </div>
                <Button onClick={toggleCharge} disabled={updateSettings.isPending}>
                  {settings.charge_enabled ? "Switch OFF Monetization" : "Switch ON Monetization →"}
                </Button>
              </div>

              <Card>
                <CardTitle>Server-Calculated BDT Pricing &amp; Commission Rules</CardTitle>
                <form className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3" onSubmit={handleSubmit(onSubmit)}>
                  {PRICING_FIELDS.map((field) => (
                    <div key={field.name}>
                      <Label htmlFor={field.name}>{field.label}</Label>
                      <Input id={field.name} type="number" step="any" {...register(field.name)} />
                    </div>
                  ))}
                  <div className="sm:col-span-3">
                    <Button type="submit" variant="secondary" disabled={isSubmitting || updateSettings.isPending}>
                      {isSubmitting ? "Saving…" : "Save Platform Settings (Logs to Audit)"}
                    </Button>
                  </div>
                </form>
              </Card>
            </div>
          ) : null}
        </QueryState>
      </div>
    </div>
  );
}
