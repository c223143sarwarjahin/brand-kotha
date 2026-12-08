"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { apiErrorMessage } from "@/lib/api-error";
import { formatBdt, formatDate } from "@/lib/format";
import { useCampaign } from "@/hooks/use-campaigns";
import { useSubmitPitch } from "@/hooks/use-pitch-actions";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { FieldError, Input, Label, Textarea } from "@/components/ui/input";
import { MatchRing } from "@/components/ui/match-ring";
import { QueryState } from "@/components/ui/query-state";
import { ApplicationStatusBadge } from "@/components/shared/status-badge";

const schema = z.object({
  proposed_rate_bdt: z.coerce.number().int().min(0, "Enter your proposed rate."),
  pitch_message: z.string().min(1, "Tell the brand why you're a fit."),
  screening_answer: z.string().optional(),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

export default function CreatorCampaignDetailPage() {
  const router = useRouter();
  const { id } = useParams<{ id: string }>();
  const { data: campaign, isLoading, isError, error, refetch } = useCampaign(id);
  const submitPitch = useSubmitPitch(id);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormInput, unknown, FormOutput>({ resolver: zodResolver(schema) });

  async function onSubmit(values: FormOutput) {
    try {
      await submitPitch.mutateAsync(values);
      toast.success("Pitch submitted! Track it under My Pitches & Work.");
      router.push("/creator/pitches");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't submit your pitch."));
    }
  }

  return (
    <div>
      <Link href="/creator/campaigns" className="text-sm font-medium text-slate-500 hover:text-ink-900">
        ← Back to Campaign Feed
      </Link>

      <div className="mt-4">
        <QueryState isLoading={isLoading} isError={isError} error={error} onRetry={() => refetch()}>
          {campaign ? (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="space-y-6 lg:col-span-2">
                <Card>
                  <div className="mb-3 flex flex-wrap items-center gap-2">
                    <Badge>{campaign.platform}</Badge>
                    <Badge>{campaign.category}</Badge>
                    {campaign.deadline ? (
                      <span className="text-xs text-slate-500">
                        Deadline: {formatDate(campaign.deadline)}
                      </span>
                    ) : null}
                  </div>
                  <h1 className="font-display text-2xl font-extrabold text-ink-900">
                    {campaign.title}
                  </h1>

                  <div className="mt-4 flex items-center justify-between rounded-xl bg-slate-50 p-4">
                    <div>
                      <p className="text-sm font-semibold text-ink-900">{campaign.brand_name}</p>
                      <p className="text-xs text-slate-500">
                        {campaign.content_format ?? campaign.campaign_type.replace("_", " ")}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-xs uppercase tracking-wide text-slate-400">Budget</p>
                      <p className="font-display text-xl font-extrabold text-emerald-700">
                        {formatBdt(campaign.budget_bdt)}
                      </p>
                    </div>
                  </div>

                  {campaign.objective ? (
                    <p className="mt-4 text-sm text-slate-600">{campaign.objective}</p>
                  ) : null}

                  {campaign.deliverables?.length ? (
                    <div className="mt-5">
                      <h3 className="mb-2 text-sm font-bold text-ink-900">Deliverables Checklist</h3>
                      <ul className="space-y-1.5 text-sm text-slate-700">
                        {campaign.deliverables.map((d, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="mt-0.5 text-emerald-600">✓</span>
                            {d}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {campaign.dos?.length || campaign.donts?.length ? (
                    <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {campaign.dos?.length ? (
                        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3">
                          <p className="mb-1 text-xs font-bold text-emerald-800">Do&apos;s</p>
                          <p className="text-xs text-emerald-900">{campaign.dos.join("; ")}</p>
                        </div>
                      ) : null}
                      {campaign.donts?.length ? (
                        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3">
                          <p className="mb-1 text-xs font-bold text-rose-800">Don&apos;ts</p>
                          <p className="text-xs text-rose-900">{campaign.donts.join("; ")}</p>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </Card>

                {campaign.reference_links?.length ? (
                  <Card>
                    <CardTitle>Brand Visual References</CardTitle>
                    <ul className="mt-2 space-y-1 text-sm text-emerald-700">
                      {campaign.reference_links.map((link, i) => (
                        <li key={i}>
                          <a href={link} target="_blank" rel="noreferrer" className="hover:underline">
                            {link}
                          </a>
                        </li>
                      ))}
                    </ul>
                  </Card>
                ) : null}
              </div>

              <div className="space-y-6">
                {campaign.match_score !== null && campaign.match_score !== undefined ? (
                  <Card>
                    <p className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">
                      Your Deterministic Match Breakdown
                    </p>
                    <div className="flex items-center gap-4">
                      <MatchRing score={campaign.match_score} size={64} />
                      {campaign.match_breakdown ? (
                        <div className="flex flex-wrap gap-1.5">
                          <Badge variant={campaign.match_breakdown.breakdown.niche_pts ? "success" : "default"}>
                            Niche +{campaign.match_breakdown.breakdown.niche_pts}
                          </Badge>
                          <Badge variant={campaign.match_breakdown.breakdown.platform_pts ? "success" : "default"}>
                            Plat +{campaign.match_breakdown.breakdown.platform_pts}
                          </Badge>
                          <Badge variant={campaign.match_breakdown.breakdown.budget_pts ? "success" : "default"}>
                            Budget +{campaign.match_breakdown.breakdown.budget_pts}
                          </Badge>
                        </div>
                      ) : null}
                    </div>
                  </Card>
                ) : null}

                <Card>
                  <CardTitle>
                    {campaign.my_application_status ? "Your Pitch" : "Submit Your Pitch"}
                  </CardTitle>

                  {campaign.my_application_status ? (
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
                      <div className="mb-2 flex items-center justify-between">
                        <span className="text-sm font-semibold text-emerald-900">Pitch Submitted</span>
                        <ApplicationStatusBadge status={campaign.my_application_status} />
                      </div>
                      <p className="text-xs text-emerald-800">
                        BrandKotha enforces 1 pitch per campaign to keep brand inboxes clean.
                      </p>
                      <Link href="/creator/pitches">
                        <Button variant="secondary" size="sm" className="mt-3 w-full">
                          Track in My Pitches →
                        </Button>
                      </Link>
                    </div>
                  ) : (
                    <form className="space-y-3" onSubmit={handleSubmit(onSubmit)}>
                      <div>
                        <Label htmlFor="proposed_rate_bdt">Proposed Rate (৳)</Label>
                        <Input
                          id="proposed_rate_bdt"
                          type="number"
                          {...register("proposed_rate_bdt")}
                        />
                        <FieldError message={errors.proposed_rate_bdt?.message} />
                      </div>
                      <div>
                        <Label htmlFor="pitch_message">Pitch Message</Label>
                        <Textarea
                          id="pitch_message"
                          placeholder="Tell the brand why you're the right fit…"
                          {...register("pitch_message")}
                        />
                        <FieldError message={errors.pitch_message?.message} />
                      </div>
                      {campaign.screening_question ? (
                        <div>
                          <Label htmlFor="screening_answer">{campaign.screening_question}</Label>
                          <Textarea id="screening_answer" {...register("screening_answer")} />
                          <FieldError message={errors.screening_answer?.message} />
                        </div>
                      ) : null}
                      <Button type="submit" className="w-full" disabled={isSubmitting}>
                        {isSubmitting ? "Submitting…" : "Submit Pitch"}
                      </Button>
                    </form>
                  )}
                </Card>
              </div>
            </div>
          ) : null}
        </QueryState>
      </div>
    </div>
  );
}
