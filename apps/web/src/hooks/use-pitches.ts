"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

/** Creator's own pitches. `page_size=50` is enough to count PENDING ones
 * for the nav badge at this product's scale — not a cursor-complete count,
 * a reasonable approximation for a demo-scale dataset. */
export function useMyPitches() {
  const role = useAuthStore((s) => s.user?.role);

  return useQuery({
    queryKey: ["pitches", "me"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/pitches/me", {
        params: { query: { page: 1, page_size: 50 } },
      });
      if (error) throw error;
      return data;
    },
    enabled: role === "CREATOR",
  });
}

export function usePendingPitchCount(): number {
  const { data } = useMyPitches();
  if (!data) return 0;
  return data.items.filter((item) => item.status === "PENDING").length;
}

/** The brand-wide "Incoming Pitches" aggregate, fetched with a large
 * `page_size` for the same reason as `useMyPitches` above — a nav-badge
 * count, not a cursor-complete one. */
export function useIncomingBrandPitches(params: { campaign_id?: string; status?: string } = {}) {
  const role = useAuthStore((s) => s.user?.role);

  return useQuery({
    queryKey: ["pitches", "brand", params.campaign_id, params.status],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/pitches", {
        params: {
          query: {
            page: 1,
            page_size: 50,
            campaign_id: params.campaign_id,
            status: params.status as never,
          },
        },
      });
      if (error) throw error;
      return data;
    },
    enabled: role === "BRAND",
  });
}

export function useIncomingPitchCount(): number {
  const { data } = useIncomingBrandPitches({ status: "PENDING" });
  return data?.total ?? 0;
}
