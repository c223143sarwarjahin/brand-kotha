import createClient, { type Client } from "openapi-fetch";

import type { paths } from "./schema";

export type TypedClient = Client<paths>;

export interface CreateTypedClientOptions {
  baseUrl: string;
  /** Reads the in-memory access token (never persisted — see auth-store.ts). */
  getAuthToken: () => string | null;
  /** Called with the new access token after a silent refresh succeeds. */
  onTokenRefreshed: (accessToken: string) => void;
  /** Called when a silent refresh fails — the caller should log the user out. */
  onRefreshFailed: () => void;
}

function isAuthEndpoint(url: string, suffix: string): boolean {
  return new URL(url).pathname.endsWith(suffix);
}

/**
 * A typed `openapi-fetch` client with a silent-refresh interceptor: a 401
 * triggers one deduplicated `POST /auth/refresh` (cookie-based — the
 * refresh token is httpOnly, never readable from JS), then replays the
 * original request with the new access token.
 *
 * The retry reconstructs the request from a clone taken in `onRequest`,
 * not from the already-responded-to `request` object `onResponse` hands
 * back — that object's body stream was already consumed by the first
 * fetch, and `new Request(request)` on an already-read body throws.
 */
export function createTypedClient(opts: CreateTypedClientOptions): TypedClient {
  const client = createClient<paths>({ baseUrl: opts.baseUrl, credentials: "include" });

  const pristineRequests = new Map<string, Request>();
  let refreshPromise: Promise<string | null> | null = null;

  async function refreshAccessToken(fetchImpl: typeof fetch): Promise<string | null> {
    refreshPromise ??= (async () => {
      try {
        const response = await fetchImpl(
          new Request(`${opts.baseUrl}/api/v1/auth/refresh`, {
            method: "POST",
            credentials: "include",
          }),
        );
        if (!response.ok) return null;
        const data = (await response.json()) as { access_token: string };
        opts.onTokenRefreshed(data.access_token);
        return data.access_token;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
    return refreshPromise;
  }

  client.use({
    onRequest({ request, id }) {
      const token = opts.getAuthToken();
      if (token) {
        request.headers.set("Authorization", `Bearer ${token}`);
      }
      // Taken before the body stream is ever read, so it's always safe
      // to replay later if this exact request comes back 401.
      pristineRequests.set(id, request.clone());
      return request;
    },

    async onResponse({ request, response, id, options }) {
      const pristine = pristineRequests.get(id);
      pristineRequests.delete(id);

      if (response.status !== 401) return undefined;
      if (isAuthEndpoint(request.url, "/auth/refresh")) return undefined;
      if (isAuthEndpoint(request.url, "/auth/login")) return undefined;

      const newToken = await refreshAccessToken(options.fetch);
      if (!newToken) {
        opts.onRefreshFailed();
        return undefined;
      }
      if (!pristine) return undefined;

      const retryRequest = pristine.clone();
      retryRequest.headers.set("Authorization", `Bearer ${newToken}`);
      return options.fetch(retryRequest);
    },

    onError({ id }) {
      pristineRequests.delete(id);
    },
  });

  return client;
}
