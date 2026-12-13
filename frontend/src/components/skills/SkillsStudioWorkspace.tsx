"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  ArrowLeft,
  Columns2,
  Download,
  Eye,
  MessageSquarePlus,
  Pencil,
  Plus,
  Save,
  Search,
  Trash2,
  Zap,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import type { CommunityRole, SkillOut } from "@/lib/types";
import { COMMUNITY_ROLES, cn, getRoleMeta, slugify } from "@/lib/utils";
import {
  Button,
  EmptyState,
  Input,
  Select,
  Skeleton,
  Tabs,
  useToast,
} from "@/components/ui";

const SKILL_TEMPLATE_SNIPPETS: Array<{ label: string; snippet: string }> = [
  {
    label: "+ Context Reads",
    snippet:
      "\n## Required Context Reads First\n1. Check `state/open-decisions.md` for unresolved blockers.\n2. Load the target event KB document before drafting.\n",
  },
  {
    label: "+ Guardrails",
    snippet:
      "\n## Mandatory Guardrails\n1. Enforce Evidence Priority (`Published` > `Organizer-provided` > `Draft`).\n2. Never cite legacy `gemini-2.5-*` models; use `gemini-4-*` or `gemini-3.8-flash`.\n3. Keep public copy welcoming to both **Builders** and **Developers**.\n",
  },
  {
    label: "+ Output Format",
    snippet:
      "\n## Output Format\n- Lead with a verified summary and explicit `[KB-1]` citations.\n- Flag any unconfirmed draft fields with `[PENDING CONFIRMATION]`.\n",
  },
];

function buildSkillMarkdownExport(
  slug: string,
  name: string,
  description: string,
  roleTags: CommunityRole[],
  body: string
): string {
  const trimmed = body.trim();
  if (trimmed.startsWith("---\n")) {
    return `${trimmed}\n`;
  }
  const rolesYaml = roleTags.length > 0 ? `[${roleTags.join(", ")}]` : "[]";
  return [
    "---",
    `name: ${slug || "custom-skill"}`,
    `title: "${name.replace(/"/g, '\\"')}"`,
    `description: "${description.replace(/"/g, '\\"')}"`,
    `roles: ${rolesYaml}`,
    "---",
    "",
    trimmed,
    "",
  ].join("\n");
}

