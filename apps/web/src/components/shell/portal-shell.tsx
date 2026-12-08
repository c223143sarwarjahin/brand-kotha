"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Menu } from "lucide-react";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import { useBillingPlans, useProfile } from "@/hooks/use-profile";
import { useUnreadMessageCount } from "@/hooks/use-conversations";
import { useIncomingPitchCount, usePendingPitchCount } from "@/hooks/use-pitches";
import { Avatar } from "@/components/ui/avatar";
import { ADMIN_NAV, BRAND_NAV, CREATOR_NAV, LOGOUT_ITEM, type NavItem } from "@/components/shell/nav-config";

type PortalRole = "creator" | "brand" | "admin";

function useBadgeValue(key: NavItem["badgeKey"]): number {
  const unread = useUnreadMessageCount();
  const pendingPitches = usePendingPitchCount();
  const incomingPitches = useIncomingPitchCount();
  if (key === "unreadMessages") return unread;
  if (key === "pendingPitches") return pendingPitches;
  if (key === "incomingPitches") return incomingPitches;
  return 0;
}

function NavLink({ item, onNavigate }: { item: NavItem; onNavigate?: () => void }) {
  const pathname = usePathname();
  const isActive = pathname === item.href || pathname.startsWith(`${item.href}/`);
  const badgeValue = useBadgeValue(item.badgeKey);
  const Icon = item.icon;

  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      className={`flex items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
        isActive
          ? "bg-emerald-50 text-emerald-700"
          : "text-ink-700 hover:bg-slate-100 hover:text-ink-900"
      }`}
    >
      <span className="flex items-center gap-3">
        <Icon className="h-[18px] w-[18px]" />
        {item.label}
      </span>
      {badgeValue > 0 ? (
        <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-emerald-600 px-1 text-[11px] font-bold text-white">
          {badgeValue}
        </span>
      ) : null}
    </Link>
  );
}

function PaywallBanner({ role }: { role: PortalRole }) {
  const { data: plans } = useBillingPlans();
  const { data: profile } = useProfile();

  if (!plans) return null;

  if (!plans.charge_enabled) {
    return (
      <div className="flex items-center justify-between bg-emerald-50 px-4 py-2 text-xs font-medium text-emerald-800 sm:px-6">
        <span>
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-emerald-600 align-middle" />{" "}
          Bangladesh Launch Trial Active: 0% platform fees while <code>charge_enabled = false</code>.
        </span>
      </div>
    );
  }

  const membershipExpiresAt =
    profile && "membership_expires_at" in profile ? profile.membership_expires_at : null;
  const isActive = membershipExpiresAt ? new Date(membershipExpiresAt) > new Date() : false;

  if (isActive) return null;

  const billingHref = role === "brand" ? "/brand/billing" : "/creator/billing";

  return (
    <div className="flex items-center justify-between bg-amber-50 px-4 py-2 text-xs font-medium text-amber-900 sm:px-6">
      <span>Membership required to unlock full access to BrandKotha.</span>
      <Link href={billingHref} className="font-bold text-amber-900 underline underline-offset-2">
        View plans →
      </Link>
    </div>
  );
}

const NAV_BY_ROLE: Record<PortalRole, NavItem[]> = {
  creator: CREATOR_NAV,
  brand: BRAND_NAV,
  admin: ADMIN_NAV,
};

export interface PortalShellProps {
  role: PortalRole;
  children: React.ReactNode;
}

export function PortalShell({ role, children }: PortalShellProps) {
  const router = useRouter();
  const navItems = NAV_BY_ROLE[role];
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const [mobileOpen, setMobileOpen] = React.useState(false);

  async function handleLogout() {
    await api.POST("/api/v1/auth/logout", {});
    logout();
    router.push("/login");
  }

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2 px-4 py-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 font-display text-sm font-extrabold text-white">
          BK
        </div>
        <span className="font-display text-base font-extrabold tracking-tight text-ink-900">
          BrandKotha
        </span>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3">
        {navItems.map((item) => (
          <NavLink key={item.href} item={item} onNavigate={() => setMobileOpen(false)} />
        ))}
      </nav>

      <div className="border-t border-slate-200 p-3">
        <div className="mb-2 flex items-center gap-2 px-1">
          <Avatar name={user?.email ?? "?"} size="sm" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-ink-900">{user?.email}</p>
            <p className="text-xs capitalize text-slate-500">{role} account</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-ink-700 hover:bg-slate-100"
        >
          <LOGOUT_ITEM.icon className="h-[18px] w-[18px]" />
          {LOGOUT_ITEM.label}
        </button>
        <Link
          href="/"
          className="mt-1 flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-slate-500 hover:bg-slate-100"
        >
          Exit to Public Site
        </Link>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-surface-page">
      <div className="flex">
        <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-slate-200 bg-white md:block">
          {sidebar}
        </aside>

        {mobileOpen ? (
          <div className="fixed inset-0 z-40 md:hidden">
            <div
              className="absolute inset-0 bg-black/30"
              onClick={() => setMobileOpen(false)}
              aria-hidden
            />
            <aside className="absolute inset-y-0 left-0 w-72 bg-white shadow-xl">{sidebar}</aside>
          </div>
        ) : null}

        <div className="flex min-h-screen flex-1 flex-col md:ml-64">
          <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 md:hidden">
            <button
              onClick={() => setMobileOpen(true)}
              className="flex h-9 w-9 items-center justify-center rounded-lg text-ink-700 hover:bg-slate-100"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="font-display text-sm font-bold text-ink-900">BrandKotha</span>
          </header>

          {role !== "admin" ? <PaywallBanner role={role} /> : null}

          <main className="flex-1 p-4 sm:p-6">{children}</main>
        </div>
      </div>
    </div>
  );
}
