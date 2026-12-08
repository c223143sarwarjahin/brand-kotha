"use client";

import { useAdminOverview } from "@/hooks/use-admin";
import { formatBdt } from "@/lib/format";
import { Card } from "@/components/ui/card";
import { QueryState } from "@/components/ui/query-state";

export default function AdminOverviewPage() {
  const { data, isLoading, isError, error, refetch } = useAdminOverview();

  const acceptRate =
    data && data.total_pitches > 0
      ? ((data.accepted_pitches / data.total_pitches) * 100).toFixed(1)
      : "0.0";

  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">Owner Executive Overview</h1>
      <p className="mt-1 text-sm text-slate-500">
        Live marketplace liquidity, straight from the primary tables.
      </p>

      <div className="mt-6">
        <QueryState isLoading={isLoading} isError={isError} error={error} onRetry={() => refetch()}>
          {data ? (
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Card>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Accepted Deals
                </p>
                <p className="mt-1 font-display text-2xl font-extrabold text-emerald-700">
                  {data.accepted_pitches}
                </p>
                <p className="mt-1 text-xs text-slate-400">of {data.total_pitches} total pitches</p>
              </Card>
              <Card>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Confirmed Revenue (BDT)
                </p>
                <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">
                  {formatBdt(data.confirmed_payments_bdt)}
                </p>
                <p className="mt-1 text-xs text-slate-400">Boosts &amp; memberships</p>
              </Card>
              <Card>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Pitch → Accept Rate
                </p>
                <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">{acceptRate}%</p>
                <p className="mt-1 text-xs text-slate-400">{data.open_campaigns} open campaigns</p>
              </Card>
              <Card>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Total Users
                </p>
                <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">
                  {data.total_users}
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  {data.total_creators} creators · {data.total_brands} brands
                </p>
              </Card>
              <Card>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Total Campaigns
                </p>
                <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">
                  {data.total_campaigns}
                </p>
              </Card>
              <Card>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Total Reviews
                </p>
                <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">
                  {data.total_reviews}
                </p>
              </Card>
            </div>
          ) : null}
        </QueryState>
      </div>
    </div>
  );
}
