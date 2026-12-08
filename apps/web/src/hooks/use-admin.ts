"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

function useIsAdmin() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const role = useAuthStore((s) => s.user?.role);
  return isAuthenticated && role === "ADMIN";
}

export function useAdminOverview() {
  const enabled = useIsAdmin();
  return useQuery({
    queryKey: ["admin", "overview"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/admin/overview", {});
      if (error) throw error;
      return data;
    },
    enabled,
  });
}

export function useAdminSettings() {
  const enabled = useIsAdmin();
  return useQuery({
    queryKey: ["admin", "settings"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/admin/settings", {});
      if (error) throw error;
      return data;
    },
    enabled,
  });
}

export function useUpdateAdminSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: {
      charge_enabled?: boolean;
      commission_pct?: number;
      lead_fee_bdt?: number;
      creator_membership_bdt?: number;
      brand_membership_bdt?: number;
      brand_premium_bdt?: number;
      profile_boost_bdt?: number;
      campaign_boost_bdt?: number;
      sponsored_banner_bdt?: number;
      verified_badge_bdt?: number;
    }) => {
      const { data, error } = await api.PATCH("/api/v1/admin/settings", { body });
      if (error) throw error;
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(["admin", "settings"], data);
      queryClient.invalidateQueries({ queryKey: ["billing", "plans"] });
    },
  });
}

export function useAdminPayments(status?: string) {
  const enabled = useIsAdmin();
  return useQuery({
    queryKey: ["admin", "payments", status],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/admin/payments", {
        params: { query: { status: status as never, page: 1, page_size: 50 } },
      });
      if (error) throw error;
      return data;
    },
    enabled,
  });
}

export function useApprovePayment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (paymentId: string) => {
      const { data, error } = await api.POST("/api/v1/admin/payments/{payment_id}/approve", {
        params: { path: { payment_id: paymentId } },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "payments"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "overview"] });
    },
  });
}

export function useRejectPayment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (paymentId: string) => {
      const { data, error } = await api.POST("/api/v1/admin/payments/{payment_id}/reject", {
        params: { path: { payment_id: paymentId } },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "payments"] });
    },
  });
}

export function useAdminUsers(role?: string) {
  const enabled = useIsAdmin();
  return useQuery({
    queryKey: ["admin", "users", role],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/admin/users", {
        params: { query: { role: role as never, page: 1, page_size: 50 } },
      });
      if (error) throw error;
      return data;
    },
    enabled,
  });
}

export function useVerifyUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) => {
      const { data, error } = await api.POST("/api/v1/admin/users/{user_id}/verify", {
        params: { path: { user_id: userId } },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });
}

export function useSuspendUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) => {
      const { data, error } = await api.POST("/api/v1/admin/users/{user_id}/suspend", {
        params: { path: { user_id: userId } },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });
}

export function useReactivateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) => {
      const { data, error } = await api.POST("/api/v1/admin/users/{user_id}/reactivate", {
        params: { path: { user_id: userId } },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });
}
