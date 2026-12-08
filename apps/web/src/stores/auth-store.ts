import { create } from "zustand";

import type { components } from "@brandkotha/api-client";

export type AuthUser = components["schemas"]["UserRead"];

interface AuthState {
  /** In-memory only — never persisted to localStorage/sessionStorage. The
   * refresh token (httpOnly cookie) is what survives a reload; on mount,
   * AppProviders silently exchanges it for a fresh access token here. */
  token: string | null;
  user: AuthUser | null;
  /** True until the initial silent-refresh attempt (or its failure) completes. */
  isHydrating: boolean;
  isAuthenticated: boolean;
  setAuth: (token: string, user: AuthUser) => void;
  setToken: (token: string) => void;
  setHydrated: () => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  token: null,
  user: null,
  isHydrating: true,
  isAuthenticated: false,
  setAuth: (token, user) => set({ token, user, isAuthenticated: true, isHydrating: false }),
  setToken: (token) => set({ token, isAuthenticated: true }),
  setHydrated: () => set({ isHydrating: false }),
  logout: () => set({ token: null, user: null, isAuthenticated: false, isHydrating: false }),
}));
