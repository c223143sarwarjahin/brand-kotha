"use client";

import * as React from "react";
import { BadgeCheck } from "lucide-react";
import { toast } from "sonner";

import { apiErrorMessage } from "@/lib/api-error";
import { formatDate } from "@/lib/format";
import { useAdminUsers, useReactivateUser, useSuspendUser, useVerifyUser } from "@/hooks/use-admin";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { QueryState } from "@/components/ui/query-state";

const ROLE_OPTIONS = ["ALL", "CREATOR", "BRAND", "ADMIN"] as const;

const STATUS_VARIANT: Record<string, "success" | "warning" | "error"> = {
  ACTIVE: "success",
  PENDING_VERIFICATION: "warning",
  SUSPENDED: "error",
};

export default function AdminUsersPage() {
  const [role, setRole] = React.useState<(typeof ROLE_OPTIONS)[number]>("ALL");
  const { data, isLoading, isError, error, refetch } = useAdminUsers(role === "ALL" ? undefined : role);
  const verify = useVerifyUser();
  const suspend = useSuspendUser();
  const reactivate = useReactivateUser();

  const busy = verify.isPending || suspend.isPending || reactivate.isPending;

  async function handleVerify(id: string) {
    try {
      await verify.mutateAsync(id);
      toast.success("Verified badge granted.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't verify this user."));
    }
  }

  async function handleSuspend(id: string) {
    try {
      await suspend.mutateAsync(id);
      toast.success("User suspended — all sessions revoked immediately.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't suspend this user."));
    }
  }

  async function handleReactivate(id: string) {
    try {
      await reactivate.mutateAsync(id);
      toast.success("User reactivated.");
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't reactivate this user."));
    }
  }

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-ink-900">
            Users &amp; Verification Queue
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Grant verified badges and suspend abusive accounts with instant session revocation.
          </p>
        </div>
        <Select
          value={role}
          onChange={(e) => setRole(e.target.value as (typeof ROLE_OPTIONS)[number])}
          className="w-40"
        >
          {ROLE_OPTIONS.map((r) => (
            <option key={r} value={r}>
              {r === "ALL" ? "All Roles" : r}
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
          emptyTitle="No users found"
        >
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-surface-card shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Account</th>
                    <th className="px-4 py-3">Role</th>
                    <th className="px-4 py-3">Joined</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Controls</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data?.items.map((u) => (
                    <tr key={u.id}>
                      <td className="px-4 py-3">
                        <p className="flex items-center gap-1.5 font-semibold text-ink-900">
                          {u.display_name ?? u.email}
                          {u.is_verified ? (
                            <BadgeCheck className="h-4 w-4 text-emerald-600" aria-label="Verified" />
                          ) : null}
                        </p>
                        <p className="text-xs text-slate-400">{u.email}</p>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{u.role}</td>
                      <td className="px-4 py-3 text-slate-600">{formatDate(u.created_at)}</td>
                      <td className="px-4 py-3">
                        <Badge variant={STATUS_VARIANT[u.status] ?? "default"}>
                          {u.status.replace("_", " ")}
                        </Badge>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-2">
                          {u.status === "SUSPENDED" ? (
                            <Button size="sm" onClick={() => handleReactivate(u.id)} disabled={busy}>
                              Reactivate
                            </Button>
                          ) : (
                            <>
                              {!u.is_verified ? (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => handleVerify(u.id)}
                                  disabled={busy}
                                >
                                  Grant Verified
                                </Button>
                              ) : null}
                              <Button
                                size="sm"
                                variant="danger"
                                onClick={() => handleSuspend(u.id)}
                                disabled={busy}
                              >
                                Suspend
                              </Button>
                            </>
                          )}
                        </div>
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
