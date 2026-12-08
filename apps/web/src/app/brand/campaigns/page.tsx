"use client";

import * as React from "react";
import Link from "next/link";
import { toast } from "sonner";

import type { components } from "@brandkotha/api-client";

import { apiErrorMessage } from "@/lib/api-error";
import { formatBdt, formatDate } from "@/lib/format";
import { useCampaigns, useUpdateCampaign } from "@/hooks/use-campaigns";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { QueryState } from "@/components/ui/query-state";
import { CampaignStatusBadge } from "@/components/shared/status-badge";

const TABS = ["OPEN", "PAUSED", "ALL"] as const;

type CampaignRead = components["schemas"]["CampaignRead"];

function CampaignRow({ campaign }: { campaign: CampaignRead }) {
  const updateCampaign = useUpdateCampaign(campaign.id);

  async function toggleStatus() {
    const next = campaign.status === "OPEN" ? "PAUSED" : "OPEN";
    try {
      await updateCampaign.mutateAsync({ status: next });
      toast.success(next === "PAUSED" ? "Campaign paused." : "Campaign resumed.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't update this campaign."));
    }
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-surface-card p-5 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <CampaignStatusBadge status={campaign.status} />
        <Badge>{campaign.platform}</Badge>
        <span className="text-xs text-slate-400">{campaign.category}</span>
      </div>
      <h3 className="mt-2 font-display text-lg font-bold text-ink-900">{campaign.title}</h3>
      <p className="mt-1 text-sm text-slate-500">
        Budget: {formatBdt(campaign.budget_bdt)}
        {campaign.deadline ? ` · Deadline: ${formatDate(campaign.deadline)}` : null}
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        <Link href={`/brand/pitches?campaign_id=${campaign.id}`}>
          <Button size="sm" variant="secondary">
            Review Pitches
          </Button>
        </Link>
        {campaign.status !== "CLOSED" && campaign.status !== "COMPLETED" ? (
          <Button size="sm" variant="outline" onClick={toggleStatus} disabled={updateCampaign.isPending}>
            {campaign.status === "OPEN" ? "Pause" : "Resume"}
          </Button>
        ) : null}
        <Link href="/brand/billing">
          <Button size="sm" variant="outline">
            Boost Campaign
          </Button>
        </Link>
      </div>
    </div>
  );
}

export default function BrandCampaignsPage() {
  const [tab, setTab] = React.useState<(typeof TABS)[number]>("OPEN");
  const { data, isLoading, isError, error, refetch } = useCampaigns({ page_size: 50 });

  const filtered =
    tab === "ALL" ? data?.items : data?.items.filter((c) => c.status === tab);

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-ink-900">My Campaigns</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage open briefs, boost visibility, and review incoming creator pitches.
          </p>
        </div>
        <Link href="/brand/campaigns/new">
          <Button>+ New Brief</Button>
        </Link>
      </div>

      <div className="mt-6 flex gap-1 border-b border-slate-200">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-bold ${
              tab === t
                ? "border-b-2 border-ink-900 text-ink-900"
                : "text-slate-400 hover:text-slate-600"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <div className="mt-6 space-y-4">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!filtered?.length}
          onRetry={() => refetch()}
          emptyTitle="No campaigns here"
          emptyDescription="Post your first brief to start receiving pitches."
        >
          {filtered?.map((campaign) => <CampaignRow key={campaign.id} campaign={campaign} />)}
        </QueryState>
      </div>
    </div>
  );
}
