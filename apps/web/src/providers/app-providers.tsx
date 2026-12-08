"use client";

import * as React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";

import { api } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import { WebSocketProvider } from "@/providers/websocket-provider";

function useSilentAuthRehydration() {
  const setAuth = useAuthStore((s) => s.setAuth);
  const setHydrated = useAuthStore((s) => s.setHydrated);

  React.useEffect(() => {
    let cancelled = false;

    (async () => {
      // The refresh token lives only in an httpOnly cookie — this is the
      // one request that proves a returning visitor is still signed in,
      // without ever storing the access token across reloads.
      const { data } = await api.POST("/api/v1/auth/refresh", {});
      if (!cancelled && data) {
        setAuth(data.access_token, data.user);
      }
      if (!cancelled && !data) {
        setHydrated();
      }
    })();

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once on mount only
  }, []);
}

function AuthRehydrator({ children }: { children: React.ReactNode }) {
  useSilentAuthRehydration();
  return <>{children}</>;
}

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [queryClient] = React.useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: 1, staleTime: 30_000, refetchOnWindowFocus: false },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AuthRehydrator>
        <WebSocketProvider>{children}</WebSocketProvider>
      </AuthRehydrator>
      <Toaster position="top-right" richColors closeButton />
    </QueryClientProvider>
  );
}
