"use client";

import Link from "next/link";
import { toast } from "sonner";

import type { components } from "@brandkotha/api-client";

import { apiErrorMessage } from "@/lib/api-error";
import { formatBdt } from "@/lib/format";
import { useIncomingBrandPitches } from "@/hooks/use-pitches";
import { useApproveDeliverable } from "@/hooks/use-pitch-actions";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { QueryState } from "@/components/ui/query-state";
import { DeliverableStatusBadge } from "@/components/shared/status-badge";

type PitchRead = components["schemas"]["PitchRead"];

function CollaborationCard({ pitch }: { pitch: PitchRead }) {
  const approveDeliverable = useApproveDeliverable(pitch.id);

  async function handleApprove() {
    try {
      await approveDeliverable.mutateAsync();
      toast.success("Deliverable approved — mutual reviews are now unlocked.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't approve this deliverable."));
    }
  }

  return (
    <Card>
      <div className="flex items-center justify-between">
        <DeliverableStatusBadge status={pitch.deliverable_status} />
        <span className="text-sm font-semibold text-slate-500">
          Agreed Rate: {formatBdt(pitch.proposed_rate_bdt)}
        </span>
      </div>
      <h3 className="mt-2 font-display text-lg font-bold text-ink-900">{pitch.campaign_title}</h3>
      <p className="mt-1 text-sm text-slate-500">
        Creator: <span className="font-semibold text-ink-900">{pitch.creator?.display_name}</span>{" "}
        (@{pitch.creator?.handle.replace(/^@/, "")})
      </p>

      {pitch.deliverable_url ? (
        <div className="mt-3 rounded-xl bg-slate-50 p-3 text-sm">
          <span className="font-semibold text-ink-900">Submitted Draft URL: </span>
          <a
            href={pitch.deliverable_url}
            target="_blank"
            rel="noreferrer"
            className="text-emerald-700 hover:underline"
          >
            {pitch.deliverable_url}
          </a>
        </div>
      ) : (
        <p className="mt-3 text-sm text-slate-400">Awaiting the creator&apos;s deliverable submission.</p>
      )}

      <div className="mt-4 flex items-center justify-end gap-2">
        <Link href="/brand/chat">
          <Button size="sm" variant="outline">
            Open 1:1 Chat
          </Button>
        </Link>
        {pitch.deliverable_status === "SUBMITTED" ? (
          <Button size="sm" onClick={handleApprove} disabled={approveDeliverable.isPending}>
            Approve &amp; Mark Completed
          </Button>
        ) : pitch.deliverable_status === "APPROVED" ? (
          <Link href="/brand/reviews">
            <Button size="sm" variant="secondary">
              Leave Mutual Review →
            </Button>
          </Link>
        ) : null}
      </div>
    </Card>
  );
}

export default function BrandCollaborationsPage() {
  const { data, isLoading, isError, error, refetch } = useIncomingBrandPitches({
    status: "ACCEPTED",
  });

  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">
        Active Collaborations &amp; Deliverables
      </h1>
      <p className="mt-1 text-sm text-slate-500">
        Track submitted drafts and approve completed work to unlock mutual reviews.
      </p>

      <div className="mt-6 space-y-4">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!data?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No active collaborations yet"
          emptyDescription="Accept a pitch from Incoming Pitches to start a collaboration."
        >
          {data?.items.map((pitch) => (
            <CollaborationCard key={pitch.id} pitch={pitch} />
          ))}
        </QueryState>
      </div>
    </div>
  );
}
