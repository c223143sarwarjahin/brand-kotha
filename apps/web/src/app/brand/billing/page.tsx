"use client";

import * as React from "react";
import { toast } from "sonner";

import { apiErrorMessage } from "@/lib/api-error";
import { formatBdt, formatDate } from "@/lib/format";
import { useCampaigns } from "@/hooks/use-campaigns";
import { useBillingHistory, useCheckout } from "@/hooks/use-billing";
import { useBillingPlans } from "@/hooks/use-profile";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { QueryState } from "@/components/ui/query-state";
import { PaymentStatusBadge } from "@/components/shared/status-badge";

const CAMPAIGN_TARGETED_PLANS = new Set(["campaign_boost", "sponsored_banner"]);

export default function BrandBillingPage() {
  const { data: plans, isLoading, isError, error, refetch } = useBillingPlans();
  const { data: campaigns } = useCampaigns({ page_size: 50 });
  const { data: history } = useBillingHistory();
  const checkout = useCheckout();

  const [targetCampaignId, setTargetCampaignId] = React.useState<Record<string, string>>({});

  async function handleCheckout(planCode: string) {
    const requiresCampaign = CAMPAIGN_TARGETED_PLANS.has(planCode);
    const campaignId = targetCampaignId[planCode];
    if (requiresCampaign && !campaignId) {
      toast.error("Select which campaign to boost first.");
      return;
    }
    try {
      await checkout.mutateAsync({
        plan_code: planCode,
        target_campaign_id: requiresCampaign ? campaignId : undefined,
      });
      toast.success("Checkout started — your payment is pending gateway confirmation.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't start checkout."));
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-ink-900">
            Billing, Membership &amp; Boosts
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            All prices are calculated server-side in ৳ BDT. Powered by bKash Tokenized
            Checkout, SSLCommerz &amp; aamarPay.
          </p>
        </div>
        {plans && !plans.charge_enabled ? (
          <Badge variant="success">Free Launch Trial Active</Badge>
        ) : null}
      </div>

      <div className="mt-6">
        <QueryState isLoading={isLoading} isError={isError} error={error} onRetry={() => refetch()}>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {plans?.items.map((plan) => (
              <Card key={plan.plan_code}>
                <CardTitle>{plan.label}</CardTitle>
                <p className="mt-1">
                  <span className="font-display text-2xl font-extrabold text-emerald-700">
                    {formatBdt(plan.amount_bdt)}
                  </span>
                  <span className="ml-1 text-xs text-slate-500">
                    {plan.duration_days ? `/ ${plan.duration_days} days` : "one-time"}
                  </span>
                </p>

                {CAMPAIGN_TARGETED_PLANS.has(plan.plan_code) ? (
                  <Select
                    className="mt-3"
                    value={targetCampaignId[plan.plan_code] ?? ""}
                    onChange={(e) =>
                      setTargetCampaignId((prev) => ({ ...prev, [plan.plan_code]: e.target.value }))
                    }
                  >
                    <option value="">Select campaign to boost…</option>
                    {campaigns?.items.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.title}
                      </option>
                    ))}
                  </Select>
                ) : null}

                <Button
                  variant="secondary"
                  className="mt-4 w-full"
                  onClick={() => handleCheckout(plan.plan_code)}
                  disabled={checkout.isPending}
                >
                  Checkout via bKash / SSLCommerz
                </Button>
              </Card>
            ))}
          </div>
        </QueryState>
      </div>

      {history?.items.length ? (
        <div className="mt-8">
          <h2 className="mb-3 font-display text-base font-bold text-ink-900">Billing History</h2>
          <div className="space-y-2">
            {history.items.map((payment) => (
              <div
                key={payment.id}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-surface-card p-3 text-sm"
              >
                <div>
                  <p className="font-semibold text-ink-900">{payment.plan_code ?? payment.kind}</p>
                  <p className="text-xs text-slate-400">{formatDate(payment.created_at)}</p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-semibold text-ink-900">{formatBdt(payment.amount_bdt)}</span>
                  <PaymentStatusBadge status={payment.status} />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
