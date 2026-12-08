"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

export function useConversations() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);

  return useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/conversations", {});
      if (error) throw error;
      return data;
    },
    enabled: isAuthenticated,
    refetchInterval: 30_000,
  });
}

export function useUnreadMessageCount(): number {
  const { data } = useConversations();
  if (!data) return 0;
  return data.items.reduce((sum, item) => sum + item.unread_count, 0);
}
