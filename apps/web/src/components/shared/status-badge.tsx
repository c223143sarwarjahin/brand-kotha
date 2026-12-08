import { Badge, type BadgeProps } from "@/components/ui/badge";

const APPLICATION_VARIANT: Record<string, BadgeProps["variant"]> = {
  PENDING: "default",
  ACCEPTED: "success",
  DECLINED: "error",
  WITHDRAWN: "default",
};

const DELIVERABLE_VARIANT: Record<string, BadgeProps["variant"]> = {
  IN_PROGRESS: "default",
  SUBMITTED: "match",
  REVISION_REQUESTED: "warning",
  APPROVED: "success",
};

const CAMPAIGN_VARIANT: Record<string, BadgeProps["variant"]> = {
  OPEN: "success",
  PAUSED: "warning",
  CLOSED: "default",
  COMPLETED: "dark",
};

const PAYMENT_VARIANT: Record<string, BadgeProps["variant"]> = {
  PENDING: "warning",
  CONFIRMED: "success",
  REJECTED: "error",
  REFUNDED: "default",
};

export function ApplicationStatusBadge({ status }: { status: string }) {
  return <Badge variant={APPLICATION_VARIANT[status] ?? "default"}>{status}</Badge>;
}

export function DeliverableStatusBadge({ status }: { status: string }) {
  return <Badge variant={DELIVERABLE_VARIANT[status] ?? "default"}>{status.replace("_", " ")}</Badge>;
}

export function CampaignStatusBadge({ status }: { status: string }) {
  return <Badge variant={CAMPAIGN_VARIANT[status] ?? "default"}>{status}</Badge>;
}

export function PaymentStatusBadge({ status }: { status: string }) {
  return <Badge variant={PAYMENT_VARIANT[status] ?? "default"}>{status}</Badge>;
}
