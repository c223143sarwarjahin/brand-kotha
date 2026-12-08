"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

export function usePitch(pitchId: string | undefined) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return useQuery({
    queryKey: ["pitch", pitchId],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/pitches/{pitch_id}", {
        params: { path: { pitch_id: pitchId! } },
      });
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated && !!pitchId,
  });
}

export function useCampaignPitches(
  campaignId: string | undefined,
  params: { page?: number; page_size?: number } = {},
) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const { page = 1, page_size = 50 } = params;

  return useQuery({
    queryKey: ["campaign-pitches", campaignId, page, page_size],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/campaigns/{campaign_id}/pitches", {
        params: { path: { campaign_id: campaignId! }, query: { page, page_size } },
      });
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated && !!campaignId,
  });
}

function invalidatePitchQueries(queryClient: ReturnType<typeof useQueryClient>) {
  queryClient.invalidateQueries({ queryKey: ["pitches"] });
  queryClient.invalidateQueries({ queryKey: ["campaign-pitches"] });
  queryClient.invalidateQueries({ queryKey: ["campaigns"] });
  queryClient.invalidateQueries({ queryKey: ["campaign"] });
  queryClient.invalidateQueries({ queryKey: ["pitch"] });
  queryClient.invalidateQueries({ queryKey: ["conversations"] });
}

export function useSubmitPitch(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: { proposed_rate_bdt: number; pitch_message: string; screening_answer?: string }) => {
      const { data, error } = await api.POST("/api/v1/campaigns/{campaign_id}/pitches", {
        params: { path: { campaign_id: campaignId } },
        body,
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => invalidatePitchQueries(queryClient),
  });
}

export function useUpdatePitchStatus(pitchId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (status: "ACCEPTED" | "DECLINED") => {
      const { data, error } = await api.PATCH("/api/v1/pitches/{pitch_id}/status", {
        params: { path: { pitch_id: pitchId } },
        body: { status },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => invalidatePitchQueries(queryClient),
  });
}

export function useWithdrawPitch(pitchId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/api/v1/pitches/{pitch_id}/withdraw", {
        params: { path: { pitch_id: pitchId } },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => invalidatePitchQueries(queryClient),
  });
}

export function useSubmitDeliverable(pitchId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (deliverable_url: string) => {
      const { data, error } = await api.POST("/api/v1/pitches/{pitch_id}/deliverable", {
        params: { path: { pitch_id: pitchId } },
        body: { deliverable_url },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => invalidatePitchQueries(queryClient),
  });
}

export function useApproveDeliverable(pitchId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/api/v1/pitches/{pitch_id}/deliverable/approve", {
        params: { path: { pitch_id: pitchId } },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => invalidatePitchQueries(queryClient),
  });
}
