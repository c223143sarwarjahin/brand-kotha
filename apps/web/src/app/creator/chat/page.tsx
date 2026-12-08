import { ChatShell } from "@/components/chat/chat-shell";

export default function CreatorChatPage() {
  return (
    <div>
      <h1 className="font-display text-2xl font-extrabold text-ink-900">Private 1:1 Messages</h1>
      <p className="mt-1 text-sm text-slate-500">
        Canonical pair threads powered by FastAPI WebSockets + Redis Pub/Sub. Unlocked automatically
        on pitch acceptance.
      </p>
      <div className="mt-6">
        <ChatShell />
      </div>
    </div>
  );
}
