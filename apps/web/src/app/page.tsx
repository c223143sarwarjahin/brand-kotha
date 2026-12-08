"use client";

import Link from "next/link";
import {
  ArrowRight,
  Briefcase,
  Menu,
  Quote,
  ShieldCheck,
  Sparkles,
  Star,
  Zap,
} from "lucide-react";

import { formatBdt } from "@/lib/format";
import { usePublicFeaturedCampaigns } from "@/hooks/use-public-campaigns";
import { usePublicFeaturedReviews } from "@/hooks/use-public-reviews";
import { Badge, MatchScoreBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

const CITIES = ["Dhaka", "Chattogram", "Sylhet", "Khulna", "Rajshahi"];

const HOW_IT_WORKS = [
  {
    step: "01",
    title: "Post a Brief",
    description: "Add deliverables, references, and your ৳ budget.",
  },
  {
    step: "02",
    title: "Review Matched Pitches",
    description: "Compare 0–100% matched creators and transparent rates.",
  },
  {
    step: "03",
    title: "Collaborate & Review",
    description: "Unlock private chat, approve deliverables, and rate.",
  },
];

const PRICING_TIERS = [
  {
    label: "Creator Membership",
    amount: 299,
    description: "Unlimited campaign pitches, verified portfolio, direct 1:1 brand chat.",
    icon: Sparkles,
    tone: "emerald" as const,
  },
  {
    label: "Brand Standard",
    amount: 999,
    description: "Publish unlimited briefs, full creator search, ৳0 pay-per-lead fees.",
    icon: Briefcase,
    tone: "neutral" as const,
    popular: true,
  },
  {
    label: "Brand Premium",
    amount: 2499,
    description: "Priority campaign placement, multi-seat readiness, fast verification.",
    icon: ShieldCheck,
    tone: "amber" as const,
  },
];

function SiteNav() {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/80 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-700 font-display text-sm font-extrabold text-white shadow-sm shadow-emerald-600/30">
            BK
          </div>
          <span className="font-display text-base font-extrabold tracking-tight text-ink-900">
            BrandKotha
          </span>
        </div>

        <nav className="hidden items-center gap-7 text-sm font-medium text-ink-700 md:flex">
          <a href="#featured-briefs" className="transition-colors hover:text-emerald-700">
            Browse Campaigns
          </a>
          <Link href="/register?role=CREATOR" className="transition-colors hover:text-emerald-700">
            Find Creators
          </Link>
          <Link href="/register?role=BRAND" className="transition-colors hover:text-emerald-700">
            Post a Brief
          </Link>
        </nav>

        <div className="hidden items-center gap-4 md:flex">
          <Link href="/login" className="text-sm font-semibold text-ink-700 hover:text-ink-900">
            Sign In
          </Link>
          <Link href="/register">
            <Button size="sm" className="shadow-md shadow-emerald-600/20">
              Get Started Free
            </Button>
          </Link>
        </div>

        <Link href="/register" className="md:hidden" aria-label="Menu">
          <Menu className="h-6 w-6 text-ink-700" />
        </Link>
      </div>
    </header>
  );
}

