"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowUp,
  BookOpen,
  Check,
  ChevronDown,
  ImagePlus,
  Loader2,
  Paperclip,
  Plug,
  SlidersHorizontal,
  Square,
  Upload,
  X,
  Zap,
} from "lucide-react";
import { api, ApiError, resolveAssetUrl } from "@/lib/api";
import type {
  AllowedGeminiModel,
  ChatAsset,
  McpServerOut,
  ModelDescriptor,
  SkillOut,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { useToast } from "@/components/ui";

export interface ChatComposerProps {
  chatId?: string;
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  isStreaming: boolean;
  canEdit: boolean;
  models: ModelDescriptor[];
  selectedModel: AllowedGeminiModel;
  onSelectModel: (model: AllowedGeminiModel) => void;
  skills: SkillOut[];
  activeSkillIds: string[];
  onToggleSkill: (skillId: string) => void;
  mcpServers: McpServerOut[];
  activeMcpIds: string[];
  onToggleMcp: (mcpId: string) => void;
  useKbGrounding: boolean;
  onToggleKbGrounding: () => void;
  attachedAssets: ChatAsset[];
  onAttachAsset: (asset: ChatAsset) => void;
  onRemoveAsset: (assetId: string) => void;
  threadAssets: ChatAsset[];
  onAssetUploaded?: (asset: ChatAsset) => void;
  centered?: boolean;
}

const ACCEPTED_MIME_TYPES = new Set([
  "image/png",
  "image/jpeg",
  "image/webp",
  "image/gif",
]);

export function ChatComposer({
  chatId,
  value,
  onChange,
  onSend,
  onStop,
  isStreaming,
  canEdit,
  models,
  selectedModel,
  onSelectModel,
  skills,
  activeSkillIds,
  onToggleSkill,
  mcpServers,
  activeMcpIds,
  onToggleMcp,
  useKbGrounding,
  onToggleKbGrounding,
  attachedAssets,
  onAttachAsset,
  onRemoveAsset,
  threadAssets,
  onAssetUploaded,
  centered = false,
}: ChatComposerProps) {
  const toast = useToast();
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const dragDepthRef = useRef(0);

  const [isDragging, setIsDragging] = useState(false);
  const [uploadingCount, setUploadingCount] = useState(0);
  const [openMenu, setOpenMenu] = useState<
    null | "attach" | "tools" | "model"
  >(null);

  useEffect(() => {
    if (!value && textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  }, [value]);

  useEffect(() => {
    if (!openMenu) return;
    const onClick = () => setOpenMenu(null);
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpenMenu(null);
    };
    window.addEventListener("click", onClick);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("click", onClick);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [openMenu]);

  const uploadFiles = useCallback(
    async (files: File[], source: "upload" | "paste") => {
      if (!canEdit) return;
      const validImages = files.filter(
        (f) => f.type.startsWith("image/") || ACCEPTED_MIME_TYPES.has(f.type)
      );
      if (validImages.length === 0) {
        toast.error("Unsupported file", "Attach PNG, JPEG, WebP, or GIF.");
        return;
      }

      setUploadingCount((c) => c + validImages.length);
      try {
        await Promise.all(
          validImages.map(async (file) => {
            try {
              const namedFile =
                file.name && file.name !== "image.png"
                  ? file
                  : new File(
                      [file],
                      source === "paste"
                        ? `pasted-${Date.now().toString().slice(-5)}.png`
                        : file.name || `upload-${Date.now()}.png`,
                      { type: file.type || "image/png" }
                    );
              const uploaded = await api.assets.uploadFile(
                namedFile,
                chatId || null,
                source
              );
              onAssetUploaded?.(uploaded);
              onAttachAsset(uploaded);
            } catch (err) {
              toast.error(
                "Could not upload image",
                err instanceof ApiError
                  ? err.detail
                  : err instanceof Error
                    ? err.message
                    : "Upload failed"
              );
            } finally {
              setUploadingCount((c) => Math.max(0, c - 1));
            }
          })
        );
      } catch {
        // Handled per file
      }
    },
    [canEdit, chatId, onAttachAsset, onAssetUploaded, toast]
  );

  const handlePaste = useCallback(
    (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
      if (!canEdit) return;
      const items = e.clipboardData?.items;
      if (!items) return;

      const imageFiles: File[] = [];
      for (let i = 0; i < items.length; i++) {
        const item = items[i];
        if (item.kind === "file" && item.type.startsWith("image/")) {
          const file = item.getAsFile();
          if (file) imageFiles.push(file);
        }
      }

      if (imageFiles.length > 0) {
        const hasPlainText = Boolean(e.clipboardData.getData("text/plain"));
        if (!hasPlainText) {
          e.preventDefault();
        }
        void uploadFiles(imageFiles, "paste");
      }
    },
    [canEdit, uploadFiles]
  );

  const handleDragEnter = (e: React.DragEvent<HTMLDivElement>) => {
    if (!canEdit) return;
    if (!e.dataTransfer.types.includes("Files")) return;
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current += 1;
    setIsDragging(true);
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    if (!canEdit) return;
    if (!e.dataTransfer.types.includes("Files")) return;
    e.preventDefault();
    e.stopPropagation();
    e.dataTransfer.dropEffect = "copy";
  };

  const handleDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    if (!canEdit) return;
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) {
      setIsDragging(false);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    if (!canEdit) return;
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current = 0;
    setIsDragging(false);
    const files = Array.from(e.dataTransfer.files || []);
    if (files.length > 0) {
      void uploadFiles(files, "upload");
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (files.length > 0) {
      void uploadFiles(files, "upload");
    }
  };

  const attachedIds = new Set(attachedAssets.map((a) => a.id));
  const activeSkills = skills.filter((s) => activeSkillIds.includes(s.id));
  const enabledMcps = mcpServers.filter((s) => s.enabled);
  const activeMcps = enabledMcps.filter((s) => activeMcpIds.includes(s.id));
  const activeToolsCount = activeSkills.length + activeMcps.length;
  const selectedModelMeta =
    models.find((m) => m.id === selectedModel) || models[0];

  const canSendNow =
    canEdit &&
    !isStreaming &&
    uploadingCount === 0 &&
    (value.trim().length > 0 || attachedAssets.length > 0);

  const popoverPlacement = centered ? "top-10" : "bottom-10";

  const box = (
    <div
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className={cn(
        "relative rounded-[14px] border bg-[var(--bg-surface)] transition-colors",
        isDragging
          ? "border-[var(--accent)] bg-[var(--bg-hover)]"
          : "border-[var(--border-hairline)] focus-within:border-[var(--border-strong)]"
      )}
    >
      {/* Drag-and-Drop Overlay */}
      {isDragging && (
        <div className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center rounded-[14px] bg-[var(--bg-surface)]/92">
          <div className="flex items-center gap-2 text-[13px] font-medium text-[var(--ink-primary)]">
            <Upload className="h-4 w-4 text-[var(--accent)]" />
            <span>Drop images to attach</span>
          </div>
        </div>
      )}

      {/* Active Skills / MCP Chips (only shown when active) */}
      {(activeSkills.length > 0 || activeMcps.length > 0 || !useKbGrounding) && (
        <div className="flex flex-wrap items-center gap-1.5 px-3.5 pt-2.5">
          {!useKbGrounding && (
            <span className="inline-flex items-center gap-1 rounded-[5px] bg-[var(--bg-hover)] px-2 py-0.5 text-[11.5px] text-[var(--ink-muted)]">
              KB off
              <button
                type="button"
                onClick={onToggleKbGrounding}
                aria-label="Enable KB grounding"
                className="hover:text-[var(--ink-primary)] cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          )}
          {activeSkills.map((skill) => (
            <span
              key={skill.id}
              className="inline-flex items-center gap-1 rounded-[5px] bg-[var(--bg-hover)] px-2 py-0.5 text-[11.5px] font-medium text-[var(--ink-secondary)]"
            >
              <Zap className="h-3 w-3 text-[var(--ink-muted)]" />
              <span>{skill.name}</span>
              <button
                type="button"
                onClick={() => onToggleSkill(skill.id)}
                aria-label={`Remove ${skill.name}`}
                className="text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
          {activeMcps.map((srv) => (
            <span
              key={srv.id}
              className="inline-flex items-center gap-1 rounded-[5px] bg-[var(--bg-hover)] px-2 py-0.5 text-[11.5px] font-medium text-[var(--ink-secondary)]"
            >
              <Plug className="h-3 w-3 text-[var(--ink-muted)]" />
              <span>{srv.name}</span>
              <button
                type="button"
                onClick={() => onToggleMcp(srv.id)}
                aria-label={`Remove ${srv.name}`}
                className="text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}

      {/* Clean 48x48 Image Thumbnails */}
      {(attachedAssets.length > 0 || uploadingCount > 0) && (
        <div className="flex flex-wrap items-center gap-2 px-3.5 pt-3">
          {attachedAssets.map((asset) => (
            <div
              key={asset.id}
              className="group relative h-12 w-12 shrink-0 rounded-[7px] overflow-hidden border border-[var(--border-hairline)] bg-[var(--bg-hover)]"
              title={`${asset.filename} (${asset.width}×${asset.height})`}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={resolveAssetUrl(asset.url)}
                alt={asset.filename}
                className="h-full w-full object-cover"
              />
              <button
                type="button"
                onClick={() => onRemoveAsset(asset.id)}
                aria-label={`Remove ${asset.filename}`}
                className="absolute right-0.5 top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-black/70 text-white opacity-0 group-hover:opacity-100 focus:opacity-100 transition-opacity cursor-pointer"
              >
                <X className="h-2.5 w-2.5" />
              </button>
            </div>
          ))}

          {uploadingCount > 0 && (
            <div className="flex h-12 items-center gap-1.5 rounded-[7px] border border-dashed border-[var(--border-strong)] px-3 text-[12px] text-[var(--ink-muted)]">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>Uploading…</span>
            </div>
          )}
        </div>
      )}

      {/* Textarea */}
      <textarea
        ref={textareaRef}
        rows={centered ? 2 : 1}
        disabled={!canEdit}
        value={value}
        onPaste={handlePaste}
        onChange={(e) => {
          onChange(e.target.value);
          e.target.style.height = "auto";
          e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px`;
        }}
        onKeyDown={(e) => {
          if (
            e.key === "Enter" &&
            (!e.shiftKey || e.metaKey || e.ctrlKey)
          ) {
            e.preventDefault();
            if (canSendNow) onSend();
          }
        }}
        placeholder={
          !canEdit
            ? "Read-only chat — fork to reply"
            : attachedAssets.length > 0
              ? "Ask about attached images..."
              : "Message Googly..."
        }
        className="w-full resize-none bg-transparent px-4 pt-3.5 pb-2 text-[14px] leading-relaxed text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:outline-none focus:shadow-none disabled:opacity-55"
      />

      <input
        ref={fileInputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        multiple
        className="hidden"
        onChange={handleFileInputChange}
      />

      {/* Single Bottom Action Bar */}
      <div className="flex items-center justify-between gap-2 px-2.5 pb-2.5 pt-1">
        {/* Left: Attach & Unified Tools */}
        <div className="flex items-center gap-1">
          {/* Attach Image / Previous Assets */}
          <div className="relative" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              disabled={!canEdit || isStreaming}
              onClick={() => {
                if (threadAssets.length === 0) {
                  fileInputRef.current?.click();
                } else {
                  setOpenMenu((prev) => (prev === "attach" ? null : "attach"));
                }
              }}
              title="Attach image"
              aria-label="Attach image"
              className={cn(
                "inline-flex h-8 items-center gap-1.5 rounded-[7px] px-2 text-[12.5px] text-[var(--ink-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] disabled:opacity-45 cursor-pointer",
                openMenu === "attach" &&
                  "bg-[var(--bg-hover)] text-[var(--ink-primary)]"
              )}
            >
              <Paperclip className="h-4 w-4 stroke-[1.7]" />
            </button>

            {openMenu === "attach" && (
              <div
                className={cn(
                  "absolute left-0 z-30 w-[280px] overflow-hidden rounded-[10px] bg-[var(--bg-surface)] p-1.5 shadow-[var(--shadow-popover)]",
                  popoverPlacement
                )}
              >
                <button
                  type="button"
                  onClick={() => {
                    setOpenMenu(null);
                    fileInputRef.current?.click();
                  }}
                  className="flex w-full items-center gap-2 rounded-[7px] px-2.5 py-2 text-[13px] font-medium text-[var(--ink-primary)] hover:bg-[var(--bg-hover)] cursor-pointer"
                >
                  <ImagePlus className="h-4 w-4 text-[var(--ink-muted)]" />
                  <span>Upload image</span>
                </button>

                {threadAssets.length > 0 && (
                  <div className="mt-1 border-t border-[var(--border-hairline)] pt-2 px-1.5 pb-1">
                    <div className="mb-1.5 px-1 text-[11.5px] font-medium text-[var(--ink-muted)]">
                      Thread images
                    </div>
                    <div className="grid max-h-[180px] grid-cols-4 gap-1.5 overflow-y-auto">
                      {threadAssets.map((asset) => {
                        const isSelected = attachedIds.has(asset.id);
                        return (
                          <button
                            key={asset.id}
                            type="button"
                            onClick={() => {
                              if (isSelected) {
                                onRemoveAsset(asset.id);
                              } else {
                                onAttachAsset(asset);
                              }
                            }}
                            title={asset.filename}
                            className={cn(
                              "relative aspect-square overflow-hidden rounded-[6px] border cursor-pointer",
                              isSelected
                                ? "border-[var(--accent)] ring-1 ring-[var(--accent)]"
                                : "border-[var(--border-hairline)] hover:border-[var(--border-strong)]"
                            )}
                          >
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img
                              src={resolveAssetUrl(asset.url)}
                              alt={asset.filename}
                              className="h-full w-full object-cover"
                            />
                            {isSelected && (
                              <span className="absolute right-0.5 top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-[var(--ink-primary)] text-[var(--bg-canvas)]">
                                <Check className="h-2.5 w-2.5" />
                              </span>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Unified Tools & Skills Popover */}
          <div className="relative" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              disabled={!canEdit || isStreaming}
              onClick={() =>
                setOpenMenu((prev) => (prev === "tools" ? null : "tools"))
              }
              className={cn(
                "inline-flex h-8 items-center gap-1.5 rounded-[7px] px-2.5 text-[12.5px] font-medium text-[var(--ink-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] disabled:opacity-45 cursor-pointer",
                (openMenu === "tools" || activeToolsCount > 0) &&
                  "text-[var(--ink-primary)]",
                openMenu === "tools" && "bg-[var(--bg-hover)]"
              )}
            >
              <SlidersHorizontal className="h-3.5 w-3.5 stroke-[1.7]" />
              <span>Tools</span>
              {activeToolsCount > 0 && (
                <span className="text-[11.5px] tabular-nums text-[var(--ink-muted)]">
                  {activeToolsCount}
                </span>
              )}
            </button>

            {openMenu === "tools" && (
              <div
                className={cn(
                  "absolute left-0 z-30 w-[300px] max-h-[380px] overflow-y-auto rounded-[10px] bg-[var(--bg-surface)] p-2 shadow-[var(--shadow-popover)] space-y-3",
                  popoverPlacement
                )}
              >
                {/* Knowledge Grounding */}
                <div className="flex items-center justify-between rounded-[7px] px-2 py-1.5 hover:bg-[var(--bg-hover)]">
                  <button
                    type="button"
                    onClick={onToggleKbGrounding}
                    className="flex flex-1 items-center gap-2 text-left cursor-pointer"
                  >
                    <BookOpen className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
                    <span className="text-[13px] font-medium text-[var(--ink-primary)]">
                      Knowledge grounding
                    </span>
                  </button>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={useKbGrounding}
                    onClick={onToggleKbGrounding}
                    className={cn(
                      "relative inline-flex h-5 w-8 shrink-0 items-center rounded-full transition-colors cursor-pointer",
                      useKbGrounding
                        ? "bg-[var(--btn-primary-bg)]"
                        : "bg-[var(--bg-active)]"
                    )}
                  >
                    <span
                      className={cn(
                        "block h-3.5 w-3.5 rounded-full transition-transform",
                        useKbGrounding
                          ? "bg-[var(--btn-primary-ink)] translate-x-4"
                          : "bg-[var(--ink-secondary)] translate-x-0.5"
                      )}
                    />
                  </button>
                </div>

                {/* Skills */}
                <div className="border-t border-[var(--border-hairline)] pt-2">
                  <div className="flex items-center justify-between px-2 pb-1">
                    <span className="text-[12px] font-medium text-[var(--ink-muted)]">
                      Skills
                    </span>
                    <Link
                      href="/skills"
                      onClick={() => setOpenMenu(null)}
                      className="text-[12px] text-[var(--accent)] hover:underline"
                    >
                      Manage
                    </Link>
                  </div>
                  {skills.length === 0 ? (
                    <p className="px-2 py-1.5 text-[12px] text-[var(--ink-muted)]">
                      No skills yet.
                    </p>
                  ) : (
                    <div className="max-h-36 overflow-y-auto space-y-0.5">
                      {skills.map((skill) => {
                        const checked = activeSkillIds.includes(skill.id);
                        return (
                          <button
                            key={skill.id}
                            type="button"
                            onClick={() => onToggleSkill(skill.id)}
                            className="flex w-full items-center justify-between gap-2 rounded-[6px] px-2 py-1.5 text-left text-[12.5px] hover:bg-[var(--bg-hover)] cursor-pointer"
                          >
                            <span className="truncate text-[var(--ink-primary)]">
                              {skill.name}
                            </span>
                            {checked && (
                              <Check className="h-3.5 w-3.5 shrink-0 text-[var(--ink-primary)]" />
                            )}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* External MCP Servers */}
                <div className="border-t border-[var(--border-hairline)] pt-2">
                  <div className="flex items-center justify-between px-2 pb-1">
                    <span className="text-[12px] font-medium text-[var(--ink-muted)]">
                      MCP servers
                    </span>
                    <Link
                      href="/integrations?tab=external-mcp"
                      onClick={() => setOpenMenu(null)}
                      className="text-[12px] text-[var(--accent)] hover:underline"
                    >
                      Configure
                    </Link>
                  </div>
                  {enabledMcps.length === 0 ? (
                    <p className="px-2 py-1.5 text-[12px] text-[var(--ink-muted)]">
                      No servers connected.
                    </p>
                  ) : (
                    <div className="max-h-32 overflow-y-auto space-y-0.5">
                      {enabledMcps.map((srv) => {
                        const checked = activeMcpIds.includes(srv.id);
                        return (
                          <button
                            key={srv.id}
                            type="button"
                            onClick={() => onToggleMcp(srv.id)}
                            className="flex w-full items-center justify-between gap-2 rounded-[6px] px-2 py-1.5 text-left text-[12.5px] hover:bg-[var(--bg-hover)] cursor-pointer"
                          >
                            <span className="flex items-center gap-2 min-w-0">
                              <span
                                className={cn(
                                  "h-1.5 w-1.5 rounded-full shrink-0",
                                  srv.last_status === "connected"
                                    ? "bg-[var(--status-success)]"
                                    : "bg-[var(--status-warning)]"
                                )}
                              />
                              <span className="truncate text-[var(--ink-primary)]">
                                {srv.name}
                              </span>
                            </span>
                            {checked && (
                              <Check className="h-3.5 w-3.5 shrink-0 text-[var(--ink-primary)]" />
                            )}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right: Compact Model Selector + Send / Stop */}
        <div className="flex items-center gap-1.5">
          <div className="relative" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              onClick={() =>
                setOpenMenu((prev) => (prev === "model" ? null : "model"))
              }
              className="inline-flex h-8 items-center gap-1 rounded-[7px] px-2 text-[12px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <span className="hidden sm:inline font-mono">
                {selectedModelMeta?.id}
              </span>
              <span className="sm:hidden">Model</span>
              <ChevronDown className="h-3 w-3" />
            </button>

            {openMenu === "model" && (
              <div
                className={cn(
                  "absolute right-0 z-30 w-[280px] overflow-hidden rounded-[10px] bg-[var(--bg-surface)] p-1.5 shadow-[var(--shadow-popover)]",
                  popoverPlacement
                )}
              >
                {models.map((m) => {
                  const active = m.id === selectedModel;
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => {
                        onSelectModel(m.id);
                        setOpenMenu(null);
                      }}
                      className={cn(
                        "flex w-full items-start justify-between gap-2 rounded-[7px] px-2.5 py-2 text-left transition-colors cursor-pointer",
                        active
                          ? "bg-[var(--bg-hover)]"
                          : "hover:bg-[var(--bg-hover)]/60"
                      )}
                    >
                      <div className="min-w-0">
                        <div className="font-mono text-[12px] font-medium text-[var(--ink-primary)]">
                          {m.id}
                        </div>
                        <p className="mt-0.5 text-[11.5px] text-[var(--ink-muted)]">
                          {m.description}
                        </p>
                      </div>
                      {active && (
                        <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--ink-primary)]" />
                      )}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {isStreaming ? (
            <button
              type="button"
              onClick={onStop}
              aria-label="Stop response"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--bg-hover)] text-[var(--ink-primary)] hover:bg-[var(--bg-active)] cursor-pointer transition-colors"
            >
              <Square className="h-3 w-3 fill-current" />
            </button>
          ) : (
            <button
              type="button"
              disabled={!canSendNow}
              onClick={onSend}
              aria-label="Send message"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--btn-primary-bg)] text-[var(--btn-primary-ink)] hover:bg-[var(--btn-primary-hover)] disabled:opacity-30 cursor-pointer transition-colors"
            >
              <ArrowUp className="h-4 w-4 stroke-[2]" />
            </button>
          )}
        </div>
      </div>
    </div>
  );

  if (centered) {
    return <div className="w-full">{box}</div>;
  }

  return (
    <div className="shrink-0 bg-[var(--bg-canvas)] px-4 pb-4 pt-2">
      <div className="mx-auto max-w-3xl">{box}</div>
    </div>
  );
}
