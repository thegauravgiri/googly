"use client";

import React, { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import type { EvidenceTag, MemoryScope, MessageOut } from "@/lib/types";
import { slugify } from "@/lib/utils";
import {
  Button,
  Input,
  Modal,
  Select,
  Textarea,
  useToast,
} from "@/components/ui";

const KB_CATEGORIES = [
  "Event Operations",
  "Event Overview",
  "Speakers & Curriculum",
  "Submissions & Judging",
  "Team & Partners",
  "State & Decisions",
  "Deliverables & Runbooks",
  "Governance & Routing",
];

export function PromoteToKbModal({
  message,
  onClose,
  onPromoted,
}: {
  message: MessageOut | null;
  onClose: () => void;
  onPromoted?: () => void;
}) {
  const { user } = useAuth();
  const { activeSpace } = useSpace();
  const toast = useToast();

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Event Operations");
  const [evidenceTag, setEvidenceTag] = useState<EvidenceTag>("draft");
  const [contentMd, setContentMd] = useState("");
  const [tagsText, setTagsText] = useState("from-chat");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!message) return;
    const firstHeading = message.content
      .split("\n")
      .map((l) => l.trim())
      .find((l) => l.length > 0)
      ?.replace(/^#+\s*/, "")
      .replace(/[*_`]/g, "")
      .slice(0, 80);
    setTitle(firstHeading || "Saved note");
    setContentMd(message.content);
    setEvidenceTag(user?.is_admin ? "organizer_provided" : "draft");
  }, [message, user?.is_admin]);

  const handleSubmit = async () => {
    if (!title.trim() || !contentMd.trim()) {
      toast.error("Title and content are required");
      return;
    }
    setSubmitting(true);
    try {
      const tags = tagsText
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      const doc = await api.kb.create({
        title: title.trim(),
        slug: `${slugify(title)}-${Date.now().toString(36).slice(-4)}`,
        category,
        evidence_tag: evidenceTag,
        status: user?.is_admin ? "published" : "pending_review",
        content_md: contentMd,
        tags,
        event_space_id: activeSpace?.id ?? null,
        change_note: "Saved from chat",
      });
      toast.success(
        doc.status === "pending_review"
          ? "Submitted for review"
          : "Saved to Knowledge",
        doc.title
      );
      onPromoted?.();
      onClose();
    } catch (err) {
      toast.error(
        "Failed to save document",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={Boolean(message)}
      onClose={onClose}
      title="Save to Knowledge"
      description={user?.is_admin ? undefined : "Submitted for admin review."}
      size="lg"
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="primary" loading={submitting} onClick={handleSubmit}>
            {user?.is_admin ? "Publish" : "Submit for review"}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Input
          label="Title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Document title"
        />
        <Input
          label="Tags"
          value={tagsText}
          onChange={(e) => setTagsText(e.target.value)}
          placeholder="comma-separated"
        />
        <Textarea
          label="Content"
          rows={9}
          className="font-mono text-[12.5px]"
          value={contentMd}
          onChange={(e) => setContentMd(e.target.value)}
        />
      </div>
    </Modal>
  );
}

export function SaveMemoryModal({
  message,
  chatId,
  onClose,
  onSaved,
}: {
  message: MessageOut | null;
  chatId?: string;
  onClose: () => void;
  onSaved?: () => void;
}) {
  const { user } = useAuth();
  const { activeSpace } = useSpace();
  const toast = useToast();

  const [scope, setScope] = useState<MemoryScope>("user");
  const [category, setCategory] = useState("preference");
  const [content, setContent] = useState("");
  const [pinned, setPinned] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!message) return;
    const excerpt = message.content
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 320);
    setContent(excerpt);
    setScope("user");
    setCategory("preference");
    setPinned(true);
  }, [message]);

  const handleSave = async () => {
    if (!content.trim()) {
      toast.error("Memory cannot be empty");
      return;
    }
    setSubmitting(true);
    try {
      await api.memories.create({
        scope,
        category,
        content: content.trim(),
        source_chat_id: chatId || null,
        event_space_id: scope === "global" ? (activeSpace?.id ?? null) : null,
        pinned,
      });
      toast.success("Memory saved");
      onSaved?.();
      onClose();
    } catch (err) {
      toast.error(
        "Failed to save memory",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={Boolean(message)}
      onClose={onClose}
      title="Save memory"
      size="md"
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="primary" loading={submitting} onClick={handleSave}>
            Save
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Scope"
            value={scope}
            onChange={(e) => setScope(e.target.value as MemoryScope)}
            options={[
              { value: "user", label: "Personal" },
              ...(user?.is_admin
                ? [{ value: "global", label: "Workspace" }]
                : []),
            ]}
          />
          </div>
        <Textarea
          label="Memory"
          rows={4}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="Write a concise note..."
        />
        <label className="flex items-center gap-2 text-[13px] text-[var(--ink-primary)] cursor-pointer select-none">
          <input
            type="checkbox"
            checked={pinned}
            onChange={(e) => setPinned(e.target.checked)}
            className="h-4 w-4 rounded border-[var(--border-strong)] accent-[var(--accent)]"
          />
          <span>Always include in chats</span>
        </label>
      </div>
    </Modal>
  );
}
