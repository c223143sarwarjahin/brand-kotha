"use client";

import * as React from "react";
import { Send } from "lucide-react";
import { toast } from "sonner";

import { apiErrorMessage } from "@/lib/api-error";
import { formatRelativeDate } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";
import { useConversations } from "@/hooks/use-conversations";
import { useConversationMessages, useMarkConversationRead, useSendMessage } from "@/hooks/use-chat";
import { useChatConnectionStatus } from "@/providers/websocket-provider";
import { Avatar } from "@/components/ui/avatar";
import { QueryState } from "@/components/ui/query-state";

export function ChatShell() {
  const { data: conversations, isLoading, isError, error, refetch } = useConversations();
  const [selectedId, setSelectedId] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!selectedId && conversations?.items.length) {
      setSelectedId(conversations.items[0].id);
    }
  }, [conversations, selectedId]);

  const selected = conversations?.items.find((c) => c.id === selectedId) ?? null;

  return (
    <div className="flex h-[calc(100vh-8rem)] overflow-hidden rounded-2xl border border-slate-200 bg-surface-card">
      <div className="w-full max-w-xs shrink-0 overflow-y-auto border-r border-slate-200">
        <QueryState
          isLoading={isLoading}
          isError={isError}
          error={error}
          isEmpty={!conversations?.items.length}
          onRetry={() => refetch()}
          emptyTitle="No conversations yet"
          emptyDescription="Conversations open automatically once a pitch is accepted."
        >
          {conversations?.items.map((conversation) => (
            <button
              key={conversation.id}
              onClick={() => setSelectedId(conversation.id)}
              className={`flex w-full items-start gap-3 border-b border-slate-100 p-4 text-left transition-colors ${
                conversation.id === selectedId ? "bg-emerald-50" : "hover:bg-slate-50"
              }`}
            >
              <Avatar
                name={conversation.counterparty.display_name}
                src={conversation.counterparty.avatar_url}
                size="sm"
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-sm font-semibold text-ink-900">
                    {conversation.counterparty.display_name}
                  </p>
                  {conversation.unread_count > 0 ? (
                    <span className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-emerald-600 px-1 text-[11px] font-bold text-white">
                      {conversation.unread_count}
                    </span>
                  ) : null}
                </div>
                <p className="truncate text-xs text-slate-500">
                  {conversation.last_message_preview ?? "No messages yet"}
                </p>
              </div>
            </button>
          ))}
        </QueryState>
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        {selected ? (
          <ConversationThread key={selected.id} conversationId={selected.id} counterpartyName={selected.counterparty.display_name} />
        ) : (
          <div className="flex flex-1 items-center justify-center text-sm text-slate-400">
            Select a conversation to view messages.
          </div>
        )}
      </div>
    </div>
  );
}

function ConversationThread({
  conversationId,
  counterpartyName,
}: {
  conversationId: string;
  counterpartyName: string;
}) {
  const currentUserId = useAuthStore((s) => s.user?.id);
  const wsStatus = useChatConnectionStatus();
  const { data, isLoading, isError, error, refetch } = useConversationMessages(conversationId);
  const sendMessage = useSendMessage(conversationId);
  const markRead = useMarkConversationRead(conversationId);
  const [draft, setDraft] = React.useState("");
  const bottomRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    markRead.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mark-read once per conversation switch
  }, [conversationId]);

  React.useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [data?.items.length]);

  async function handleSend() {
    const trimmed = draft.trim();
    if (!trimmed) return;
    setDraft("");
    try {
      await sendMessage.mutateAsync({ body: trimmed });
    } catch (err) {
      toast.error(apiErrorMessage(err, "Couldn't send that message."));
      setDraft(trimmed);
    }
  }

  return (
    <>
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
        <p className="font-display text-sm font-bold text-ink-900">{counterpartyName}</p>
        <span
          className={`flex items-center gap-1.5 text-xs font-medium ${wsStatus === "open" ? "text-emerald-600" : "text-slate-400"}`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${wsStatus === "open" ? "bg-emerald-500" : "bg-slate-300"}`}
          />
          {wsStatus === "open" ? "Live WS" : "Connecting…"}
        </span>
      </div>

      <div className="flex-1 overflow-y-auto p-5">
        <QueryState isLoading={isLoading} isError={isError} error={error} onRetry={() => refetch()}>
          <div className="space-y-3">
            {data?.items.map((message) => {
              const isMine = message.sender_id === currentUserId;
              return (
                <div key={message.id} className={`flex ${isMine ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[75%] rounded-2xl px-4 py-2.5 text-sm ${
                      isMine ? "bg-ink-900 text-white" : "bg-slate-100 text-ink-900"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{message.body}</p>
                    <p className={`mt-1 text-[10px] ${isMine ? "text-slate-300" : "text-slate-400"}`}>
                      {formatRelativeDate(message.created_at)}
                    </p>
                  </div>
                </div>
              );
            })}
            <div ref={bottomRef} />
          </div>
        </QueryState>
      </div>

      <div className="flex items-center gap-2 border-t border-slate-200 p-4">
        <textarea
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
          placeholder="Type a message (Shift+Enter for new line)…"
          rows={1}
          className="flex-1 resize-none rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/20"
        />
        <button
          onClick={handleSend}
          disabled={sendMessage.isPending || !draft.trim()}
          className="flex h-11 items-center gap-2 rounded-lg bg-emerald-600 px-4 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          Send
        </button>
      </div>
    </>
  );
}
