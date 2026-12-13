"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowUp,
  GitFork,
  Moon,
  Square,
  Sun,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useTheme } from "@/lib/theme";
import type {
  ChatArtifact,
  ChatDetailOut,
  ChatSseEvent,
  CitationOut,
  MessageOut,
  ToolCallOut,
} from "@/lib/types";
import { BrandMark, Button, Skeleton, useToast } from "@/components/ui";
import { ArtifactCanvas, MessageItem } from "@/components/chat";

export default function SharedThreadPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug || "";
  const router = useRouter();
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const toast = useToast();

  const [chat, setChat] = useState<ChatDetailOut | null>(null);
  const [messages, setMessages] = useState<MessageOut[]>([]);
  const [artifacts, setArtifacts] = useState<ChatArtifact[]>([]);
  const [activeArtifact, setActiveArtifact] = useState<ChatArtifact | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ status: number; detail: string } | null>(
    null
  );
  const [forking, setForking] = useState(false);

  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamStage, setStreamStage] = useState<string | null>(null);
  const [streamingAssistant, setStreamingAssistant] = useState<{
    content: string;
    toolCalls: ToolCallOut[];
    citations: CitationOut[];
    thought: string;
  } | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const loadShared = useCallback(async () => {
    if (!slug) return;
    setLoading(true);
    setError(null);
    try {
      const detail = await api.chats.getShared(slug);
      setChat(detail);
      setMessages(detail.messages || []);
      try {
        const artRes = await api.chats.listArtifacts(detail.id);
        setArtifacts(artRes.items || []);
      } catch {
        const inlineArts = (detail.messages || []).flatMap(
          (m) => m.artifacts || []
        );
        setArtifacts(inlineArts);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ status: err.status, detail: err.detail });
      } else {
        setError({
          status: 500,
          detail: "Could not load this shared chat.",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [slug]);

  useEffect(() => {
    void loadShared();
  }, [loadShared]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, streamingAssistant?.content]);

  const handleFork = async () => {
    if (!user) {
      router.push(`/login?next=${encodeURIComponent(`/shared/${slug}`)}`);
      return;
    }
    setForking(true);
    try {
      const forked = await api.chats.forkShared(slug);
      toast.success("Copied to your workspace", forked.title);
      router.push(`/chat/${forked.id}`);
    } catch (err) {
      toast.error(
        "Could not fork chat",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setForking(false);
    }
  };

  const handleCollabSend = async () => {
    const text = input.trim();
    if (!text || !chat || !chat.can_edit || isStreaming) return;

    setInput("");
    setIsStreaming(true);
    setStreamStage("Thinking...");

    const controller = new AbortController();
    abortRef.current = controller;

    const tempId = `temp-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      {
        id: tempId,
        chat_id: chat.id,
        sender_id: user?.id || null,
        sender_name: user?.full_name || "You",
        role: "user",
        content: text,
        tool_calls: [],
        citations: [],
        created_at: new Date().toISOString(),
      },
    ]);
    setStreamingAssistant({
      content: "",
      toolCalls: [],
      citations: [],
      thought: "",
    });

    let finalized = false;

    await api.chats.stream(
      chat.id,
      {
        content: text,
        model: chat.model,
        active_skill_ids: chat.active_skill_ids,
        active_mcp_ids: chat.active_mcp_ids,
        use_kb_grounding: true,
      },
      {
        onEvent: (evt: ChatSseEvent) => {
          switch (evt.event) {
            case "user_message":
              setMessages((prev) =>
                prev.map((m) => (m.id === tempId ? evt.data.message : m))
              );
              break;
            case "status":
              setStreamStage(evt.data.label);
              break;
            case "citations":
              setStreamingAssistant((prev) =>
                prev ? { ...prev, citations: evt.data.citations || [] } : prev
              );
              break;
            case "tool_call":
            case "tool_start":
              setStreamingAssistant((prev) =>
                prev
                  ? {
                      ...prev,
                      toolCalls: [
                        ...prev.toolCalls,
                        {
                          id: evt.data.id || `tc-${Date.now()}`,
                          name: evt.data.name,
                          source: evt.data.source || "builtin",
                          args: evt.data.args || {},
                          status: "running",
                        },
                      ],
                    }
                  : prev
              );
              break;
            case "tool_result":
              setStreamingAssistant((prev) =>
                prev
                  ? {
                      ...prev,
                      toolCalls: prev.toolCalls.map((tc) =>
                        tc.id === evt.data.id
                          ? {
                              ...tc,
                              result: evt.data.result,
                              duration_ms: evt.data.duration_ms,
                              status: evt.data.status || "ok",
                            }
                          : tc
                      ),
                    }
                  : prev
              );
              break;
            case "artifact_created":
              setArtifacts((prev) => [
                ...prev.filter((a) => a.id !== evt.data.id),
                evt.data,
              ]);
              setActiveArtifact(evt.data);
              break;
            case "thought":
              setStreamingAssistant((prev) =>
                prev
                  ? { ...prev, thought: `${prev.thought}${evt.data.delta}` }
                  : prev
              );
              break;
            case "token":
              setStreamStage(null);
              setStreamingAssistant((prev) =>
                prev
                  ? { ...prev, content: `${prev.content}${evt.data.delta}` }
                  : prev
              );
              break;
            case "done":
              finalized = true;
              setMessages((prev) => [...prev, evt.data.message]);
              setStreamingAssistant(null);
              setIsStreaming(false);
              setStreamStage(null);
              break;
            case "error":
              toast.error("Stream error", evt.data.message);
              setStreamingAssistant(null);
              setIsStreaming(false);
              setStreamStage(null);
              break;
            default:
              break;
          }
        },
        onError: (err) => {
          toast.error("Stream error", err.message);
          setStreamingAssistant(null);
          setIsStreaming(false);
          setStreamStage(null);
        },
        onClose: () => {
          setIsStreaming(false);
          setStreamStage(null);
          if (!finalized) {
            setStreamingAssistant(null);
          }
        },
      },
      controller.signal
    );
  };

  const modeLabel = chat
    ? chat.can_edit
      ? "Collaborative"
      : "Read-only"
    : "";

  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-canvas)] text-[var(--ink-primary)]">
      {/* Single Clean Header */}
      <header className="sticky top-0 z-20 flex h-13 items-center justify-between gap-3 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-4 sm:px-6">
        <div className="flex items-center gap-2.5 min-w-0">
          <Link
            href={user ? "/chat" : "/login"}
            className="flex items-center gap-2 shrink-0"
          >
            <BrandMark size="sm" />
            <span className="text-[14px] font-semibold tracking-[-0.02em]">
              Googly
            </span>
          </Link>
          <span className="text-[var(--border-strong)]">/</span>
          <span className="truncate text-[13.5px] font-medium text-[var(--ink-primary)]">
            {chat?.title || "Shared chat"}
          </span>
          {chat && (
            <span className="hidden sm:inline text-[12px] text-[var(--ink-muted)] truncate">
              · {chat.owner_name || "Organizer"} · {modeLabel}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4" />
            ) : (
              <Moon className="h-4 w-4" />
            )}
          </button>

          {chat && (
            <Button
              variant="primary"
              size="sm"
              loading={forking}
              onClick={handleFork}
            >
              <GitFork className="h-3.5 w-3.5" />
              Fork
            </Button>
          )}
        </div>
      </header>

      {/* Body + Split-Pane Artifact Canvas */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        <main className="flex-1 overflow-y-auto">
          {loading ? (
            <div className="mx-auto max-w-3xl space-y-5 px-4 py-10">
              <Skeleton className="h-10 w-1/2 ml-auto" />
              <Skeleton className="h-36 w-full" />
              <Skeleton className="h-10 w-2/3 ml-auto" />
            </div>
          ) : error ? (
            <div className="mx-auto max-w-[400px] px-4 py-20 text-center">
              <AlertCircle className="mx-auto mb-3 h-6 w-6 text-[var(--status-danger)]" />
              <h1 className="text-[18px] font-semibold">
                {error.status === 401
                  ? "Sign in to view this chat"
                  : "Shared chat unavailable"}
              </h1>
              <p className="mt-1.5 text-[13px] text-[var(--ink-secondary)]">
                {error.detail}
              </p>
              <div className="mt-5 flex justify-center">
                {error.status === 401 ? (
                  <Link
                    href={`/login?next=${encodeURIComponent(`/shared/${slug}`)}`}
                  >
                    <Button variant="primary">Sign in</Button>
                  </Link>
                ) : (
                  <Link href={user ? "/chat" : "/login"}>
                    <Button variant="outline">Back to Googly</Button>
                  </Link>
                )}
              </div>
            </div>
          ) : chat ? (
            <div className="mx-auto max-w-3xl space-y-7 px-4 py-8">
              {messages.map((msg) => (
                <MessageItem
                  key={msg.id}
                  message={msg}
                  modelLabel={chat.model}
                  showSenderName
                  readOnlyActions={!user}
                  onOpenArtifact={(art) => setActiveArtifact(art)}
                />
              ))}

              {streamingAssistant && (
                <MessageItem
                  message={{
                    id: "shared-streaming",
                    chat_id: chat.id,
                    sender_id: null,
                    role: "assistant",
                    content: streamingAssistant.content,
                    tool_calls: streamingAssistant.toolCalls,
                    citations: streamingAssistant.citations,
                    created_at: new Date().toISOString(),
                  }}
                  modelLabel={chat.model}
                  isStreaming={isStreaming}
                  streamingStageLabel={streamStage}
                  thoughtText={streamingAssistant.thought || null}
                  readOnlyActions
                />
              )}
              <div ref={endRef} />
            </div>
          ) : null}
        </main>
        <ArtifactCanvas
          artifact={activeArtifact}
          artifacts={artifacts}
          onSelectArtifact={(art) => setActiveArtifact(art)}
          onClose={() => setActiveArtifact(null)}
        />
      </div>

      {/* Bottom Collaborative Composer */}
      {chat && chat.can_edit && (
        <div className="sticky bottom-0 bg-[var(--bg-canvas)] px-4 py-3">
          <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-[14px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-2 focus-within:border-[var(--border-strong)] transition-colors">
            <textarea
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void handleCollabSend();
                }
              }}
              placeholder="Reply in thread..."
              className="flex-1 resize-none bg-transparent py-1.5 text-[14px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:outline-none focus:shadow-none"
            />
            {isStreaming ? (
              <button
                type="button"
                onClick={() => abortRef.current?.abort()}
                aria-label="Stop"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--bg-hover)] text-[var(--ink-primary)] hover:bg-[var(--bg-active)] cursor-pointer"
              >
                <Square className="h-3 w-3 fill-current" />
              </button>
            ) : (
              <button
                type="button"
                disabled={!input.trim()}
                onClick={() => void handleCollabSend()}
                aria-label="Send"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--btn-primary-bg)] text-[var(--btn-primary-ink)] hover:bg-[var(--btn-primary-hover)] disabled:opacity-35 cursor-pointer transition-colors"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
