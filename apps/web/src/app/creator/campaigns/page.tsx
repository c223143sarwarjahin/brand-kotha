"use client";

import * as React from "react";
import { Search } from "lucide-react";

import { useCampaigns } from "@/hooks/use-campaigns";
import { useProfile } from "@/hooks/use-profile";
import { CampaignFeedCard } from "@/components/campaigns/campaign-feed-card";
import { QueryState } from "@/components/ui/query-state";
import { Select } from "@/components/ui/input";

const NICHES = ["Beauty", "Skincare", "Fashion", "Food", "Tech", "Lifestyle", "Fitness", "Travel"];
const PLATFORMS = ["INSTAGRAM", "FACEBOOK", "YOUTUBE", "TIKTOK"];

export default function CreatorCampaignFeedPage() {
  const [search, setSearch] = React.useState("");
  const [niche, setNiche] = React.useState("");
  const [platform, setPlatform] = React.useState("");
  const [sort, setSort] = React.useState<"match_score" | "budget_desc" | "newest">("match_score");

  const { data: profile } = useProfile();
  const { data, isLoading, isError, error, refetch } = useCampaigns({
    page_size: 50,
    search: search || undefined,
    niche: niche || undefined,
    platform: platform || undefined,
    sort,
  });

  const subtitle =
    profile && "niche" in profile
      ? `Live campaign feed scored against your profile (${profile.niche} · ${profile.platform} · ${new Intl.NumberFormat("en-US").format(profile.rate_or_budget_bdt)} BDT).`
      : "Live campaign feed scored against your profile.";

  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">Browse Campaign Briefs</h1>
      <p className="mt-1 text-sm text-slate-500">{subtitle}</p>

      <div className="mt-6 flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-surface-card p-4">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search briefs, brands..."
            className="w-full rounded-lg border border-slate-300 py-2.5 pl-9 pr-3 text-sm focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/20"
          />
        </div>
        <Select value={niche} onChange={(e) => setNiche(e.target.value)} className="w-auto">
          <option value="">Niche: All</option>
          {NICHES.map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </Select>
        <Select value={platform} onChange={(e) => setPlatform(e.target.value)} className="w-auto">
          <option value="">Platform: All</option>
          {PLATFORMS.map((p) => (
            <option key={p} value={p}>
              {p.charAt(0) + p.slice(1).toLowerCase()}
            </option>
          ))}
        </Select>
        <Select
          value={sort}
          onChange={(e) => setSort(e.target.value as typeof sort)}
          className="w-auto"
        >
          <option value="match_score">Sort: Highest Match %</option>
          <option value="budget_desc">Sort: Highest Budget</option>
          <option value="newest">Sort: Newest</option>
        </Select>
      </div>

      <div className="mt-6 space-y-4">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!data?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No campaigns match right now"
          emptyDescription="Try widening your filters, or check back soon — new briefs post daily."
        >
          {data?.items.map((campaign) => (
            <CampaignFeedCard key={campaign.id} campaign={campaign} />
          ))}
        </QueryState>
      </div>
    </div>
  );
}