function HeroVisual() {
  return (
    <div className="relative mx-auto max-w-md lg:mx-0">
      <div className="absolute -right-10 -top-10 h-56 w-56 rounded-full bg-emerald-300/40 blur-3xl" />
      <div className="absolute -bottom-10 -left-10 h-56 w-56 rounded-full bg-amber-200/30 blur-3xl" />

      <div className="relative rounded-2xl border border-slate-200 bg-white p-2 shadow-2xl shadow-slate-900/10">
        <div className="flex items-center gap-1.5 rounded-t-xl bg-slate-50 px-3 py-2">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
          <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
          <span className="ml-3 rounded-full bg-white px-3 py-0.5 text-[11px] font-medium text-slate-400">
            app.brandkotha.com/creator/campaigns
          </span>
        </div>

        <div className="space-y-3 p-4">
          <div className="rounded-xl border border-slate-100 bg-surface-card p-4">
            <div className="flex items-center justify-between">
              <Badge variant="default">Instagram</Badge>
              <MatchScoreBadge score={100} />
            </div>
            <p className="mt-3 font-display text-sm font-bold text-ink-900">
              Winter Vitamin-C Serum Reel
            </p>
            <p className="mt-0.5 text-xs text-slate-500">
              Aarong Glow Botanicals · 3 deliverables
            </p>
            <div className="mt-3 flex items-center justify-between">
              <span className="font-display text-base font-extrabold text-emerald-700">
                ৳14,000
              </span>
              <span className="rounded-lg bg-ink-900 px-3 py-1.5 text-xs font-bold text-white">
                Pitch Now
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3 rounded-xl border border-slate-100 bg-surface-card p-3">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-xs font-bold text-white">
              AG
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-ink-900">
                Aarong Glow Botanicals
              </p>
              <p className="truncate text-xs text-slate-500">
                &ldquo;Pitch accepted — let&apos;s talk deliverables.&rdquo;
              </p>
            </div>
          </div>
        </div>
      </div>

      <div className="absolute -right-1 -top-4 flex -rotate-6 items-center gap-1.5 rounded-full border border-emerald-100 bg-white px-3 py-2 text-xs font-bold text-emerald-700 shadow-lg sm:-right-6 sm:-top-6">
        <Zap className="h-3.5 w-3.5 fill-emerald-500 text-emerald-500" />
        100% Match
      </div>

      <div className="absolute -bottom-4 -left-1 flex rotate-3 items-center gap-2 rounded-xl border border-slate-100 bg-white p-3 shadow-lg sm:-bottom-6 sm:-left-6">
        <ShieldCheck className="h-6 w-6 shrink-0 text-emerald-600" />
        <div>
          <p className="text-xs font-bold text-ink-900">Payment Verified</p>
          <p className="text-[11px] text-slate-500">bKash · SSLCommerz</p>
        </div>
      </div>
    </div>
  );
}

function TrustStrip() {
  return (
    <div className="border-y border-slate-200 bg-white py-6">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-center gap-x-8 gap-y-2 px-4 sm:px-6">
        <span className="text-xs font-bold uppercase tracking-wide text-slate-400">
          Trusted across
        </span>
        {CITIES.map((city) => (
          <span key={city} className="text-sm font-semibold text-slate-400">
            {city}
          </span>
        ))}
      </div>
    </div>
  );
}

function FeaturedBriefs() {
  const { data, isLoading } = usePublicFeaturedCampaigns(2);
  const items = data?.items ?? [];

  if (!isLoading && items.length === 0) return null;

  return (
    <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
            </span>
            <p className="text-xs font-bold uppercase tracking-wide text-emerald-600">
              Live on BrandKotha
            </p>
          </div>
          <h2 className="mt-2 font-display text-2xl font-extrabold text-ink-900 sm:text-3xl">
            Featured Open Campaign Briefs
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            {data ? `${data.total_open} open briefs live right now` : "Loading live briefs…"} from
            verified Bangladeshi brands.
          </p>
        </div>
        <Link
          href="/register?role=CREATOR"
          className="text-sm font-semibold text-emerald-700 hover:underline"
        >
          Explore All Briefs →
        </Link>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
        {isLoading
          ? Array.from({ length: 2 }).map((_, i) => (
              <div key={i} className="h-36 animate-pulse rounded-2xl bg-slate-100" />
            ))
          : items.map((campaign) => (
              <div
                key={campaign.id}
                className="group rounded-2xl border border-slate-200 bg-surface-card p-5 shadow-sm transition-all hover:-translate-y-1 hover:border-emerald-200 hover:shadow-lg"
              >
                <div className="flex items-center gap-2">
                  <Badge variant="default">{campaign.platform}</Badge>
                  <Badge variant="match">{campaign.category}</Badge>
                </div>
                <p className="mt-3 font-display text-base font-bold text-ink-900">
                  {campaign.title}
                </p>
                <p className="mt-1 text-sm text-slate-500">
                  {campaign.brand_name ?? "Verified Brand"} · {campaign.deliverables_count}{" "}
                  deliverables
                </p>
                <div className="mt-4 flex items-center justify-between">
                  <span className="font-display text-lg font-extrabold text-emerald-700">
                    {formatBdt(campaign.budget_bdt)}
                  </span>
                  <Link href="/register?role=CREATOR">
                    <Button size="sm" variant="secondary">
                      View Brief &amp; Pitch
                    </Button>
                  </Link>
                </div>
              </div>
            ))}
      </div>
    </section>
  );
}

