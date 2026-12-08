"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

export function useBillingHistory() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return useQuery({
    queryKey: ["billing", "history"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/billing/history", {
        params: { query: { page: 1, page_size: 50 } },
      });
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated,
  });
}

/** A fresh idempotency key per checkout attempt — not per render — so a
 * retried mutation (e.g. after a network blip) replays the same intent
 * instead of minting a brand-new payment every click. */
export function useCheckout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: { plan_code: string; target_campaign_id?: string }) => {
      const { data, error } = await api.POST("/api/v1/billing/checkout", {
        body,
        headers: { "Idempotency-Key": crypto.randomUUID() },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["billing"] });
    },
  });
}
