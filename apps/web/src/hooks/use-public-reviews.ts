"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";

/** Unauthenticated — powers the landing page's testimonials section. */
export function usePublicFeaturedReviews(limit = 3) {
  return useQuery({
    queryKey: ["public", "reviews", "featured", limit],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/reviews/public/featured", {
        params: { query: { limit } },
      });
      if (error) throw error;
      return data;
    },
    staleTime: 60_000,
  });
}
