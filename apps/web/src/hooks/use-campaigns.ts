"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { components } from "@brandkotha/api-client";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

type CampaignCreate = components["schemas"]["CampaignCreate"];
type CampaignUpdate = components["schemas"]["CampaignUpdate"];

export interface CampaignFeedParams {
  page?: number;
  page_size?: number;
  search?: string;
  niche?: string;
  platform?: string;
  sort?: "match_score" | "budget_desc" | "newest";
}

export function useCampaigns(params: CampaignFeedParams = {}) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const { page = 1, page_size = 20, search, niche, platform, sort = "match_score" } = params;

  return useQuery({
    queryKey: ["campaigns", page, page_size, search, niche, platform, sort],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/campaigns", {
        params: { query: { page, page_size, search, niche, platform, sort } },
      });
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated,
  });
}

export function useCampaign(campaignId: string | undefined) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);

  return useQuery({
    queryKey: ["campaign", campaignId],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/campaigns/{campaign_id}", {
        params: { path: { campaign_id: campaignId! } },
      });
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated && !!campaignId,
  });
}

export function useCreateCampaign() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: CampaignCreate) => {
      const { data, error } = await api.POST("/api/v1/campaigns", { body });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });
}

export function useUpdateCampaign(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: CampaignUpdate) => {
      const { data, error } = await api.PUT("/api/v1/campaigns/{campaign_id}", {
        params: { path: { campaign_id: campaignId } },
        body,
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["campaigns"] });
      queryClient.invalidateQueries({ queryKey: ["campaign", campaignId] });
    },
  });
}