function Testimonials() {
  const { data, isLoading } = usePublicFeaturedReviews(3);
  const items = data?.items ?? [];

  if (!isLoading && items.length === 0) return null;

  return (
    <section className="border-y border-slate-200 bg-white py-20">
      <div className="mx-auto max-w-6xl px-4 text-center sm:px-6">
        <p className="text-xs font-bold uppercase tracking-wide text-emerald-600">
          Verified Collaborations
        </p>
        <h2 className="mt-2 font-display text-2xl font-extrabold text-ink-900 sm:text-3xl">
          What Our Community Says
        </h2>
        <p className="mt-2 text-sm text-slate-500">
          Real reviews, strictly gated behind an accepted deal — no fake screenshots.
        </p>

        <div className="mt-10 grid grid-cols-1 gap-5 text-left md:grid-cols-3">
          {isLoading
            ? Array.from({ length: 3 }).map((_, i) => (
                <div key={i} className="h-44 animate-pulse rounded-2xl bg-slate-100" />
              ))
            : items.map((review, i) => (
                <div
                  key={i}
                  className="flex flex-col rounded-2xl border border-slate-200 bg-surface-card p-6 shadow-sm"
                >
                  <Quote className="h-6 w-6 text-emerald-200" />
                  <p className="mt-3 flex-1 text-sm text-slate-700">&ldquo;{review.comment}&rdquo;</p>
                  <div className="mt-4 flex items-center gap-0.5 text-amber-500">
                    {Array.from({ length: 5 }).map((_, s) => (
                      <Star
                        key={s}
                        className="h-3.5 w-3.5"
                        fill={s < review.stars ? "currentColor" : "none"}
                      />
                    ))}
                  </div>
                  <div className="mt-3 flex items-center gap-2 border-t border-slate-100 pt-3">
                    <div
                      className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold text-white ${
                        review.reviewer_role === "BRAND" ? "bg-ink-800" : "bg-emerald-600"
                      }`}
                    >
                      {review.reviewer_name.charAt(0)}
                    </div>
                    <div>
                      <p className="text-xs font-bold text-ink-900">{review.reviewer_name}</p>
                      <p className="text-[11px] text-slate-400">
                        {review.reviewer_role === "BRAND" ? "Brand" : "Creator"}
                      </p>
                    </div>
                  </div>
                </div>
              ))}
        </div>
      </div>
    </section>
  );
}

export default function HomePage() {
  return (
    <div className="min-h-screen bg-surface-page">
      <SiteNav />

      <section className="relative overflow-hidden">
        <div
          className="absolute inset-0 opacity-[0.4]"
          style={{
            backgroundImage:
              "radial-gradient(circle at 1px 1px, rgba(15,23,42,0.07) 1px, transparent 0)",
            backgroundSize: "28px 28px",
          }}
        />
        <div className="absolute -left-32 top-0 h-96 w-96 rounded-full bg-emerald-200/40 blur-3xl" />
        <div className="absolute -right-32 top-32 h-96 w-96 rounded-full bg-amber-100/40 blur-3xl" />

        <div className="relative mx-auto max-w-6xl px-4 pb-20 pt-14 sm:px-6 sm:pt-20">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-2">
            <div>
              <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1">
                <span className="relative flex h-1.5 w-1.5">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                  <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-500" />
                </span>
                <span className="text-xs font-bold text-emerald-800">
                  Bangladesh&apos;s #1 Brand &amp; Creator Platform
                </span>
              </div>

              <h1 className="mt-5 font-display text-5xl font-extrabold leading-[1.05] tracking-tight text-ink-900 sm:text-6xl">
                Post your brief.
                <br />
                Hire{" "}
                <span className="bg-gradient-to-r from-emerald-600 to-emerald-400 bg-clip-text text-transparent">
                  verified BD creators
                </span>{" "}
                fast.
              </h1>

              <p className="mt-5 max-w-xl text-lg text-slate-600">
                Share references, review matched creator pitches in ৳ BDT, and manage
                collaborations in one place — built for Bangladesh&apos;s creator economy.
              </p>

              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link href="/register?role=BRAND" className="w-full sm:w-auto">
                  <Button
                    size="lg"
                    className="w-full gap-2 shadow-lg shadow-emerald-600/25 sm:w-auto"
                  >
                    Post a Campaign Brief <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <Link href="/register?role=CREATOR" className="w-full sm:w-auto">
                  <Button size="lg" variant="outline" className="w-full bg-white sm:w-auto">
                    Apply as a Creator
                  </Button>
                </Link>
              </div>

              <div className="mt-10 grid grid-cols-3 gap-6 border-t border-slate-200 pt-6">
                <div>
                  <p className="font-display text-2xl font-extrabold text-ink-900">10K–150K</p>
                  <p className="mt-0.5 text-xs text-slate-500">Micro &amp; Mid Creators</p>
                </div>
                <div>
                  <p className="font-display text-2xl font-extrabold text-emerald-600">50/25/25</p>
                  <p className="mt-0.5 text-xs text-slate-500">Transparent Match Score</p>
                </div>
                <div>
                  <p className="font-display text-2xl font-extrabold text-ink-900">৳ BDT</p>
                  <p className="mt-0.5 text-xs text-slate-500">bKash &amp; SSLCommerz</p>
                </div>
              </div>
            </div>

            <HeroVisual />
          </div>
        </div>
      </section>

      <TrustStrip />

      <section className="py-20">
        <div className="mx-auto max-w-6xl px-4 text-center sm:px-6">
          <p className="text-xs font-bold uppercase tracking-wide text-emerald-600">How It Works</p>
          <h2 className="mt-2 font-display text-2xl font-extrabold text-ink-900 sm:text-3xl">
            From brief to published reel in 3 steps.
          </h2>

          <div className="relative mt-10 grid grid-cols-1 gap-6 text-left sm:grid-cols-3">
            {HOW_IT_WORKS.map((item, i) => (
              <div
                key={item.step}
                className="relative rounded-2xl border border-slate-200 bg-surface-card p-6 shadow-sm transition-transform hover:-translate-y-1"
              >
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-500 to-emerald-700 font-display text-sm font-extrabold text-white shadow-md shadow-emerald-600/25">
                  {item.step}
                </span>
                <p className="mt-4 font-display text-base font-bold text-ink-900">{item.title}</p>
                <p className="mt-1 text-sm text-slate-500">{item.description}</p>
                {i < HOW_IT_WORKS.length - 1 ? (
                  <ArrowRight className="absolute -right-4 top-1/2 hidden h-5 w-5 -translate-y-1/2 text-slate-300 sm:block" />
                ) : null}
              </div>
            ))}
          </div>
        </div>
      </section>

      <div id="featured-briefs">
        <FeaturedBriefs />
      </div>

      <Testimonials />

      <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-ink-900 to-slate-900 p-8 sm:p-12">
          <div className="absolute -right-20 -top-20 h-72 w-72 rounded-full bg-emerald-500/10 blur-3xl" />

          <div className="relative flex flex-wrap items-start justify-between gap-6">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-emerald-400">
                Transparent Bangladesh Pricing
              </p>
              <h2 className="mt-2 font-display text-2xl font-extrabold text-white sm:text-3xl">
                100% Free During Launch Trial
              </h2>
              <p className="mt-1 text-sm text-slate-300">
                Zero platform fees during our Bangladesh launch trial.
              </p>
            </div>
            <Link href="/register">
              <Button className="shadow-lg shadow-emerald-600/30">Create Free Account</Button>
            </Link>
          </div>

          <div className="relative mt-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
            {PRICING_TIERS.map((tier) => {
              const Icon = tier.icon;
              return (
                <div
                  key={tier.label}
                  className={`relative rounded-2xl border p-5 transition-transform hover:-translate-y-1 ${
                    tier.tone === "amber"
                      ? "border-amber-500/30 bg-amber-500/5"
                      : tier.popular
                        ? "border-emerald-500/40 bg-emerald-500/10"
                        : "border-white/10 bg-white/5"
                  }`}
                >
                  {tier.popular ? (
                    <span className="absolute -top-3 right-4 rounded-full bg-emerald-500 px-2.5 py-0.5 text-[10px] font-bold text-white">
                      Most Popular
                    </span>
                  ) : null}
                  <Icon
                    className={`h-5 w-5 ${
                      tier.tone === "amber" ? "text-amber-400" : "text-emerald-400"
                    }`}
                  />
                  <p className="mt-2 text-xs font-bold uppercase tracking-wide text-slate-200">
                    {tier.label}
                  </p>
                  <p className="mt-2 font-display text-2xl font-extrabold text-white">
                    {formatBdt(tier.amount)}
                    <span className="ml-1 text-sm font-medium text-slate-400">/30d</span>
                  </p>
                  <p className="mt-1 text-sm text-slate-300">{tier.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white py-10">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-600 font-display text-xs font-extrabold text-white">
                BK
              </div>
              <span className="font-display text-sm font-bold text-ink-900">BrandKotha</span>
            </div>
            <p className="text-xs text-slate-400">
              © 2026 BrandKotha. Built for Bangladesh&apos;s creator economy.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