export function SkillsStudioWorkspace() {
  const { user } = useAuth();
  const { activeSpace, activeSpaceId } = useSpace();
  const router = useRouter();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [skills, setSkills] = useState<SkillOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<CommunityRole | "all">("all");

  const [editingSkill, setEditingSkill] = useState<SkillOut | "new" | null>(
    null
  );
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [skillSpaceId, setSkillSpaceId] = useState<string>("");
  const [roleTags, setRoleTags] = useState<CommunityRole[]>(["technical"]);
  const [contentMd, setContentMd] = useState("");
  const [editorMode, setEditorMode] = useState<"edit" | "split" | "preview">(
    "split"
  );
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const loadSkills = useCallback(async () => {
    try {
      const res = await api.skills.list({
        space_id: activeSpaceId,
        include_chapter: true,
      });
      setSkills(res.items || []);
    } catch (err) {
      toast.error(
        "Failed to load skills",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [toast, activeSpaceId]);

  useEffect(() => {
    void loadSkills();
  }, [loadSkills]);

  const filteredSkills = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return skills.filter((skill) => {
      if (
        roleFilter !== "all" &&
        !(skill.role_tags || []).includes(roleFilter)
      ) {
        return false;
      }
      if (!q) return true;
      return (
        skill.name.toLowerCase().includes(q) ||
        skill.slug.toLowerCase().includes(q) ||
        skill.description.toLowerCase().includes(q) ||
        skill.content_md.toLowerCase().includes(q)
      );
    });
  }, [skills, searchQuery, roleFilter]);

  const openEditorForSkill = (skill: SkillOut) => {
    setEditingSkill(skill);
    setName(skill.name);
    setSlug(skill.slug);
    setDescription(skill.description);
    setSkillSpaceId(skill.event_space_id || "");
    setRoleTags(skill.role_tags || []);
    setContentMd(skill.content_md);
  };

  const openNewSkill = () => {
    setEditingSkill("new");
    setName("");
    setSlug("");
    setDescription("");
    setSkillSpaceId("");
    setRoleTags(user?.community_role ? [user.community_role] : ["technical"]);
    setContentMd(
      [
        "# Custom Skill",
        "",
        "## Purpose",
        "Describe when to use this skill.",
        "",
        "## Instructions",
        "1. Read relevant Knowledge Base documents first.",
        "",
      ].join("\n")
    );
  };

  const toggleRoleTag = (roleId: CommunityRole) => {
    setRoleTags((prev) =>
      prev.includes(roleId)
        ? prev.filter((r) => r !== roleId)
        : [...prev, roleId]
    );
  };

  const handleSaveSkill = async () => {
    if (!name.trim()) {
      toast.warning("Name is required");
      return;
    }
    const finalSlug = slug.trim() || slugify(name);
    if (!finalSlug) {
      toast.warning("Slug is required");
      return;
    }

    setSaving(true);
    try {
      if (editingSkill === "new") {
        const created = await api.skills.create({
          slug: finalSlug,
          name: name.trim(),
          description: description.trim(),
          role_tags: roleTags,
          content_md: contentMd,
          event_space_id: skillSpaceId || null,
        });
        toast.success("Skill created", `/${created.slug}`);
        await loadSkills();
        setEditingSkill(created);
        setSlug(created.slug);
        setSkillSpaceId(created.event_space_id || "");
      } else if (editingSkill) {
        const updated = await api.skills.update(editingSkill.id, {
          name: name.trim(),
          description: description.trim(),
          role_tags: roleTags,
          content_md: contentMd,
          event_space_id: skillSpaceId || null,
        });
        toast.success("Skill saved", `/${updated.slug}`);
        await loadSkills();
        setEditingSkill(updated);
        setSkillSpaceId(updated.event_space_id || "");
      }
    } catch (err) {
      toast.error(
        "Failed to save skill",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSkill = async () => {
    if (!editingSkill || editingSkill === "new") return;
    if (editingSkill.is_builtin && !isAdmin) {
      toast.warning("Only admins can delete built-in skills.");
      return;
    }
    if (!window.confirm(`Delete "/${editingSkill.slug}"?`)) return;
    setDeleting(true);
    try {
      await api.skills.delete(editingSkill.id);
      toast.success("Skill deleted", `/${editingSkill.slug}`);
      setEditingSkill(null);
      await loadSkills();
    } catch (err) {
      toast.error(
        "Could not delete skill",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setDeleting(false);
    }
  };

  const handleExportMd = (
    targetSlug: string,
    targetName: string,
    targetDesc: string,
    targetRoles: CommunityRole[],
    targetBody: string
  ) => {
    const fileContent = buildSkillMarkdownExport(
      targetSlug,
      targetName,
      targetDesc,
      targetRoles,
      targetBody
    );
    const blob = new Blob([fileContent], {
      type: "text/markdown;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${targetSlug || "skill"}.SKILL.md`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    toast.success("Exported", `${targetSlug || "skill"}.SKILL.md`);
  };

  const handleUseInChat = (skill: SkillOut) => {
    router.push(`/chat?skill=${encodeURIComponent(skill.id)}`);
  };

  // =========================================================================
  // SKILL EDITOR VIEW
  // =========================================================================
  if (editingSkill !== null) {
    const isNew = editingSkill === "new";

    return (
      <div className="flex h-full min-h-0 flex-col bg-[var(--bg-canvas)]">
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-6">
          <div className="flex items-center gap-2 min-w-0">
            <Button
              variant="ghost"
              size="xs"
              onClick={() => setEditingSkill(null)}
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Skills
            </Button>
            <span className="text-[var(--border-strong)]">/</span>
            <span className="font-mono text-[13px] font-medium text-[var(--ink-primary)] truncate">
              {isNew ? slugify(name) || "new-skill" : editingSkill.slug}
            </span>
          </div>

          <div className="flex items-center gap-1.5">
            <Tabs
              variant="segmented"
              value={editorMode}
              onChange={(v) =>
                setEditorMode(v as "edit" | "split" | "preview")
              }
              items={[
                {
                  id: "edit",
                  label: "Edit",
                  icon: <Pencil className="h-3 w-3" />,
                },
                {
                  id: "split",
                  label: "Split",
                  icon: <Columns2 className="h-3 w-3" />,
                },
                {
                  id: "preview",
                  label: "Preview",
                  icon: <Eye className="h-3 w-3" />,
                },
              ]}
            />

            <Button
              variant="ghost"
              size="xs"
              onClick={() =>
                handleExportMd(
                  slug || slugify(name),
                  name || "Untitled Skill",
                  description,
                  roleTags,
                  contentMd
                )
              }
            >
              <Download className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Export</span>
            </Button>

            {!isNew && (
              <Button
                variant="secondary"
                size="xs"
                onClick={() => handleUseInChat(editingSkill)}
              >
                <MessageSquarePlus className="h-3.5 w-3.5" />
                Use in chat
              </Button>
            )}

            <Button
              variant="primary"
              size="xs"
              loading={saving}
              onClick={() => void handleSaveSkill()}
            >
              <Save className="h-3.5 w-3.5" />
              {isNew ? "Create" : "Save"}
            </Button>

            {!isNew && (!editingSkill.is_builtin || isAdmin) && (
              <Button
                variant="ghost"
                size="icon"
                className="h-7 w-7 text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                loading={deleting}
                onClick={() => void handleDeleteSkill()}
                title="Delete skill"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            )}
          </div>
        </header>

        {/* Clean Metadata Strip */}
        <div className="shrink-0 border-b border-[var(--border-hairline)] bg-[var(--bg-sidebar)] px-6 py-3.5 space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <Input
              label="Name"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                if (isNew) setSlug(slugify(e.target.value));
              }}
              placeholder="Public Copy & Comms"
            />
            <Input
              label="Slug"
              value={slug}
              onChange={(e) => setSlug(slugify(e.target.value))}
              disabled={!isNew}
              placeholder="public-copy"
              className="font-mono"
            />
            <Input
              label="Description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What this skill helps with"
            />
            <Select
              label="Scope"
              value={skillSpaceId}
              onChange={(e) => setSkillSpaceId(e.target.value)}
              options={[
                { value: "", label: "Chapter-wide" },
                ...(activeSpace
                  ? [{ value: activeSpace.id, label: activeSpace.name }]
                  : []),
              ]}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[12px] text-[var(--ink-muted)] mr-1">
                Roles
              </span>
              {COMMUNITY_ROLES.map((role) => {
                const active = roleTags.includes(role.id);
                return (
                  <button
                    key={role.id}
                    type="button"
                    onClick={() => toggleRoleTag(role.id)}
                    className={cn(
                      "rounded-[6px] px-2 py-0.5 text-[12px] transition-colors cursor-pointer",
                      active
                        ? "bg-[var(--btn-primary-bg)] text-[var(--btn-primary-ink)] font-medium"
                        : "bg-[var(--bg-hover)] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                    )}
                  >
                    {role.shortLabel}
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {SKILL_TEMPLATE_SNIPPETS.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() =>
                    setContentMd((prev) => `${prev}${item.snippet}`)
                  }
                  className="rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11.5px] text-[var(--ink-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)] cursor-pointer"
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Split Editor & Preview */}
        <div
          className={cn(
            "grid min-h-0 flex-1 overflow-hidden",
            editorMode === "split"
              ? "grid-cols-1 lg:grid-cols-2"
              : "grid-cols-1"
          )}
        >
          {(editorMode === "edit" || editorMode === "split") && (
            <textarea
              value={contentMd}
              onChange={(e) => setContentMd(e.target.value)}
              spellCheck={false}
              className={cn(
                "min-h-0 flex-1 resize-none bg-[var(--bg-canvas)] p-6 font-mono text-[13px] leading-relaxed text-[var(--ink-primary)] focus:outline-none focus:shadow-none",
                editorMode === "split" &&
                  "border-r border-[var(--border-hairline)]"
              )}
              placeholder="Write skill instructions..."
            />
          )}

          {(editorMode === "preview" || editorMode === "split") && (
            <div className="min-h-0 flex-1 overflow-y-auto px-7 py-6">
              <article className="googly-prose max-w-[68ch]">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {contentMd.replace(/^---[\s\S]*?---\n?/, "") ||
                    "*No instructions yet*"}
                </ReactMarkdown>
              </article>
            </div>
          )}
        </div>
      </div>
    );
  }

  // =========================================================================
  // SKILLS FLAT HAIRLINE LIST VIEW
  // =========================================================================
  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--bg-canvas)]">
      {/* Unified 56px Single-Line Header */}
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-6">
        <h1 className="text-[18px] font-semibold tracking-[-0.02em] text-[var(--ink-primary)]">
          Skills
        </h1>

        <div className="flex items-center gap-2">
          <div className="relative w-44 sm:w-56">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search skills..."
              className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] hover:border-[var(--border-strong)] focus:border-[var(--accent)]"
            />
          </div>

          <select
            value={roleFilter}
            onChange={(e) =>
              setRoleFilter(e.target.value as CommunityRole | "all")
            }
            aria-label="Filter by role"
            className="hidden sm:block h-8 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--ink-secondary)] cursor-pointer"
          >
            <option value="all">All roles</option>
            {COMMUNITY_ROLES.map((r) => (
              <option key={r.id} value={r.id}>
                {r.label}
              </option>
            ))}
          </select>

          <Button variant="primary" size="sm" onClick={openNewSkill}>
            <Plus className="h-3.5 w-3.5" />
            New skill
          </Button>
        </div>
      </header>

      {/* Hairline List */}
      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-4 lg:px-8">
        <div className="mx-auto max-w-4xl">
          {loading ? (
            <div className="space-y-3 py-4">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="h-14 w-full" />
              ))}
            </div>
          ) : filteredSkills.length === 0 ? (
            <EmptyState
              icon={<Zap className="h-5 w-5" />}
              title="No skills found"
              action={
                <Button variant="primary" size="sm" onClick={openNewSkill}>
                  <Plus className="h-3.5 w-3.5" />
                  New skill
                </Button>
              }
            />
          ) : (
            <div className="divide-y divide-[var(--border-hairline)]">
              {filteredSkills.map((skill) => {
                const primaryRoles = (skill.role_tags || [])
                  .slice(0, 2)
                  .map((r) => getRoleMeta(r).shortLabel)
                  .join(", ");

                return (
                  <div
                    key={skill.id}
                    onClick={() => openEditorForSkill(skill)}
                    className="group flex items-center justify-between gap-4 py-3.5 px-2 -mx-2 rounded-[7px] transition-colors hover:bg-[var(--bg-hover)]/60 cursor-pointer"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2.5">
                        <span className="truncate text-[14px] font-medium text-[var(--ink-primary)]">
                          {skill.name}
                        </span>
                        <span className="font-mono text-[12px] text-[var(--ink-muted)] shrink-0">
                          /{skill.slug}
                        </span>
                        {activeSpace && !skill.event_space_id && (
                          <span className="text-[11.5px] text-[var(--ink-muted)] shrink-0">
                            Chapter
                          </span>
                        )}
                      </div>
                      {skill.description && (
                        <p className="mt-0.5 truncate text-[13px] text-[var(--ink-secondary)]">
                          {skill.description}
                        </p>
                      )}
                    </div>

                    <div
                      className="flex items-center gap-3 shrink-0"
                      onClick={(e) => e.stopPropagation()}
                    >
                      {primaryRoles && (
                        <span className="hidden md:inline text-[12px] text-[var(--ink-muted)]">
                          {primaryRoles}
                        </span>
                      )}

                      <button
                        type="button"
                        onClick={() =>
                          handleExportMd(
                            skill.slug,
                            skill.name,
                            skill.description,
                            skill.role_tags,
                            skill.content_md
                          )
                        }
                        title="Export .md"
                        className="opacity-0 group-hover:opacity-100 focus:opacity-100 flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--bg-active)] hover:text-[var(--ink-primary)] transition-opacity cursor-pointer"
                      >
                        <Download className="h-3.5 w-3.5" />
                      </button>

                      <Button
                        variant="secondary"
                        size="xs"
                        onClick={() => handleUseInChat(skill)}
                      >
                        Use
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
