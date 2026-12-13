"use client";

import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  Layout,
  PanelRight,
  Pencil,
  Share2,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import {
  DEFAULT_GEMINI_MODELS,
  type AllowedGeminiModel,
  type ChatArtifact,
  type ChatAsset,
  type ChatDetailOut,
  type ChatSseEvent,
  type CitationOut,
  type McpServerOut,
  type MemoryOut,
  type MessageOut,
  type ModelDescriptor,
  type SkillOut,
  type ToolCallOut,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { BrandMark, Button, Skeleton, useToast } from "@/components/ui";
import { useWorkspaceShell } from "@/components/layout";
import { ArtifactCanvas } from "./ArtifactCanvas";
import { ChatComposer } from "./ChatComposer";
import { ContextInspector } from "./ContextInspector";
import { PromoteToKbModal, SaveMemoryModal } from "./MessageActionModals";
import { MessageItem } from "./MessageItem";
import { ShareModal } from "./ShareModal";
import { FEATURED_STARTER_PROMPTS, ROLE_STARTER_PROMPTS } from "./starters";

const PENDING_PROMPT_KEY = "googly_pending_chat_prompt";

interface PendingPromptPayload {
  chatId: string;
  content: string;
  model: AllowedGeminiModel;
  activeSkillIds: string[];
  activeMcpIds: string[];
  useKbGrounding: boolean;
  attachedAssets?: ChatAsset[];
}

function getGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function normalizeArtifact(raw: ChatArtifact): ChatArtifact {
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

function upsertArtifact(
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

function upsertAsset(list: ChatAsset[], incoming: ChatAsset): ChatAsset[] {
  const filtered = list.filter((a) => a.id !== incoming.id);
  return [incoming, ...filtered];
}

export function ChatWorkspace({
  chatId,
  initialSkillId,
  initialPrompt,
}: {
  chatId?: string;
  initialSkillId?: string | null;
  initialPrompt?: string | null;
}) {
  const { user } = useAuth();
  const { activeSpace, activeSpaceId } = useSpace();
  const { refreshChats, refreshWorkspaceMeta } = useWorkspaceShell();
  const toast = useToast();
  const router = useRouter();

  // Thread state
  const [chat, setChat] = useState<ChatDetailOut | null>(null);
  const [messages, setMessages] = useState<MessageOut[]>([]);
  const [loadingThread, setLoadingThread] = useState(Boolean(chatId));
  const [threadError, setThreadError] = useState<string | null>(null);

  // Multimodal Assets & Artifacts
  const [attachedAssets, setAttachedAssets] = useState<ChatAsset[]>([]);
  const [threadAssets, setThreadAssets] = useState<ChatAsset[]>([]);
  const [threadArtifacts, setThreadArtifacts] = useState<ChatArtifact[]>([]);
  const [activeArtifact, setActiveArtifact] = useState<ChatArtifact | null>(
    null
  );

  // Catalog state
  const [models, setModels] = useState<ModelDescriptor[]>(DEFAULT_GEMINI_MODELS);
  const [skills, setSkills] = useState<SkillOut[]>([]);
  const [mcpServers, setMcpServers] = useState<McpServerOut[]>([]);
  const [memories, setMemories] = useState<MemoryOut[]>([]);

  // Active controls
  const [selectedModel, setSelectedModel] =
    useState<AllowedGeminiModel>("gemini-4-hydrogen");
  const [activeSkillIds, setActiveSkillIds] = useState<string[]>(
    initialSkillId ? [initialSkillId] : []
  );
  const [activeMcpIds, setActiveMcpIds] = useState<string[]>([]);
  const [useKbGrounding, setUseKbGrounding] = useState(true);

  // Drawers & Modals (Inspector closed by default)
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [highlightedDocId, setHighlightedDocId] = useState<string | null>(null);
  const [promoteMsg, setPromoteMsg] = useState<MessageOut | null>(null);
  const [memoryMsg, setMemoryMsg] = useState<MessageOut | null>(null);

  // Title editing
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");

  // Composer & Streaming state
  const [input, setInput] = useState(initialPrompt || "");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamStage, setStreamStage] = useState<string | null>(null);
  const [streamError, setStreamError] = useState<{
    message: string;
    code?: string;
  } | null>(null);
  const [streamingAssistant, setStreamingAssistant] = useState<{
    content: string;
    toolCalls: ToolCallOut[];
    citations: CitationOut[];
    thought: string;
    generatedAssets: ChatAsset[];
    artifacts: ChatArtifact[];
  } | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const autoSentRef = useRef(false);

  const loadCatalogs = useCallback(async () => {
    const [modelsRes, skillsRes, mcpRes, memRes] = await Promise.allSettled([
      api.settings.getModels(),
      api.skills.list({ space_id: activeSpaceId, include_chapter: true }),
      api.mcp.listServers(),
      api.memories.list({
        scope: "all",
        space_id: activeSpaceId,
        include_chapter: true,
      }),
    ]);
    if (modelsRes.status === "fulfilled" && modelsRes.value.items?.length) {
      setModels(modelsRes.value.items);
      if (!chatId && modelsRes.value.default_model) {
        setSelectedModel(modelsRes.value.default_model);
      }
    }
    if (skillsRes.status === "fulfilled") {
      setSkills(skillsRes.value.items || []);
    }
    if (mcpRes.status === "fulfilled") {
      setMcpServers(mcpRes.value.items || []);
    }
    if (memRes.status === "fulfilled") {
      setMemories(memRes.value.items || []);
    }
  }, [chatId, activeSpaceId]);

  useEffect(() => {
    void loadCatalogs();
  }, [loadCatalogs]);

  useEffect(() => {
    if (!chatId) {
      setChat(null);
      setMessages([]);
      setThreadArtifacts([]);
      setActiveArtifact(null);
      setLoadingThread(false);
      setThreadError(null);

      let cancelled = false;
      api.assets
        .list(null, 24)
        .then((res) => {
          if (!cancelled) setThreadAssets(res.items || []);
        })
        .catch(() => {
          if (!cancelled) setThreadAssets([]);
        });
      return () => {
        cancelled = true;
      };
    }

    let cancelled = false;
    setLoadingThread(true);
    setThreadError(null);
    setActiveArtifact(null);

    Promise.allSettled([
      api.chats.get(chatId),
      api.assets.list(chatId, 80),
      api.chats.listArtifacts(chatId),
    ])
      .then(([detailRes, assetsRes, artifactsRes]) => {
        if (cancelled) return;
        if (detailRes.status === "fulfilled") {
          const detail = detailRes.value;
          setChat(detail);
          setMessages(detail.messages || []);
          setSelectedModel(detail.model || "gemini-4-hydrogen");
          setActiveSkillIds(detail.active_skill_ids || []);
          setActiveMcpIds(detail.active_mcp_ids || []);
          setTitleDraft(detail.title || "New chat");
        } else {
          const err = detailRes.reason;
          setThreadError(
            err instanceof ApiError ? err.detail : "Could not load chat."
          );
        }

        if (assetsRes.status === "fulfilled") {
          setThreadAssets(assetsRes.value.items || []);
        } else {
          setThreadAssets([]);
        }

        if (artifactsRes.status === "fulfilled") {
          const items = (artifactsRes.value.items || []).map(normalizeArtifact);
          setThreadArtifacts(items);
        } else {
          setThreadArtifacts([]);
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingThread(false);
      });

    return () => {
      cancelled = true;
    };
  }, [chatId]);

  // Cmd/Ctrl + I toggles Context Inspector
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "i") {
        e.preventDefault();
        setInspectorOpen((prev) => {
          const next = !prev;
          if (next) setActiveArtifact(null);
          return next;
        });
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [
    messages.length,
    streamingAssistant?.content,
    streamingAssistant?.toolCalls.length,
    streamingAssistant?.generatedAssets.length,
    streamingAssistant?.artifacts.length,
  ]);

  const patchActiveChat = useCallback(
    async (patch: {
      title?: string;
      model?: AllowedGeminiModel;
      active_skill_ids?: string[];
      active_mcp_ids?: string[];
    }) => {
      if (!chat) return;
      try {
        const updated = await api.chats.update(chat.id, patch);
        setChat((prev) => (prev ? { ...prev, ...updated } : prev));
        void refreshChats();
      } catch (err) {
        toast.error(
          "Could not update chat",
          err instanceof ApiError ? err.detail : undefined
        );
      }
    },
    [chat, refreshChats, toast]
  );

  const handleOpenArtifact = useCallback((artifact: ChatArtifact) => {
    const norm = normalizeArtifact(artifact);
    setThreadArtifacts((prev) => upsertArtifact(prev, norm));
    setActiveArtifact(norm);
    setInspectorOpen(false);
  }, []);

  const handleAttachAsset = useCallback((asset: ChatAsset) => {
    setAttachedAssets((prev) => {
      if (prev.some((a) => a.id === asset.id)) return prev;
      return [...prev, asset];
    });
  }, []);

  const handleAttachFromCard = useCallback(
    (asset: ChatAsset) => {
      handleAttachAsset(asset);
      toast.success("Attached to prompt", asset.filename);
    },
    [handleAttachAsset, toast]
  );

  const handleRemoveAttachedAsset = useCallback((assetId: string) => {
    setAttachedAssets((prev) => prev.filter((a) => a.id !== assetId));
  }, []);

  const runStream = useCallback(
    async (
      targetChatId: string,
      content: string,
      opts: {
        model: AllowedGeminiModel;
        skillIds: string[];
        mcpIds: string[];
        kbGrounding: boolean;
        attachedAssets?: ChatAsset[];
      }
    ) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setIsStreaming(true);
      setStreamError(null);
      setStreamStage("Thinking...");

      const stagedAssets = opts.attachedAssets || [];
      const attachmentIds = stagedAssets.map((a) => a.id);

      const optimisticUserId = `temp-user-${Date.now()}`;
      const optimisticUser: MessageOut = {
        id: optimisticUserId,
        chat_id: targetChatId,
        sender_id: user?.id || null,
        sender_name: user?.full_name || "You",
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
      setMessages((prev) => [...prev, optimisticUser]);
      setStreamingAssistant({
        content: "",
        toolCalls: [],
        citations: [],
        thought: "",
        generatedAssets: [],
        artifacts: [],
      });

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
                setMessages((prev) =>
                  prev.map((m) => (m.id === optimisticUserId ? persisted : m))
                );
                break;
              }
              case "status": {
                setStreamStage(evt.data.label || "Working...");
                break;
              }
              case "citations": {
                const cits = evt.data.citations || [];
                setStreamingAssistant((prev) =>
                  prev ? { ...prev, citations: cits } : prev
                );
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
                setStreamStage(
                  tc.name === "generate_image"
                    ? "Generating image..."
                    : tc.name === "render_html_artifact"
                      ? "Rendering artifact..."
                      : `Running ${tc.name}...`
                );
                setStreamingAssistant((prev) =>
                  prev
                    ? { ...prev, toolCalls: [...prev.toolCalls, tc] }
                    : prev
                );
                break;
              }
              case "tool_result": {
                setStreamingAssistant((prev) => {
                  if (!prev) return prev;
                  const exists = prev.toolCalls.some(
                    (t) => t.id === evt.data.id
                  );
                  const nextCalls: ToolCallOut[] = exists
                    ? prev.toolCalls.map((t) =>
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
                        ...prev.toolCalls,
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
                  return { ...prev, toolCalls: nextCalls };
                });
                break;
              }
              case "asset_created": {
                const createdAsset = evt.data;
                setThreadAssets((prev) => upsertAsset(prev, createdAsset));
                setStreamingAssistant((prev) =>
                  prev
                    ? {
                        ...prev,
                        generatedAssets: [
                          ...prev.generatedAssets.filter(
                            (a) => a.id !== createdAsset.id
                          ),
                          createdAsset,
                        ],
                      }
                    : prev
                );
                break;
              }
              case "artifact_created": {
                const createdArtifact = normalizeArtifact(evt.data);
                setThreadArtifacts((prev) =>
                  upsertArtifact(prev, createdArtifact)
                );
                setStreamingAssistant((prev) =>
                  prev
                    ? {
                        ...prev,
                        artifacts: upsertArtifact(
                          prev.artifacts,
                          createdArtifact
                        ),
                      }
                    : prev
                );
                setActiveArtifact(createdArtifact);
                setInspectorOpen(false);
                break;
              }
              case "thought": {
                setStreamingAssistant((prev) =>
                  prev
                    ? {
                        ...prev,
                        thought: `${prev.thought}${evt.data.delta || ""}`,
                      }
                    : prev
                );
                break;
              }
              case "token": {
                setStreamStage(null);
                setStreamingAssistant((prev) =>
                  prev
                    ? {
                        ...prev,
                        content: `${prev.content}${evt.data.delta || ""}`,
                      }
                    : prev
                );
                break;
              }
              case "done": {
                finalized = true;
                const finalMsg = evt.data.message;
                setMessages((prev) => [...prev, finalMsg]);
                if (finalMsg.artifacts?.length) {
                  setThreadArtifacts((prev) => {
                    let next = prev;
                    for (const art of finalMsg.artifacts || []) {
                      next = upsertArtifact(next, art);
                    }
                    return next;
                  });
                }
                setStreamingAssistant(null);
                setStreamStage(null);
                setIsStreaming(false);
                if (evt.data.chat_title) {
                  setChat((prev) =>
                    prev ? { ...prev, title: evt.data.chat_title! } : prev
                  );
                  setTitleDraft(evt.data.chat_title);
                }
                void refreshChats();
                void api.assets
                  .list(targetChatId, 80)
                  .then((res) => setThreadAssets(res.items || []))
                  .catch(() => {});
                break;
              }
              case "error": {
                setStreamError({
                  message: evt.data.message || "Stream encountered an error.",
                  code: evt.data.code,
                });
                setIsStreaming(false);
                setStreamStage(null);
                break;
              }
              default:
                break;
            }
          },
          onError: (err) => {
            setStreamError({
              message: err.message,
              code: err instanceof ApiError ? err.code : undefined,
            });
            setIsStreaming(false);
            setStreamStage(null);
          },
          onClose: () => {
            setIsStreaming(false);
            setStreamStage(null);
            if (!finalized) {
              setStreamingAssistant((curr) => {
                if (
                  curr &&
                  (curr.content.trim() ||
                    curr.artifacts.length > 0 ||
                    curr.generatedAssets.length > 0)
                ) {
                  setMessages((prev) => [
                    ...prev,
                    {
                      id: `partial-${Date.now()}`,
                      chat_id: targetChatId,
                      sender_id: null,
                      role: "assistant",
                      content: curr.content,
                      tool_calls: curr.toolCalls,
                      citations: curr.citations,
                      artifacts: curr.artifacts,
                      created_at: new Date().toISOString(),
                    },
                  ]);
                }
                return null;
              });
            }
          },
        },
        controller.signal
      );
    },
    [user?.id, user?.full_name, refreshChats]
  );

  // Pick up handoff prompt from /chat -> /chat/[id]
  useEffect(() => {
    if (!chatId || loadingThread || autoSentRef.current) return;
    try {
      const raw = window.sessionStorage.getItem(PENDING_PROMPT_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as PendingPromptPayload;
      if (parsed.chatId === chatId) {
        window.sessionStorage.removeItem(PENDING_PROMPT_KEY);
        autoSentRef.current = true;
        void runStream(chatId, parsed.content, {
          model: parsed.model,
          skillIds: parsed.activeSkillIds,
          mcpIds: parsed.activeMcpIds,
          kbGrounding: parsed.useKbGrounding,
          attachedAssets: parsed.attachedAssets || [],
        });
      }
    } catch {
      // Ignore storage errors
    }
  }, [chatId, loadingThread, runStream]);

  const handleSend = async (overridePrompt?: string) => {
    const rawText = (overridePrompt ?? input).trim();
    const stagedAssets = overridePrompt ? [] : [...attachedAssets];
    const text =
      rawText ||
      (stagedAssets.length > 0
        ? "Inspect the attached image(s) and suggest how we can use them."
        : "");
    if (!text || isStreaming) return;

    setInput("");
    if (!overridePrompt) {
      setAttachedAssets([]);
    }

    if (!chatId) {
      try {
        const created = await api.chats.create({
          title: text.slice(0, 64),
          model: selectedModel,
          active_skill_ids: activeSkillIds,
          active_mcp_ids: activeMcpIds,
          event_space_id: activeSpace?.id ?? null,
        });
        const pending: PendingPromptPayload = {
          chatId: created.id,
          content: text,
          model: selectedModel,
          activeSkillIds,
          activeMcpIds,
          useKbGrounding,
          attachedAssets: stagedAssets,
        };
        window.sessionStorage.setItem(
          PENDING_PROMPT_KEY,
          JSON.stringify(pending)
        );
        void refreshChats();
        router.push(`/chat/${created.id}`);
      } catch (err) {
        setInput(rawText);
        if (stagedAssets.length > 0) setAttachedAssets(stagedAssets);
        toast.error(
          "Could not start chat",
          err instanceof ApiError ? err.detail : undefined
        );
      }
      return;
    }

    await runStream(chatId, text, {
      model: selectedModel,
      skillIds: activeSkillIds,
      mcpIds: activeMcpIds,
      kbGrounding: useKbGrounding,
      attachedAssets: stagedAssets,
    });
  };

  const handleStopStream = () => {
    abortRef.current?.abort();
    setIsStreaming(false);
    setStreamStage(null);
  };

  const toggleSkill = (skillId: string) => {
    const next = activeSkillIds.includes(skillId)
      ? activeSkillIds.filter((id) => id !== skillId)
      : [...activeSkillIds, skillId];
    setActiveSkillIds(next);
    if (chat) void patchActiveChat({ active_skill_ids: next });
  };

  const toggleMcp = (mcpId: string) => {
    const next = activeMcpIds.includes(mcpId)
      ? activeMcpIds.filter((id) => id !== mcpId)
      : [...activeMcpIds, mcpId];
    setActiveMcpIds(next);
    if (chat) void patchActiveChat({ active_mcp_ids: next });
  };

  const handleModelSelect = (modelId: AllowedGeminiModel) => {
    setSelectedModel(modelId);
    if (chat) void patchActiveChat({ model: modelId });
  };

  const handleSaveTitle = () => {
    setEditingTitle(false);
    const trimmed = titleDraft.trim();
    if (!chat || !trimmed || trimmed === chat.title) {
      setTitleDraft(chat?.title || "New chat");
      return;
    }
    void patchActiveChat({ title: trimmed });
  };

  const handleSelectCitation = (cit: CitationOut) => {
    setHighlightedDocId(cit.doc_id || cit.slug);
    setActiveArtifact(null);
    setInspectorOpen(true);
  };

  const allCitations = useMemo(() => {
    const list: CitationOut[] = [];
    for (const m of messages) {
      if (m.citations) list.push(...m.citations);
    }
    if (streamingAssistant?.citations) {
      list.push(...streamingAssistant.citations);
    }
    return list;
  }, [messages, streamingAssistant?.citations]);

  const activeSkills = useMemo(
    () => skills.filter((s) => activeSkillIds.includes(s.id)),
    [skills, activeSkillIds]
  );

  const lastAssistantId = useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].role === "assistant") return messages[i].id;
    }
    return null;
  }, [messages]);

  const latestArtifact = useMemo(() => {
    if (threadArtifacts.length === 0) return null;
    return threadArtifacts[threadArtifacts.length - 1];
  }, [threadArtifacts]);

  const canEdit = !chat || chat.can_edit !== false;
  const canManageShare = Boolean(
    chat && (chat.owner_id === user?.id || user?.is_admin)
  );
  const isEmptyState =
    !loadingThread &&
    !threadError &&
    messages.length === 0 &&
    !streamingAssistant;

  const starterChips = useMemo(() => {
    if (user?.community_role && ROLE_STARTER_PROMPTS[user.community_role]) {
      return ROLE_STARTER_PROMPTS[user.community_role].slice(0, 4);
    }
    return FEATURED_STARTER_PROMPTS.slice(0, 4);
  }, [user?.community_role]);

  const firstName = user?.full_name?.split(" ")[0] || "";

  const composerElement = (centered: boolean) => (
    <ChatComposer
      chatId={chatId}
      value={input}
      onChange={setInput}
      onSend={() => void handleSend()}
      onStop={handleStopStream}
      isStreaming={isStreaming}
      canEdit={canEdit}
      models={models}
      selectedModel={selectedModel}
      onSelectModel={handleModelSelect}
      skills={skills}
      activeSkillIds={activeSkillIds}
      onToggleSkill={toggleSkill}
      mcpServers={mcpServers}
      activeMcpIds={activeMcpIds}
      onToggleMcp={toggleMcp}
      useKbGrounding={useKbGrounding}
      onToggleKbGrounding={() => setUseKbGrounding((p) => !p)}
      attachedAssets={attachedAssets}
      onAttachAsset={handleAttachAsset}
      onRemoveAsset={handleRemoveAttachedAsset}
      threadAssets={threadAssets}
      onAssetUploaded={(uploaded) =>
        setThreadAssets((prev) => upsertAsset(prev, uploaded))
      }
      centered={centered}
    />
  );

  return (
    <div className="flex h-full min-h-0 w-full overflow-hidden">
      {/* Main Chat Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden bg-[var(--bg-canvas)]">
        {/* Quiet 1-Line Top Bar (48px) */}
        <header
          className={cn(
            "flex h-12 shrink-0 items-center justify-between gap-2 bg-[var(--bg-canvas)] px-4",
            !isEmptyState && "border-b border-[var(--border-hairline)]"
          )}
        >
          {/* Editable Title */}
          <div className="flex min-w-0 items-center gap-2">
            {chat ? (
              editingTitle ? (
                <input
                  autoFocus
                  value={titleDraft}
                  onChange={(e) => setTitleDraft(e.target.value)}
                  onBlur={handleSaveTitle}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleSaveTitle();
                    if (e.key === "Escape") {
                      setTitleDraft(chat.title);
                      setEditingTitle(false);
                    }
                  }}
                  className="h-7 w-56 sm:w-72 rounded-[6px] border border-[var(--accent)] bg-[var(--bg-surface)] px-2 text-[13.5px] font-medium text-[var(--ink-primary)]"
                />
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    if (!canEdit) return;
                    setTitleDraft(chat.title);
                    setEditingTitle(true);
                  }}
                  title={canEdit ? "Rename chat" : chat.title}
                  className="group flex items-center gap-1.5 min-w-0 rounded-[6px] px-1.5 py-1 text-left hover:bg-[var(--bg-hover)] cursor-pointer"
                >
                  <h1 className="truncate text-[14px] font-medium tracking-[-0.01em] text-[var(--ink-primary)]">
                    {chat.title}
                  </h1>
                  {canEdit && (
                    <Pencil className="h-3 w-3 shrink-0 text-[var(--ink-muted)] opacity-0 group-hover:opacity-100 transition-opacity" />
                  )}
                </button>
              )
            ) : (
              <span className="text-[13.5px] font-medium text-[var(--ink-secondary)]">
                New chat
              </span>
            )}

            {chat && chat.share_mode !== "private" && (
              <span className="hidden sm:inline text-[12px] text-[var(--ink-muted)]">
                · Shared
              </span>
            )}
          </div>

          {/* Right Controls (max 4 quiet items) */}
          <div className="flex items-center gap-1 shrink-0">
            {latestArtifact && (
              <Button
                variant={activeArtifact ? "secondary" : "ghost"}
                size="xs"
                onClick={() => {
                  if (activeArtifact) {
                    setActiveArtifact(null);
                  } else {
                    setActiveArtifact(latestArtifact);
                    setInspectorOpen(false);
                  }
                }}
              >
                <Layout className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Canvas</span>
                <span className="font-mono text-[11px] text-[var(--ink-muted)]">
                  v{latestArtifact.version}
                </span>
              </Button>
            )}

            {chat && (
              <Button
                variant="ghost"
                size="xs"
                onClick={() => setShareOpen(true)}
                disabled={!canManageShare}
                title={
                  canManageShare
                    ? "Share chat"
                    : "Only owners or admins can share"
                }
              >
                <Share2 className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Share</span>
              </Button>
            )}

            <Button
              variant={inspectorOpen ? "secondary" : "ghost"}
              size="icon"
              onClick={() => {
                setInspectorOpen((prev) => {
                  const next = !prev;
                  if (next) setActiveArtifact(null);
                  return next;
                });
              }}
              title="Toggle context (⌘I)"
              aria-label="Toggle context"
              className="h-8 w-8"
            >
              <PanelRight className="h-4 w-4 stroke-[1.6]" />
            </Button>
          </div>
        </header>

        {/* Main Chat Stage */}
        {isEmptyState ? (
          /* Serene Centered Empty State */
          <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto px-4 pb-16">
            <div className="w-full max-w-3xl flex flex-col items-center">
              <div className="mb-6 flex flex-col items-center gap-2 text-center">
                <BrandMark size="md" />
                <h2 className="mt-1 text-[20px] sm:text-[22px] font-semibold tracking-[-0.02em] text-[var(--ink-primary)]">
                  {firstName
                    ? `${getGreeting()}, ${firstName}`
                    : "What can I help with?"}
                </h2>
                <p className="inline-flex items-center gap-1.5 text-[12.5px] text-[var(--ink-muted)]">
                  {activeSpace && (
                    <span
                      className="h-1.5 w-1.5 rounded-full"
                      style={{
                        backgroundColor: activeSpace.accent_color || "#1a73e8",
                      }}
                    />
                  )}
                  <span>{activeSpace ? activeSpace.name : "Chapter-wide"}</span>
                </p>
              </div>

              {composerElement(true)}

              {/* 4 Concise 1-Line Suggestion Chips */}
              <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
                {starterChips.map((chip) => (
                  <button
                    key={chip.label}
                    type="button"
                    onClick={() => void handleSend(chip.prompt)}
                    className="h-8 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3.5 text-[12.5px] text-[var(--ink-secondary)] transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="flex-1 overflow-y-auto">
              {loadingThread ? (
                <div className="mx-auto max-w-3xl space-y-5 px-4 py-8">
                  <Skeleton className="ml-auto h-11 w-2/3" />
                  <Skeleton className="h-32 w-full" />
                  <Skeleton className="ml-auto h-10 w-1/2" />
                </div>
              ) : threadError ? (
                <div className="mx-auto max-w-[420px] px-4 py-20 text-center">
                  <AlertCircle className="mx-auto mb-3 h-6 w-6 text-[var(--status-danger)]" />
                  <h2 className="text-[16px] font-semibold text-[var(--ink-primary)]">
                    Unable to load chat
                  </h2>
                  <p className="mt-1 text-[13px] text-[var(--ink-secondary)]">
                    {threadError}
                  </p>
                  <Button
                    variant="primary"
                    size="sm"
                    className="mt-4"
                    onClick={() => router.push("/chat")}
                  >
                    New chat
                  </Button>
                </div>
              ) : (
                <div className="mx-auto max-w-3xl space-y-7 px-4 py-7">
                  {messages.map((msg) => (
                    <MessageItem
                      key={msg.id}
                      message={msg}
                      modelLabel={selectedModel}
                      showSenderName={
                        Boolean(chat && chat.share_mode !== "private")
                      }
                      isLatestAssistant={
                        msg.id === lastAssistantId && !isStreaming
                      }
                      onSelectCitation={handleSelectCitation}
                      onPromoteToKb={(m) => setPromoteMsg(m)}
                      onSaveToMemory={(m) => setMemoryMsg(m)}
                      onOpenArtifact={handleOpenArtifact}
                      onAttachAsset={canEdit ? handleAttachFromCard : undefined}
                    />
                  ))}

                  {streamingAssistant && (
                    <MessageItem
                      message={{
                        id: "streaming-assistant",
                        chat_id: chatId || "",
                        sender_id: null,
                        role: "assistant",
                        content: streamingAssistant.content,
                        tool_calls: streamingAssistant.toolCalls,
                        citations: streamingAssistant.citations,
                        artifacts: streamingAssistant.artifacts,
                        created_at: new Date().toISOString(),
                      }}
                      modelLabel={selectedModel}
                      isStreaming={isStreaming}
                      streamingStageLabel={streamStage}
                      thoughtText={streamingAssistant.thought || null}
                      generatedAssets={streamingAssistant.generatedAssets}
                      onSelectCitation={handleSelectCitation}
                      onOpenArtifact={handleOpenArtifact}
                      onAttachAsset={canEdit ? handleAttachFromCard : undefined}
                    />
                  )}

                  {streamError && (
                    <div className="flex items-start gap-2.5 rounded-[8px] border border-[var(--danger-border)] bg-[var(--danger-tint)] px-3.5 py-2.5 text-[13px] text-[var(--status-danger)]">
                      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                      <div className="min-w-0 flex-1">
                        <p>{streamError.message}</p>
                        {streamError.code === "AI_KEY_NOT_CONFIGURED" && (
                          <Link
                            href="/settings?tab=ai-auth"
                            className="mt-1 inline-block font-medium text-[var(--accent)] hover:underline"
                          >
                            Configure Gemini key in Settings
                          </Link>
                        )}
                      </div>
                    </div>
                  )}

                  <div ref={messagesEndRef} />
                </div>
              )}
            </div>

            {composerElement(false)}
          </>
        )}
      </div>

      {/* Split-Pane Artifact Canvas */}
      <ArtifactCanvas
        artifact={activeArtifact}
        artifacts={threadArtifacts}
        onSelectArtifact={(art) => setActiveArtifact(normalizeArtifact(art))}
        onClose={() => setActiveArtifact(null)}
      />

      {/* Context Inspector Drawer (closed by default) */}
      <ContextInspector
        open={inspectorOpen}
        onClose={() => setInspectorOpen(false)}
        chat={chat}
        citations={allCitations}
        highlightedDocId={highlightedDocId}
        activeSkills={activeSkills}
        memories={memories}
        assets={threadAssets}
        artifacts={threadArtifacts}
        activeArtifactId={activeArtifact?.id || null}
        onAttachAsset={canEdit ? handleAttachFromCard : undefined}
        onOpenArtifact={handleOpenArtifact}
        canManageShare={canManageShare}
        onOpenShare={() => setShareOpen(true)}
      />

      {/* Share Modal */}
      <ShareModal
        open={shareOpen}
        onClose={() => setShareOpen(false)}
        chat={chat}
        onUpdated={(updated) => {
          setChat(updated);
          void refreshChats();
        }}
      />

      {/* Message Action Modals */}
      <PromoteToKbModal
        message={promoteMsg}
        onClose={() => setPromoteMsg(null)}
        onPromoted={() => void refreshWorkspaceMeta()}
      />
      <SaveMemoryModal
        message={memoryMsg}
        chatId={chat?.id}
        onClose={() => setMemoryMsg(null)}
        onSaved={() => void loadCatalogs()}
      />
    </div>
  );
}
