"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { api, ApiError } from "@/lib/api";
import type {
  AllowedGeminiModel,
  ChatArtifact,
  ChatAsset,
  ChatSseEvent,
  CitationOut,
  MessageOut,
  ToolCallOut,
} from "@/lib/types";

export interface StreamingAssistantSnapshot {
  content: string;
  toolCalls: ToolCallOut[];
  citations: CitationOut[];
  thought: string;
  generatedAssets: ChatAsset[];
  artifacts: ChatArtifact[];
}

export interface ChatStreamState {
  chatId: string;
  isStreaming: boolean;
  stage: string | null;
  error: { message: string; code?: string } | null;
  optimisticUserMessage: MessageOut | null;
  persistedUserMessage: MessageOut | null;
  assistant: StreamingAssistantSnapshot | null;
  completedMessage: MessageOut | null;
  completedTitle: string | null;
  partialMessage: MessageOut | null;
  updatedAt: number;
}

export interface StartChatStreamOpts {
  model: AllowedGeminiModel;
  skillIds: string[];
  mcpIds: string[];
  kbGrounding: boolean;
  attachedAssets?: ChatAsset[];
}

export interface StreamSenderMeta {
  id: string | null;
  fullName: string;
}

export function normalizeArtifact(raw: ChatArtifact): ChatArtifact {
  const id = raw.id || raw.artifact_id || `art-${Date.now()}`;
  return {
    ...raw,
    id,
    width: Number(raw.width) || 1080,
    height: Number(raw.height) || 1080,
    version: Number(raw.version) || 1,
    asset_ids: Array.isArray(raw.asset_ids) ? raw.asset_ids : [],
  };
}

export function upsertArtifact(
  list: ChatArtifact[],
  incoming: ChatArtifact
): ChatArtifact[] {
  const norm = normalizeArtifact(incoming);
  const exists = list.some((a) => a.id === norm.id);
  const next = exists
    ? list.map((a) => (a.id === norm.id ? norm : a))
    : [...list, norm];
  return next.sort(
    (a, b) =>
      (a.version || 0) - (b.version || 0) ||
      a.created_at.localeCompare(b.created_at)
  );
}

export function upsertAsset(
  list: ChatAsset[],
  incoming: ChatAsset
): ChatAsset[] {
  const filtered = list.filter((a) => a.id !== incoming.id);
  return [incoming, ...filtered];
}

function getToolStageLabel(toolName: string): string {
  switch (toolName) {
    case "search_knowledge_base":
    case "get_kb_document":
      return "Searching Knowledge Base...";
    case "search_memories":
      return "Checking memory...";
    case "save_user_memory":
    case "save_global_memory":
    case "update_memory":
    case "delete_memory":
      return "Updating memory...";
    case "generate_image":
      return "Generating image...";
    case "render_html_artifact":
      return "Rendering artifact...";
    default:
      return `Running ${toolName}...`;
  }
}

interface ChatStreamContextValue {
  streamsByChatId: Record<string, ChatStreamState>;
  activeChatIds: Set<string>;
  completionSeq: number;
  startStream: (
    targetChatId: string,
    content: string,
    opts: StartChatStreamOpts,
    senderMeta?: StreamSenderMeta
  ) => Promise<void>;
  stopStream: (targetChatId: string) => void;
  acknowledgeCompleted: (targetChatId: string) => void;
}

const ChatStreamContext = createContext<ChatStreamContextValue | null>(null);

export function useChatStreams(): ChatStreamContextValue {
  const ctx = useContext(ChatStreamContext);
  if (!ctx) {
    throw new Error("useChatStreams must be used within ChatStreamProvider");
  }
  return ctx;
}

