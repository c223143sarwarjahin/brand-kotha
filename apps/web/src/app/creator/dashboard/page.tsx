"use client";

import Link from "next/link";
import { Star } from "lucide-react";

import { formatBdt } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";
import { useCampaigns } from "@/hooks/use-campaigns";
import { useProfile } from "@/hooks/use-profile";
import { useMyPitches } from "@/hooks/use-pitches";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MatchScoreBadge } from "@/components/ui/badge";
import { QueryState } from "@/components/ui/query-state";

function profileStrength(profile: { bio?: string | null; portfolio_url?: string | null; avatar_url?: string | null; followers_count: number }): number {
  const checks = [
    !!profile.bio,
    !!profile.portfolio_url,
    !!profile.avatar_url,
    profile.followers_count > 0,
  ];
  const base = 60; // the required onboarding fields already cover most of the score
  const bonus = (checks.filter(Boolean).length / checks.length) * 40;
  return Math.round(base + bonus);
}

export default function CreatorDashboardPage() {
  const user = useAuthStore((s) => s.user);
  const { data: profile } = useProfile();
  const { data: pitches } = useMyPitches();
  const { data: topMatches, isLoading, isError, error, refetch } = useCampaigns({
    page_size: 2,
    sort: "match_score",
  });

  const activePitches = pitches?.items.filter((p) => p.status === "PENDING" || p.status === "ACCEPTED").length ?? 0;
  const todaySubmitted =
    pitches?.items.filter((p) => new Date(p.created_at).toDateString() === new Date().toDateString())
      .length ?? 0;
  const agreedDealValue =
    pitches?.items
      .filter((p) => p.status === "ACCEPTED")
      .reduce((sum, p) => sum + p.proposed_rate_bdt, 0) ?? 0;

  const creatorProfile = profile && "handle" in profile ? profile : null;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-ink-900">Creator Workspace</h1>
          <p className="mt-1 text-sm text-slate-500">
            Welcome back, {user?.email}
            {creatorProfile ? ` (@${creatorProfile.handle.replace(/^@/, "")})` : ""} · Base
            Rate: {creatorProfile ? formatBdt(creatorProfile.rate_or_budget_bdt) : "—"}
          </p>
        </div>
        <Link href="/creator/campaigns">
          <Button>Browse Open Briefs</Button>
        </Link>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Profile Strength
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-emerald-700">
            {creatorProfile ? profileStrength(creatorProfile) : 0}%
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {creatorProfile?.is_verified ? "Verified Badge Active ✓" : "Not yet verified"}
          </p>
        </Card>
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Active Pitches
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">{activePitches}</p>
          <p className="mt-1 text-xs text-slate-400">{todaySubmitted}/30 daily quota</p>
        </Card>
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Agreed Deal Value
          </p>
          <p className="mt-1 font-display text-2xl font-extrabold text-ink-900">
            {formatBdt(agreedDealValue)}
          </p>
          <p className="mt-1 text-xs text-slate-400">This month</p>
        </Card>
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Creator Rating
          </p>
          <p className="mt-1 flex items-center gap-1 font-display text-2xl font-extrabold text-ink-900">
            <Star className="h-5 w-5 fill-amber-500 text-amber-500" />
            {creatorProfile?.avg_rating ?? "0.00"}
          </p>
          <p className="mt-1 text-xs text-slate-400">{creatorProfile?.review_count ?? 0} verified reviews</p>
        </Card>
      </div>

      <div className="mt-8 flex items-center justify-between">
        <h2 className="font-display text-lg font-bold text-ink-900">Top Matched Briefs For Your Profile</h2>
        <Link href="/creator/campaigns" className="text-sm font-semibold text-emerald-700 hover:underline">
          View Full Feed →
        </Link>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!topMatches?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No open briefs match yet"
        >
          {topMatches?.items.map((campaign) => (
            <Link
              key={campaign.id}
              href={`/creator/campaigns/${campaign.id}`}
              className="block rounded-2xl border border-slate-200 bg-surface-card p-4 shadow-sm transition-shadow hover:shadow-md"
            >
              <div className="flex items-center justify-between">
                <span className="rounded bg-slate-900 px-2 py-0.5 text-[10px] font-bold text-white">
                  {campaign.platform}
                </span>
                {campaign.match_score !== null && campaign.match_score !== undefined ? (
                  <MatchScoreBadge score={campaign.match_score} />
                ) : null}
              </div>
              <p className="mt-2 font-display font-bold text-ink-900">{campaign.title}</p>
              <p className="mt-1 font-display text-lg font-extrabold text-ink-900">
                {formatBdt(campaign.budget_bdt)}
              </p>
            </Link>
          ))}
        </QueryState>
      </div>
    </div>
  );
}
