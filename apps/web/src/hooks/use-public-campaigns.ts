"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";

/** Unauthenticated — powers the landing page's featured-briefs section. */
export function usePublicFeaturedCampaigns(limit = 2) {
  return useQuery({
    queryKey: ["public", "campaigns", "featured", limit],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/campaigns/public/featured", {
        params: { query: { limit } },
      });
      if (error) throw error;
      return data;
    },
    staleTime: 60_000,
  });
}
