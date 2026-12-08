"use client";

import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { apiErrorMessage } from "@/lib/api-error";
import { useCreateCampaign } from "@/hooks/use-campaigns";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { FieldError, Input, Label, Select, Textarea } from "@/components/ui/input";

const NICHES = ["Beauty", "Skincare", "Fashion", "Food", "Tech", "Lifestyle", "Fitness", "Travel"];
const PLATFORMS = ["INSTAGRAM", "FACEBOOK", "YOUTUBE", "TIKTOK"] as const;
const CAMPAIGN_TYPES = ["PAID_PROMO", "PR_BARTER", "UGC"] as const;

function linesToArray(value: string): string[] {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

const schema = z.object({
  title: z.string().min(1, "Give your campaign a title."),
  category: z.string().min(1, "Select a niche."),
  platform: z.enum(PLATFORMS),
  campaign_type: z.enum(CAMPAIGN_TYPES),
  budget_bdt: z.coerce.number().int().min(0, "Enter a budget."),
  content_format: z.string().optional(),
  deadline: z.string().optional(),
  deliverables: z.string().min(1, "List at least one deliverable (one per line)."),
  dos: z.string().optional(),
  donts: z.string().optional(),
  reference_link: z.string().url("Enter a valid URL.").optional().or(z.literal("")),
  screening_question: z.string().optional(),
});
type FormInput = z.input<typeof schema>;
type FormOutput = z.output<typeof schema>;

export default function NewCampaignPage() {
  const router = useRouter();
  const createCampaign = useCreateCampaign();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormInput, unknown, FormOutput>({
    resolver: zodResolver(schema),
    defaultValues: { campaign_type: "PAID_PROMO" },
  });

  async function onSubmit(values: FormOutput) {
    try {
      await createCampaign.mutateAsync({
        title: values.title,
        category: values.category,
        platform: values.platform,
        campaign_type: values.campaign_type,
        budget_bdt: values.budget_bdt,
        content_format: values.content_format || undefined,
        deadline: values.deadline || undefined,
        deliverables: linesToArray(values.deliverables),
        dos: values.dos ? linesToArray(values.dos) : undefined,
        donts: values.donts ? linesToArray(values.donts) : undefined,
        reference_links: values.reference_link ? [values.reference_link] : undefined,
        screening_question: values.screening_question || undefined,
      });
      toast.success("Campaign brief published!");
      router.push("/brand/campaigns");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't publish this campaign."));
    }
  }

  return (
    <div>
      <p className="text-xs font-bold uppercase tracking-wide text-emerald-700">
        Structured Campaign Brief Builder
      </p>
      <h1 className="mt-1 font-display text-2xl font-extrabold text-ink-900">
        Post a New Campaign Brief
      </h1>
      <p className="mt-1 text-sm text-slate-500">
        Attach exact deliverables, visual moodboard references, and a screening question so
        matched creators pitch accurately.
      </p>

      <form className="mt-6 space-y-6" onSubmit={handleSubmit(onSubmit)}>
        <Card>
          <CardTitle>1. Campaign Basics &amp; Budget (৳ BDT)</CardTitle>
          <div className="mt-4 space-y-4">
            <div>
              <Label htmlFor="title">Campaign Title</Label>
              <Input
                id="title"
                placeholder="e.g. Eid Glow Serum — 30s Aesthetic Reel + Raw UGC Ad"
                {...register("title")}
              />
              <FieldError message={errors.title?.message} />
            </div>
            <div className="grid grid-cols-3 gap-4">
              <div>
                <Label htmlFor="category">Niche / Category (50 pts)</Label>
                <Select id="category" {...register("category")} defaultValue="">
                  <option value="" disabled>
                    Select niche
                  </option>
                  {NICHES.map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </Select>
                <FieldError message={errors.category?.message} />
              </div>
              <div>
                <Label htmlFor="platform">Target Platform (25 pts)</Label>
                <Select id="platform" {...register("platform")} defaultValue="">
                  <option value="" disabled>
                    Select platform
                  </option>
                  {PLATFORMS.map((p) => (
                    <option key={p} value={p}>
                      {p.charAt(0) + p.slice(1).toLowerCase()}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <Label htmlFor="campaign_type">Campaign Type</Label>
                <Select id="campaign_type" {...register("campaign_type")}>
                  <option value="PAID_PROMO">Paid Promotional</option>
                  <option value="PR_BARTER">PR Barter</option>
                  <option value="UGC">UGC</option>
                </Select>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-4">
              <div>
                <Label htmlFor="budget_bdt">Budget in ৳ BDT (25 pts)</Label>
                <Input id="budget_bdt" type="number" {...register("budget_bdt")} />
                <FieldError message={errors.budget_bdt?.message} />
              </div>
              <div>
                <Label htmlFor="content_format">Content Format</Label>
                <Input
                  id="content_format"
                  placeholder="Instagram Reel (9:16) + 2 Stories"
                  {...register("content_format")}
                />
              </div>
              <div>
                <Label htmlFor="deadline">Submission Deadline</Label>
                <Input id="deadline" type="date" {...register("deadline")} />
              </div>
            </div>
          </div>
        </Card>

        <Card>
          <CardTitle>2. Deliverables &amp; Creative Direction</CardTitle>
          <div className="mt-4 space-y-4">
            <div>
              <Label htmlFor="deliverables">Required Deliverables (one per line)</Label>
              <Textarea
                id="deliverables"
                rows={3}
                placeholder={"1x 30-45 sec vertical Reel with Bangla voiceover\n2x Story frames with product swipe-up link"}
                {...register("deliverables")}
              />
              <FieldError message={errors.deliverables?.message} />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <Label htmlFor="dos">Do&apos;s (Must Include)</Label>
                <Textarea id="dos" placeholder="Natural daylight, close-up product texture shot…" {...register("dos")} />
              </div>
              <div>
                <Label htmlFor="donts">Don&apos;ts (Avoid)</Label>
                <Textarea id="donts" placeholder="No heavy filters; no copyrighted music…" {...register("donts")} />
              </div>
            </div>
          </div>
        </Card>

        <Card>
          <CardTitle>3. Visual References &amp; Screening Question</CardTitle>
          <div className="mt-4 space-y-4">
            <div>
              <Label htmlFor="reference_link">Reference Reel / Link</Label>
              <Input
                id="reference_link"
                placeholder="https://instagram.com/reel/example-aesthetic-ref"
                {...register("reference_link")}
              />
              <FieldError message={errors.reference_link?.message} />
            </div>
            <div>
              <Label htmlFor="screening_question">Creator Screening Question (Mandatory on Pitch)</Label>
              <Input
                id="screening_question"
                placeholder="Have you created similar reels in this niche? What is your turnaround time?"
                {...register("screening_question")}
              />
            </div>
          </div>
        </Card>

        <div className="flex justify-end gap-3">
          <Button type="button" variant="outline" onClick={() => router.push("/brand/campaigns")}>
            Cancel
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Publishing…" : "Publish Campaign Brief →"}
          </Button>
        </div>
      </form>
    </div>
  );
}
