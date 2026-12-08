"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { useAuthStore } from "@/stores/auth-store";

/** Gates a portal's routes behind a signed-in user of the matching role.
 * Waits for the initial silent-refresh (AppProviders) to settle before
 * redirecting, so a real logged-in visitor never flashes to `/login` on
 * a hard reload just because the access token hasn't been restored yet. */
export function RequireRole({
  role,
  children,
}: {
  role: "CREATOR" | "BRAND" | "ADMIN";
  children: React.ReactNode;
}) {
  const router = useRouter();
  const isHydrating = useAuthStore((s) => s.isHydrating);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const userRole = useAuthStore((s) => s.user?.role);

  React.useEffect(() => {
    if (isHydrating) return;
    if (!isAuthenticated) {
      router.replace("/login");
      return;
    }
    if (userRole !== role) {
      const home: Record<string, string> = {
        CREATOR: "/creator/dashboard",
        BRAND: "/brand/dashboard",
        ADMIN: "/admin/overview",
      };
      router.replace(home[userRole ?? "CREATOR"]);
    }
  }, [isHydrating, isAuthenticated, userRole, role, router]);

  if (isHydrating || !isAuthenticated || userRole !== role) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface-page">
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      </div>
    );
  }

  return <>{children}</>;
}
