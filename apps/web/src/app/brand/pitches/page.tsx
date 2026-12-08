"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Star } from "lucide-react";
import { toast } from "sonner";

import type { components } from "@brandkotha/api-client";

import { apiErrorMessage } from "@/lib/api-error";
import { formatBdt } from "@/lib/format";
import { useCampaigns } from "@/hooks/use-campaigns";
import { useIncomingBrandPitches } from "@/hooks/use-pitches";
import { useUpdatePitchStatus } from "@/hooks/use-pitch-actions";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MatchRing } from "@/components/ui/match-ring";
import { QueryState } from "@/components/ui/query-state";
import { Select } from "@/components/ui/input";
import { ApplicationStatusBadge } from "@/components/shared/status-badge";

type PitchRead = components["schemas"]["PitchRead"];

function PitchCard({ pitch }: { pitch: PitchRead }) {
  const router = useRouter();
  const updateStatus = useUpdatePitchStatus(pitch.id);

  async function handleAccept() {
    try {
      await updateStatus.mutateAsync("ACCEPTED");
      toast.success("Pitch accepted — 1:1 chat is now open.");
      router.push("/brand/chat");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't accept this pitch."));
    }
  }

  async function handleDecline() {
    try {
      await updateStatus.mutateAsync("DECLINED");
      toast.success("Pitch declined.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't decline this pitch."));
    }
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <Avatar name={pitch.creator?.display_name ?? "Creator"} src={pitch.creator?.avatar_url} />
          <div>
            <div className="flex items-center gap-2">
              <p className="font-display font-bold text-ink-900">{pitch.creator?.display_name}</p>
              <ApplicationStatusBadge status={pitch.status} />
            </div>
            <p className="text-xs text-slate-500">
              @{pitch.creator?.handle.replace(/^@/, "")} · {pitch.creator?.platform} ·{" "}
              {pitch.creator?.followers_count.toLocaleString()} followers ·{" "}
              <span className="inline-flex items-center gap-0.5">
                <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                {pitch.creator?.avg_rating} ({pitch.creator?.review_count})
              </span>
            </p>
          </div>
        </div>

        {pitch.match_score !== null && pitch.match_score !== undefined ? (
          <div className="flex shrink-0 flex-col items-center gap-1">
            <MatchRing score={pitch.match_score} size={52} />
          </div>
        ) : null}
      </div>

      <div className="mt-3 rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
        <p>
          Pitch for: <span className="font-semibold">{pitch.campaign_title}</span>
        </p>
        <p className="mt-1 italic">&ldquo;{pitch.pitch_message}&rdquo;</p>
        {pitch.screening_answer ? (
          <p className="mt-2 text-xs text-slate-500">
            <span className="font-semibold">Screening Answer:</span> {pitch.screening_answer}
          </p>
        ) : null}
      </div>

      <div className="mt-4 flex items-center justify-between">
        <div>
          <p className="text-xs uppercase tracking-wide text-slate-400">Proposed Rate</p>
          <p className="font-display text-lg font-extrabold text-ink-900">
            {formatBdt(pitch.proposed_rate_bdt)}
          </p>
        </div>
        <div className="flex gap-2">
          {pitch.status === "PENDING" ? (
            <>
              <Button size="sm" variant="outline" onClick={handleDecline} disabled={updateStatus.isPending}>
                Decline
              </Button>
              <Button size="sm" onClick={handleAccept} disabled={updateStatus.isPending}>
                Accept &amp; Open Chat
              </Button>
            </>
          ) : pitch.status === "ACCEPTED" ? (
            <Button size="sm" variant="secondary" onClick={() => router.push("/brand/chat")}>
              Open 1:1 Chat →
            </Button>
          ) : null}
        </div>
      </div>
    </Card>
  );
}

export default function BrandIncomingPitchesPage() {
  return (
    <React.Suspense fallback={null}>
      <BrandIncomingPitchesContent />
    </React.Suspense>
  );
}

function BrandIncomingPitchesContent() {
  const searchParams = useSearchParams();
  const [campaignId, setCampaignId] = React.useState(searchParams.get("campaign_id") ?? "");
  const [status, setStatus] = React.useState("");

  const { data: campaigns } = useCampaigns({ page_size: 50 });
  const { data, isLoading, isError, error, refetch } = useIncomingBrandPitches({
    campaign_id: campaignId || undefined,
    status: status || undefined,
  });

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-ink-900">
            Incoming Creator Pitches
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Ranked with BrandKotha&apos;s deterministic 50/25/25 Match Score. Accepting a pitch
            auto-opens private 1:1 chat.
          </p>
        </div>
        <div className="flex gap-2">
          <Select value={campaignId} onChange={(e) => setCampaignId(e.target.value)} className="w-auto">
            <option value="">All Campaigns</option>
            {campaigns?.items.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </Select>
          <Select value={status} onChange={(e) => setStatus(e.target.value)} className="w-auto">
            <option value="">All Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="ACCEPTED">Accepted</option>
            <option value="DECLINED">Declined</option>
            <option value="WITHDRAWN">Withdrawn</option>
          </Select>
        </div>
      </div>

      <div className="mt-6 space-y-4">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!data?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No pitches yet"
          emptyDescription="Pitches will appear here as creators respond to your briefs."
        >
          {data?.items.map((pitch) => (
            <PitchCard key={pitch.id} pitch={pitch} />
          ))}
        </QueryState>
      </div>
    </div>
  );
}
