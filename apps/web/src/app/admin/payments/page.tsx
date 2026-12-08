"use client";

import * as React from "react";
import { toast } from "sonner";

import { apiErrorMessage } from "@/lib/api-error";
import { formatBdt, formatDate } from "@/lib/format";
import { useAdminPayments, useApprovePayment, useRejectPayment } from "@/hooks/use-admin";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { QueryState } from "@/components/ui/query-state";
import { PaymentStatusBadge } from "@/components/shared/status-badge";

const STATUS_OPTIONS = ["ALL", "PENDING", "CONFIRMED", "REJECTED", "REFUNDED"] as const;

export default function AdminPaymentsPage() {
  const [status, setStatus] = React.useState<(typeof STATUS_OPTIONS)[number]>("ALL");
  const { data, isLoading, isError, error, refetch } = useAdminPayments(
    status === "ALL" ? undefined : status,
  );
  const approve = useApprovePayment();
  const reject = useRejectPayment();

  async function handleApprove(id: string) {
    try {
      await approve.mutateAsync(id);
      toast.success("Payment approved and entitlement applied.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't approve this payment."));
    }
  }

  async function handleReject(id: string) {
    try {
      await reject.mutateAsync(id);
      toast.success("Payment rejected.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't reject this payment."));
    }
  }

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-ink-900">
            Payments &amp; Gateway Ledger
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Sandbox gateway confirmations, plus manual trial-mode review for anything still pending.
          </p>
        </div>
        <Select
          value={status}
          onChange={(e) => setStatus(e.target.value as (typeof STATUS_OPTIONS)[number])}
          className="w-44"
        >
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s === "ALL" ? "All Statuses" : s}
            </option>
          ))}
        </Select>
      </div>

      <div className="mt-6">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!data?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No payments yet"
        >
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-surface-card shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">User / Kind</th>
                    <th className="px-4 py-3">Amount</th>
                    <th className="px-4 py-3">Gateway</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data?.items.map((payment) => (
                    <tr key={payment.id}>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-ink-900">{payment.user_email}</p>
                        <p className="text-xs text-slate-400">
                          {(payment.plan_code ?? payment.kind)} · {formatDate(payment.created_at)}
                        </p>
                      </td>
                      <td className="px-4 py-3 font-semibold text-ink-900">
                        {formatBdt(payment.amount_bdt)}
                      </td>
                      <td className="px-4 py-3 text-slate-600">{payment.gateway_provider}</td>
                      <td className="px-4 py-3">
                        <PaymentStatusBadge status={payment.status} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        {payment.status === "PENDING" ? (
                          <div className="flex justify-end gap-2">
                            <Button
                              size="sm"
                              onClick={() => handleApprove(payment.id)}
                              disabled={approve.isPending || reject.isPending}
                            >
                              Approve
                            </Button>
                            <Button
                              size="sm"
                              variant="danger"
                              onClick={() => handleReject(payment.id)}
                              disabled={approve.isPending || reject.isPending}
                            >
                              Reject
                            </Button>
                          </div>
                        ) : (
                          <span className="text-xs text-slate-400">Settled</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </QueryState>
      </div>
    </div>
  );
}
