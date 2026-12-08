"use client";

import * as React from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { api, API_BASE_URL } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

interface ChatMessageEvent {
  type: "message";
  data: {
    id: string;
    conversation_id: string;
    sender_id: string;
    body: string;
    attachment_url: string | null;
    read_at: string | null;
    created_at: string;
  };
}
interface ChatErrorEvent {
  type: "error";
  detail: string;
}
type ChatEvent = ChatMessageEvent | ChatErrorEvent | { type: "pong" };

type ConnectionStatus = "idle" | "connecting" | "open" | "closed";

const WebSocketContext = React.createContext<{ status: ConnectionStatus }>({ status: "idle" });

export function useChatConnectionStatus() {
  return React.useContext(WebSocketContext).status;
}

const MAX_BACKOFF_MS = 30_000;
const INITIAL_BACKOFF_MS = 1_000;

/** Keeps exactly one live `WS /ws/chat` connection open while the user is
 * authenticated, re-issuing a fresh 30s ticket on every (re)connect and
 * backing off on failure — generous enough to ride out a cold-started
 * free-tier API instance (ADR 009) rather than a tight retry loop. */
export function WebSocketProvider({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token);
  const queryClient = useQueryClient();
  const [status, setStatus] = React.useState<ConnectionStatus>("idle");

  const socketRef = React.useRef<WebSocket | null>(null);
  const backoffRef = React.useRef(INITIAL_BACKOFF_MS);
  const reconnectTimerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const stoppedRef = React.useRef(false);

  React.useEffect(() => {
    stoppedRef.current = !token;
    if (!token) {
      socketRef.current?.close();
      setStatus("idle");
      return;
    }

    stoppedRef.current = false;

    async function connect() {
      if (stoppedRef.current) return;
      setStatus("connecting");

      const { data: ticketData, error } = await api.POST("/api/v1/chat/ws-ticket", {});
      if (stoppedRef.current) return;
      if (error || !ticketData) {
        scheduleReconnect();
        return;
      }

      const wsBase = API_BASE_URL.replace(/^http/, "ws");
      const socket = new WebSocket(`${wsBase}/api/v1/ws/chat?ticket=${ticketData.ticket}`);
      socketRef.current = socket;

      socket.onopen = () => {
        backoffRef.current = INITIAL_BACKOFF_MS;
        setStatus("open");
      };

      socket.onmessage = (event) => {
        let parsed: ChatEvent;
        try {
          parsed = JSON.parse(event.data);
        } catch {
          return;
        }

        if (parsed.type === "message") {
          queryClient.invalidateQueries({ queryKey: ["conversations"] });
          queryClient.invalidateQueries({
            queryKey: ["conversation-messages", parsed.data.conversation_id],
          });
        } else if (parsed.type === "error") {
          toast.error(parsed.detail);
        }
      };

      socket.onclose = () => {
        setStatus("closed");
        if (!stoppedRef.current) scheduleReconnect();
      };

      socket.onerror = () => {
        socket.close();
      };
    }

    function scheduleReconnect() {
      if (stoppedRef.current) return;
      reconnectTimerRef.current = setTimeout(() => {
        backoffRef.current = Math.min(backoffRef.current * 2, MAX_BACKOFF_MS);
        connect();
      }, backoffRef.current);
    }

    connect();

    return () => {
      stoppedRef.current = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      socketRef.current?.close();
    };
  }, [token, queryClient]);

  return (
    <WebSocketContext.Provider value={{ status }}>{children}</WebSocketContext.Provider>
  );
}
