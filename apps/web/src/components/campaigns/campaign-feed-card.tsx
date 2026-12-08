import Link from "next/link";

import type { components } from "@brandkotha/api-client";

import { formatBdt, formatDate } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MatchRing } from "@/components/ui/match-ring";
import { ApplicationStatusBadge } from "@/components/shared/status-badge";

type CampaignRead = components["schemas"]["CampaignRead"];

export function CampaignFeedCard({ campaign }: { campaign: CampaignRead }) {
  const breakdown = campaign.match_breakdown;

  return (
    <div className="flex items-center justify-between gap-6 rounded-2xl border border-slate-200 bg-surface-card p-5 shadow-sm">
      <div className="min-w-0 flex-1">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <Badge>{campaign.platform}</Badge>
          <Badge>{campaign.category}</Badge>
          <Badge variant="success">{campaign.campaign_type.replace("_", " ")}</Badge>
        </div>
        <Link
          href={`/creator/campaigns/${campaign.id}`}
          className="font-display text-lg font-bold text-ink-900 hover:text-emerald-700"
        >
          {campaign.title}
        </Link>
        <p className="mt-1 text-sm text-slate-500">
          {campaign.brand_name ?? "Brand"}
          {campaign.deadline ? ` · Deadline ${formatDate(campaign.deadline)}` : null}
        </p>

        <div className="mt-3 flex items-center gap-4 text-xs text-slate-400">
          <span className="font-display text-base font-extrabold text-ink-900">
            {formatBdt(campaign.budget_bdt)}
          </span>
        </div>
      </div>

      <div className="flex shrink-0 flex-col items-center gap-3">
        {campaign.match_score !== null && campaign.match_score !== undefined ? (
          <div className="flex flex-col items-center gap-2">
            <MatchRing score={campaign.match_score} size={56} />
            {breakdown ? (
              <div className="flex gap-1 text-[10px]">
                <span
                  className={`rounded px-1 py-0.5 ${breakdown.breakdown.niche_pts ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-400"}`}
                >
                  Niche +{breakdown.breakdown.niche_pts}
                </span>
                <span
                  className={`rounded px-1 py-0.5 ${breakdown.breakdown.platform_pts ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-400"}`}
                >
                  Plat +{breakdown.breakdown.platform_pts}
                </span>
                <span
                  className={`rounded px-1 py-0.5 ${breakdown.breakdown.budget_pts ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-400"}`}
                >
                  Budget +{breakdown.breakdown.budget_pts}
                </span>
              </div>
            ) : null}
          </div>
        ) : null}

        {campaign.my_application_status ? (
          <ApplicationStatusBadge status={campaign.my_application_status} />
        ) : (
          <Link href={`/creator/campaigns/${campaign.id}`}>
            <Button size="sm" variant="secondary">
              View Brief &amp; Submit Pitch →
            </Button>
          </Link>
        )}
      </div>
    </div>
  );
}
