"use client";

import Link from "next/link";
import { Star } from "lucide-react";

import { formatBdt } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";
import { useCampaigns } from "@/hooks/use-campaigns";
import { useProfile } from "@/hooks/use-profile";
import { useIncomingBrandPitches } from "@/hooks/use-pitches";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MatchScoreBadge } from "@/components/ui/badge";
import { QueryState } from "@/components/ui/query-state";

export default function BrandDashboardPage() {
  const user = useAuthStore((s) => s.user);
  const { data: profile } = useProfile();
  const { data: campaigns } = useCampaigns({ page_size: 50 });
  const {
    data: pendingPitches,
    isLoading,
    isError,
    error,
    refetch,
  } = useIncomingBrandPitches({ status: "PENDING" });
  const { data: acceptedPitches } = useIncomingBrandPitches({ status: "ACCEPTED" });

  const brandProfile = profile && "brand_name" in profile ? profile : null;
  const activeCampaigns = campaigns?.items.filter((c) => c.status === "OPEN").length ?? 0;
  const featuredCampaigns =
    campaigns?.items.filter((c) => c.featured_until && new Date(c.featured_until) > new Date())
      .length ?? 0;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-ink-900">Brand Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">
            {brandProfile?.brand_name ?? user?.email}
          </p>
        </div>
        <Link href="/brand/campaigns/new">
          <Button>+ Post New Campaign Brief</Button>
        </Link>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Active Campaigns
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">{activeCampaigns}</p>
          <p className="mt-1 text-xs text-slate-400">{featuredCampaigns} Featured Boost</p>
        </Card>
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Pending Pitches
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-amber-600">
            {pendingPitches?.total ?? 0}
          </p>
          <Link href="/brand/pitches" className="mt-1 block text-xs text-emerald-700 hover:underline">
            Ready for review →
          </Link>
        </Card>
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Active Collaborations
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">
            {acceptedPitches?.total ?? 0}
          </p>
          <Link
            href="/brand/collaborations"
            className="mt-1 block text-xs text-emerald-700 hover:underline"
          >
            Manage deliverables →
          </Link>
        </Card>
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Avg Brand Rating
          </p>
          <p className="mt-1 flex items-center gap-1 font-display text-2xl font-extrabold text-ink-900">
            <Star className="h-5 w-5 fill-amber-500 text-amber-500" />
            {brandProfile?.avg_rating ?? "0.00"}
          </p>
          <p className="mt-1 text-xs text-slate-400">{brandProfile?.review_count ?? 0} verified reviews</p>
        </Card>
      </div>

      <div className="mt-8 flex items-center justify-between">
        <h2 className="font-display text-lg font-bold text-ink-900">Pitches Needing Review</h2>
        <Link href="/brand/pitches" className="text-sm font-semibold text-emerald-700 hover:underline">
          View all →
        </Link>
      </div>

      <div className="mt-4 space-y-3">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!pendingPitches?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No pitches waiting on you"
        >
          {pendingPitches?.items.slice(0, 5).map((pitch) => (
            <Link
              key={pitch.id}
              href={`/brand/pitches?campaign_id=${pitch.campaign_id}`}
              className="flex items-center justify-between rounded-2xl border border-slate-200 bg-surface-card p-4 shadow-sm hover:shadow-md"
            >
              <div className="flex items-center gap-3">
                <Avatar name={pitch.creator?.display_name ?? "Creator"} src={pitch.creator?.avatar_url} size="sm" />
                <div>
                  <p className="font-semibold text-ink-900">
                    {pitch.creator?.display_name}{" "}
                    <span className="font-normal text-slate-400">
                      @{pitch.creator?.handle.replace(/^@/, "")}
                    </span>
                  </p>
                  <p className="text-sm text-slate-500">{pitch.campaign_title}</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                {pitch.match_score !== null && pitch.match_score !== undefined ? (
                  <MatchScoreBadge score={pitch.match_score} />
                ) : null}
                <span className="font-semibold text-ink-900">{formatBdt(pitch.proposed_rate_bdt)}</span>
              </div>
            </Link>
          ))}
        </QueryState>
      </div>
    </div>
  );
}
