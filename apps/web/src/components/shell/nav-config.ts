import type { LucideIcon } from "lucide-react";
import {
  CreditCard,
  Handshake,
  Inbox,
  LayoutGrid,
  LogOut,
  MessageSquare,
  PlusCircle,
  Search,
  Send,
  Settings,
  Star,
  Users,
  Wallet,
} from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  /** Which `PortalShell` badge key (if any) decorates this item live. */
  badgeKey?: "unreadMessages" | "pendingPitches" | "incomingPitches";
}

export const CREATOR_NAV: NavItem[] = [
  { label: "Dashboard", href: "/creator/dashboard", icon: LayoutGrid },
  { label: "Browse Campaigns", href: "/creator/campaigns", icon: Search },
  { label: "My Pitches & Work", href: "/creator/pitches", icon: Send, badgeKey: "pendingPitches" },
  { label: "1:1 Messages", href: "/creator/chat", icon: MessageSquare, badgeKey: "unreadMessages" },
  { label: "Portfolio & Profile", href: "/creator/profile", icon: Users },
  { label: "My Reviews", href: "/creator/reviews", icon: Star },
  { label: "Plans & Boosts", href: "/creator/billing", icon: Wallet },
];

export const BRAND_NAV: NavItem[] = [
  { label: "Dashboard", href: "/brand/dashboard", icon: LayoutGrid },
  { label: "Post Brief", href: "/brand/campaigns/new", icon: PlusCircle },
  { label: "My Campaigns", href: "/brand/campaigns", icon: Send },
  {
    label: "Incoming Pitches",
    href: "/brand/pitches",
    icon: Inbox,
    badgeKey: "incomingPitches",
  },
  { label: "Collaborations", href: "/brand/collaborations", icon: Handshake },
  { label: "1:1 Messages", href: "/brand/chat", icon: MessageSquare, badgeKey: "unreadMessages" },
  { label: "Reviews", href: "/brand/reviews", icon: Star },
  { label: "Billing & Boosts", href: "/brand/billing", icon: CreditCard },
  { label: "Brand Settings", href: "/brand/settings", icon: Settings },
];

export const ADMIN_NAV: NavItem[] = [
  { label: "Overview", href: "/admin/overview", icon: LayoutGrid },
  { label: "Platform Settings", href: "/admin/settings", icon: Settings },
  { label: "Payments Ledger", href: "/admin/payments", icon: Wallet },
  { label: "Users", href: "/admin/users", icon: Users },
];

export const LOGOUT_ITEM = { label: "Sign Out", icon: LogOut };
