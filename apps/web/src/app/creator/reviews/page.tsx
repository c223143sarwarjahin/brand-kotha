"use client";

import * as React from "react";
import { Star } from "lucide-react";
import { toast } from "sonner";

import { apiErrorMessage } from "@/lib/api-error";
import { formatDate } from "@/lib/format";
import { useMyPitches } from "@/hooks/use-pitches";
import { useMyReviews, useSubmitReview } from "@/hooks/use-reviews";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select, Textarea } from "@/components/ui/input";
import { QueryState } from "@/components/ui/query-state";

function PostReviewForm() {
  const { data: pitches } = useMyPitches();
  const acceptedPitches = pitches?.items.filter((p) => p.status === "ACCEPTED") ?? [];

  const [pitchId, setPitchId] = React.useState("");
  const [stars, setStars] = React.useState(5);
  const [comment, setComment] = React.useState("");

  const submitReview = useSubmitReview(pitchId);

  async function handlePost() {
    if (!pitchId) {
      toast.error("Select which collaboration you're reviewing.");
      return;
    }
    if (!comment.trim()) {
      toast.error("Share a few words of feedback.");
      return;
    }
    try {
      await submitReview.mutateAsync({ stars, comment: comment.trim() });
      toast.success("Review posted!");
      setComment("");
    } catch (err) {
      toast.error(
        apiErrorMessage(
          err,
          "Not eligible yet — the deliverable must be approved, or 7 days must pass since acceptance.",
        ),
      );
    }
  }

  return (
    <Card>
      <h2 className="mb-3 font-display text-base font-bold text-ink-900">
        Leave a Review for an Accepted Collaboration
      </h2>
      <div className="flex flex-col gap-3 sm:flex-row">
        <Select value={pitchId} onChange={(e) => setPitchId(e.target.value)} className="sm:w-64">
          <option value="">Select a collaboration…</option>
          {acceptedPitches.map((p) => (
            <option key={p.id} value={p.id}>
              {p.campaign_title}
            </option>
          ))}
        </Select>
        <Select
          value={stars}
          onChange={(e) => setStars(Number(e.target.value))}
          className="sm:w-40"
        >
          {[5, 4, 3, 2, 1].map((n) => (
            <option key={n} value={n}>
              {"★".repeat(n)} ({n} Stars)
            </option>
          ))}
        </Select>
        <Textarea
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Share honest feedback on communication, quality & punctuality…"
          rows={1}
          className="flex-1"
        />
        <Button onClick={handlePost} disabled={submitReview.isPending} className="shrink-0">
          Post Review
        </Button>
      </div>
      {acceptedPitches.length === 0 ? (
        <p className="mt-2 text-xs text-slate-400">
          No accepted collaborations yet — reviews unlock once a pitch is accepted.
        </p>
      ) : null}
    </Card>
  );
}

export default function CreatorReviewsPage() {
  const { data, isLoading, isError, error, refetch } = useMyReviews();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-extrabold text-ink-900">Verified Mutual Reviews</h1>
        <p className="mt-1 text-sm text-slate-500">
          Reviews are strictly gated on ACCEPTED collaborations (1 review per side) and atomically
          update average ratings.
        </p>
      </div>

      <PostReviewForm />

      <QueryState
        isLoading={isLoading}
        isError={isError}
        error={error}
        isEmpty={!data?.items.length}
        onRetry={() => refetch()}
        emptyTitle="No reviews yet"
        emptyDescription="Reviews you receive from brands will show up here."
      >
        <div className="space-y-3">
          {data?.items.map((review) => (
            <Card key={review.id}>
              <div className="flex items-center justify-between">
                <p className="text-sm text-ink-900">{review.comment}</p>
                <div className="flex shrink-0 items-center gap-0.5 text-amber-500">
                  {Array.from({ length: 5 }).map((_, i) => (
                    <Star
                      key={i}
                      className="h-4 w-4"
                      fill={i < review.stars ? "currentColor" : "none"}
                    />
                  ))}
                </div>
              </div>
              <p className="mt-2 text-xs uppercase tracking-wide text-slate-400">
                Verified Deal · {formatDate(review.created_at)}
              </p>
            </Card>
          ))}
        </div>
      </QueryState>
    </div>
  );
}