export function ChatStreamProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [streamsByChatId, setStreamsByChatId] = useState<
    Record<string, ChatStreamState>
  >({});
  const [completionSeq, setCompletionSeq] = useState(0);
  const controllersRef = useRef<Map<string, AbortController>>(new Map());

  // Abort all active streams only when the entire workspace provider unmounts (e.g., logout)
  useEffect(() => {
    const ctrls = controllersRef.current;
    return () => {
      for (const ctrl of ctrls.values()) {
        ctrl.abort();
      }
      ctrls.clear();
    };
  }, []);

  const activeChatIds = useMemo(() => {
    const ids = new Set<string>();
    for (const st of Object.values(streamsByChatId)) {
      if (st.isStreaming) {
        ids.add(st.chatId);
      }
    }
    return ids;
  }, [streamsByChatId]);

  const stopStream = useCallback((targetChatId: string) => {
    const ctrl = controllersRef.current.get(targetChatId);
    if (ctrl) {
      controllersRef.current.delete(targetChatId);
      ctrl.abort();
    }
    setStreamsByChatId((prev) => {
      const curr = prev[targetChatId];
      if (!curr) return prev;
      return {
        ...prev,
        [targetChatId]: {
          ...curr,
          isStreaming: false,
          stage: null,
          updatedAt: Date.now(),
        },
      };
    });
  }, []);

  const acknowledgeCompleted = useCallback((targetChatId: string) => {
    setStreamsByChatId((prev) => {
      const curr = prev[targetChatId];
      if (!curr || curr.isStreaming) return prev;
      const next = { ...prev };
      delete next[targetChatId];
      return next;
    });
  }, []);

  const startStream = useCallback(
    async (
      targetChatId: string,
      content: string,
      opts: StartChatStreamOpts,
      senderMeta?: StreamSenderMeta
    ) => {
      const existingCtrl = controllersRef.current.get(targetChatId);
      if (existingCtrl) {
        existingCtrl.abort();
        controllersRef.current.delete(targetChatId);
      }

      const controller = new AbortController();
      controllersRef.current.set(targetChatId, controller);

      const stagedAssets = opts.attachedAssets || [];
      const attachmentIds = stagedAssets.map((a) => a.id);

      const optimisticUserId = `temp-user-${Date.now()}`;
      const optimisticUser: MessageOut = {
        id: optimisticUserId,
        chat_id: targetChatId,
        sender_id: senderMeta?.id || null,
        sender_name: senderMeta?.fullName || "You",
        role: "user",
        content,
        tool_calls: [],
        citations: [],
        attachments: stagedAssets.map((a) => ({
          id: a.id,
          url: a.url,
          filename: a.filename,
          mime_type: a.mime_type,
          width: a.width,
          height: a.height,
          source: a.source,
        })),
        created_at: new Date().toISOString(),
      };

      const updateStream = (
        updater: (curr: ChatStreamState) => ChatStreamState
      ) => {
        setStreamsByChatId((prev) => {
          const curr = prev[targetChatId];
          if (!curr) return prev;
          return {
            ...prev,
            [targetChatId]: updater(curr),
          };
        });
      };

      setStreamsByChatId((prev) => ({
        ...prev,
        [targetChatId]: {
          chatId: targetChatId,
          isStreaming: true,
          stage: "Thinking...",
          error: null,
          optimisticUserMessage: optimisticUser,
          persistedUserMessage: null,
          assistant: {
            content: "",
            toolCalls: [],
            citations: [],
            thought: "",
            generatedAssets: [],
            artifacts: [],
          },
          completedMessage: null,
          completedTitle: null,
          partialMessage: null,
          updatedAt: Date.now(),
        },
      }));

      let finalized = false;

      await api.chats.stream(
        targetChatId,
        {
          content,
          model: opts.model,
          active_skill_ids: opts.skillIds,
          active_mcp_ids: opts.mcpIds,
          use_kb_grounding: opts.kbGrounding,
          attachment_asset_ids: attachmentIds,
        },
        {
          onEvent: (evt: ChatSseEvent) => {
            switch (evt.event) {
              case "user_message": {
                const persisted = evt.data.message;
                updateStream((curr) => ({
                  ...curr,
                  optimisticUserMessage: null,
                  persistedUserMessage: persisted,
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "status": {
                updateStream((curr) => ({
                  ...curr,
                  stage: evt.data.label || "Working...",
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "citations": {
                const cits = evt.data.citations || [];
                updateStream((curr) => ({
                  ...curr,
                  assistant: curr.assistant
                    ? { ...curr.assistant, citations: cits }
                    : curr.assistant,
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "tool_call":
              case "tool_start": {
                const tc: ToolCallOut = {
                  id: evt.data.id || `tc-${Date.now()}`,
                  name: evt.data.name,
                  source: evt.data.source || "builtin",
                  args: evt.data.args || {},
                  status: "running",
                };
                updateStream((curr) => ({
                  ...curr,
                  stage: getToolStageLabel(tc.name),
                  assistant: curr.assistant
                    ? {
                        ...curr.assistant,
                        toolCalls: [...curr.assistant.toolCalls, tc],
                      }
                    : curr.assistant,
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "tool_result": {
                updateStream((curr) => {
                  if (!curr.assistant) return curr;
                  const exists = curr.assistant.toolCalls.some(
                    (t) => t.id === evt.data.id
                  );
                  const nextCalls: ToolCallOut[] = exists
                    ? curr.assistant.toolCalls.map((t) =>
                        t.id === evt.data.id
                          ? {
                              ...t,
                              result: evt.data.result,
                              duration_ms: evt.data.duration_ms,
                              status: evt.data.status || "ok",
                            }
                          : t
                      )
                    : [
                        ...curr.assistant.toolCalls,
                        {
                          id: evt.data.id || `tc-${Date.now()}`,
                          name: evt.data.name,
                          source: evt.data.source || "builtin",
                          args: {},
                          result: evt.data.result,
                          duration_ms: evt.data.duration_ms,
                          status: evt.data.status || "ok",
                        },
                      ];
                  return {
                    ...curr,
                    assistant: { ...curr.assistant, toolCalls: nextCalls },
                    updatedAt: Date.now(),
                  };
                });
                break;
              }
              case "asset_created": {
                const createdAsset = evt.data;
                updateStream((curr) => ({
                  ...curr,
                  assistant: curr.assistant
                    ? {
                        ...curr.assistant,
                        generatedAssets: upsertAsset(
                          curr.assistant.generatedAssets,
                          createdAsset
                        ),
                      }
                    : curr.assistant,
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "artifact_created": {
                const createdArtifact = normalizeArtifact(evt.data);
                updateStream((curr) => ({
                  ...curr,
                  assistant: curr.assistant
                    ? {
                        ...curr.assistant,
                        artifacts: upsertArtifact(
                          curr.assistant.artifacts,
                          createdArtifact
                        ),
                      }
                    : curr.assistant,
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "thought": {
                updateStream((curr) => ({
                  ...curr,
                  assistant: curr.assistant
                    ? {
                        ...curr.assistant,
                        thought: `${curr.assistant.thought}${evt.data.delta || ""}`,
                      }
                    : curr.assistant,
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "token": {
                updateStream((curr) => ({
                  ...curr,
                  stage: null,
                  assistant: curr.assistant
                    ? {
                        ...curr.assistant,
                        content: `${curr.assistant.content}${evt.data.delta || ""}`,
                      }
                    : curr.assistant,
                  updatedAt: Date.now(),
                }));
                break;
              }
              case "done": {
                finalized = true;
                controllersRef.current.delete(targetChatId);
                const finalMsg = evt.data.message;
                updateStream((curr) => ({
                  ...curr,
                  isStreaming: false,
                  stage: null,
                  assistant: null,
                  completedMessage: finalMsg,
                  completedTitle: evt.data.chat_title || null,
                  updatedAt: Date.now(),
                }));
                setCompletionSeq((n) => n + 1);
                break;
              }
              case "error": {
                controllersRef.current.delete(targetChatId);
                updateStream((curr) => ({
                  ...curr,
                  isStreaming: false,
                  stage: null,
                  error: {
                    message: evt.data.message || "Stream encountered an error.",
                    code: evt.data.code,
                  },
                  updatedAt: Date.now(),
                }));
                break;
              }
              default:
                break;
            }
          },
          onError: (err) => {
            if (err instanceof DOMException && err.name === "AbortError") {
              return;
            }
            controllersRef.current.delete(targetChatId);
            updateStream((curr) => ({
              ...curr,
              isStreaming: false,
              stage: null,
              error: {
                message: err.message,
                code: err instanceof ApiError ? err.code : undefined,
              },
              updatedAt: Date.now(),
            }));
          },
          onClose: () => {
            controllersRef.current.delete(targetChatId);
            updateStream((curr) => {
              if (finalized) {
                return curr;
              }
              const asst = curr.assistant;
              const hasPartial = Boolean(
                asst &&
                  (asst.content.trim() ||
                    asst.artifacts.length > 0 ||
                    asst.generatedAssets.length > 0)
              );
              return {
                ...curr,
                isStreaming: false,
                stage: null,
                assistant: null,
                partialMessage: hasPartial && asst
                  ? {
                      id: `partial-${Date.now()}`,
                      chat_id: targetChatId,
                      sender_id: null,
                      role: "assistant",
                      content: asst.content,
                      tool_calls: asst.toolCalls,
                      citations: asst.citations,
                      artifacts: asst.artifacts,
                      created_at: new Date().toISOString(),
                    }
                  : curr.partialMessage,
                updatedAt: Date.now(),
              };
            });
            setCompletionSeq((n) => n + 1);
          },
        },
        controller.signal
      );
    },
    []
  );

  const value = useMemo<ChatStreamContextValue>(
    () => ({
      streamsByChatId,
      activeChatIds,
      completionSeq,
      startStream,
      stopStream,
      acknowledgeCompleted,
    }),
    [
      streamsByChatId,
      activeChatIds,
      completionSeq,
      startStream,
      stopStream,
      acknowledgeCompleted,
    ]
  );

  return (
    <ChatStreamContext.Provider value={value}>
      {children}
    </ChatStreamContext.Provider>
  );
}
