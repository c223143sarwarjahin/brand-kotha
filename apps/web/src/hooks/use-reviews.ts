"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

export function useMyReviews() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return useQuery({
    queryKey: ["reviews", "me"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/reviews/me", {
        params: { query: { page: 1, page_size: 50 } },
      });
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated,
  });
}

export function usePitchReviews(pitchId: string | undefined) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return useQuery({
    queryKey: ["pitch-reviews", pitchId],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/pitches/{pitch_id}/reviews", {
        params: { path: { pitch_id: pitchId! } },
      });
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated && !!pitchId,
  });
}

export function useSubmitReview(pitchId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: { stars: number; comment: string }) => {
      const { data, error } = await api.POST("/api/v1/pitches/{pitch_id}/reviews", {
        params: { path: { pitch_id: pitchId } },
        body,
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reviews"] });
      queryClient.invalidateQueries({ queryKey: ["pitch-reviews", pitchId] });
      queryClient.invalidateQueries({ queryKey: ["profile"] });
    },
  });
}
