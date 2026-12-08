"use client";

import * as React from "react";
import Link from "next/link";
import { toast } from "sonner";

import { apiErrorMessage } from "@/lib/api-error";
import { formatBdt } from "@/lib/format";
import { useMyPitches } from "@/hooks/use-pitches";
import { useSubmitDeliverable, useWithdrawPitch } from "@/hooks/use-pitch-actions";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { QueryState } from "@/components/ui/query-state";
import { ApplicationStatusBadge, DeliverableStatusBadge } from "@/components/shared/status-badge";

function PitchCard({ pitch }: { pitch: NonNullable<ReturnType<typeof useMyPitches>["data"]>["items"][number] }) {
  const [draftUrl, setDraftUrl] = React.useState(pitch.deliverable_url ?? "");
  const submitDeliverable = useSubmitDeliverable(pitch.id);
  const withdrawPitch = useWithdrawPitch(pitch.id);

  async function handleSubmitDeliverable() {
    if (!draftUrl.trim()) {
      toast.error("Paste a link to your draft or final file first.");
      return;
    }
    try {
      await submitDeliverable.mutateAsync(draftUrl.trim());
      toast.success("Deliverable submitted for brand review.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't submit your deliverable."));
    }
  }

  async function handleWithdraw() {
    try {
      await withdrawPitch.mutateAsync();
      toast.success("Pitch withdrawn.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't withdraw this pitch."));
    }
  }

  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2">
        <ApplicationStatusBadge status={pitch.status} />
        {pitch.status === "ACCEPTED" ? (
          <DeliverableStatusBadge status={pitch.deliverable_status} />
        ) : null}
      </div>
      <div className="mt-2 flex items-start justify-between gap-4">
        <h3 className="font-display text-lg font-bold text-ink-900">{pitch.campaign_title}</h3>
        <span className="shrink-0 font-display text-lg font-extrabold text-ink-900">
          {formatBdt(pitch.proposed_rate_bdt)}
        </span>
      </div>

      <blockquote className="mt-2 rounded-xl bg-slate-50 p-3 text-sm italic text-slate-600">
        &ldquo;{pitch.pitch_message}&rdquo;
      </blockquote>

      {pitch.status === "ACCEPTED" && pitch.deliverable_status !== "APPROVED" ? (
        <div className="mt-4 flex items-center gap-2">
          <Input
            value={draftUrl}
            onChange={(e) => setDraftUrl(e.target.value)}
            placeholder="https://drive.google.com/…"
          />
          <Button
            size="sm"
            onClick={handleSubmitDeliverable}
            disabled={submitDeliverable.isPending}
            className="shrink-0"
          >
            {pitch.deliverable_url ? "Update Deliverable" : "Submit Deliverable"}
          </Button>
        </div>
      ) : null}

      <div className="mt-4 flex items-center justify-between">
        <Link href="/creator/chat" className="text-sm font-semibold text-emerald-700 hover:underline">
          1:1 Chat →
        </Link>
        {pitch.status === "PENDING" ? (
          <Button size="sm" variant="outline" onClick={handleWithdraw} disabled={withdrawPitch.isPending}>
            Withdraw Pitch
          </Button>
        ) : null}
      </div>
    </Card>
  );
}

export default function CreatorPitchesPage() {
  const { data, isLoading, isError, error, refetch } = useMyPitches();

  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">
        My Pitches &amp; Collaborations
      </h1>
      <p className="mt-1 text-sm text-slate-500">
        Track pitch statuses, submit deliverable links for accepted deals, and unlock mutual reviews.
      </p>

      <div className="mt-6 space-y-4">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!data?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No pitches yet"
          emptyDescription="Browse open campaigns and submit your first pitch."
        >
          {data?.items.map((pitch) => <PitchCard key={pitch.id} pitch={pitch} />)}
        </QueryState>
      </div>
    </div>
  );
}
