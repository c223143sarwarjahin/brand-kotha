"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

/** Role-dispatched `GET /profiles/me` — a `CreatorProfileRead` or
 * `BrandProfileRead` depending on the signed-in user's role. Not called
 * for `ADMIN` (no profile row exists for that role). */
export function useProfile() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const role = useAuthStore((s) => s.user?.role);

  return useQuery({
    queryKey: ["profile", "me"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/profiles/me", {});
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated && role !== "ADMIN",
  });
}

export function useBillingPlans() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const role = useAuthStore((s) => s.user?.role);

  return useQuery({
    queryKey: ["billing", "plans"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/billing/plans", {});
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated && role !== "ADMIN",
    staleTime: 60_000,
  });
}
