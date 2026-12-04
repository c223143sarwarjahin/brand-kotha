import createClient from "openapi-fetch";
import type { paths } from "./schema";

export type { paths };

export function createTypedClient(baseUrl: string, getAuthToken?: () => string | null) {
  const client = createClient<paths>({ baseUrl });

  client.use({
    onRequest({ request }) {
      const token = getAuthToken?.();
      if (token) {
        request.headers.set("Authorization", `Bearer ${token}`);
      }
      return request;
    },
  });

  return client;
}
