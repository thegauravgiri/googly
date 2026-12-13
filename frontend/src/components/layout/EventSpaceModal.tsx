"use client";

import React, { useEffect, useState } from "react";
import { Archive, RotateCcw } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import { cn } from "@/lib/utils";
import {
  Button,
  Input,
  Modal,
  Tabs,
  Textarea,
  useToast,
} from "@/components/ui";

const ACCENT_SWATCHES = [
  { color: "#1a73e8", label: "Blue" },
  { color: "#0f766e", label: "Teal" },
  { color: "#b45309", label: "Amber" },
  { color: "#6d28d9", label: "Violet" },
  { color: "#475569", label: "Slate" },
];

type ModalTab = "details" | "brand";

export function EventSpaceModal() {
  const { user } = useAuth();
  const {
    modalOpen,
    modalMode,
    editingSpace,
    activeSpaces,
    activeSpaceId,
    setActiveSpaceId,
    refreshSpaces,
    closeModal,
  } = useSpace();
  const toast = useToast();

  const isAdmin = Boolean(user?.is_admin);
  const isEdit = modalMode === "edit" && Boolean(editingSpace);
  const readOnly = isEdit && !isAdmin;

  const [tab, setTab] = useState<ModalTab>("details");
  const [name, setName] = useState("");
  const [eventDates, setEventDates] = useState("");
  const [venue, setVenue] = useState("");
  const [description, setDescription] = useState("");
  const [accentColor, setAccentColor] = useState(ACCENT_SWATCHES[0].color);
  const [brandGuidelines, setBrandGuidelines] = useState("");
  const [saving, setSaving] = useState(false);
  const [togglingArchive, setTogglingArchive] = useState(false);

  useEffect(() => {
    if (!modalOpen) return;
    setTab("details");
    if (isEdit && editingSpace) {
      setName(editingSpace.name || "");
      setEventDates(editingSpace.event_dates || "");
      setVenue(editingSpace.venue || "");
      setDescription(editingSpace.description || "");
      setAccentColor(editingSpace.accent_color || ACCENT_SWATCHES[0].color);
      setBrandGuidelines(editingSpace.brand_guidelines_md || "");
    } else {
      setName("");
      setEventDates("");
      setVenue("");
      setDescription("");
      setAccentColor(ACCENT_SWATCHES[0].color);
      setBrandGuidelines("");
    }
  }, [modalOpen, isEdit, editingSpace]);

  const handleSave = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (readOnly) return;
    const trimmedName = name.trim();
    if (!trimmedName) {
      setTab("details");
      toast.warning("Event name is required");
      return;
    }

    setSaving(true);
    try {
      if (isEdit && editingSpace) {
        const updated = await api.spaces.update(editingSpace.id, {
          name: trimmedName,
          event_dates: eventDates.trim(),
          venue: venue.trim(),
          description: description.trim(),
          accent_color: accentColor,
          brand_guidelines_md: brandGuidelines.trim(),
        });
        await refreshSpaces();
        toast.success("Event updated", updated.name);
      } else {
        const created = await api.spaces.create({
          name: trimmedName,
          event_dates: eventDates.trim(),
          venue: venue.trim(),
          description: description.trim(),
          accent_color: accentColor,
          brand_guidelines_md: brandGuidelines.trim(),
        });
        await refreshSpaces();
        setActiveSpaceId(created.id);
        toast.success("Event created", created.name);
      }
      closeModal();
    } catch (err) {
      toast.error(
        isEdit ? "Could not update event" : "Could not create event",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSaving(false);
    }
  };

  const handleToggleArchive = async () => {
    if (!isEdit || !editingSpace || !isAdmin) return;
    const isArchived = editingSpace.status === "archived";
    const nextStatus = isArchived ? "active" : "archived";
    setTogglingArchive(true);
    try {
      const updated = await api.spaces.update(editingSpace.id, {
        status: nextStatus,
      });
      await refreshSpaces();
      if (nextStatus === "archived" && activeSpaceId === editingSpace.id) {
        const remaining = activeSpaces.find((s) => s.id !== editingSpace.id);
        setActiveSpaceId(remaining ? remaining.id : "chapter");
      }
      toast.success(
        isArchived ? "Event restored" : "Event archived",
        updated.name
      );
      closeModal();
    } catch (err) {
      toast.error(
        isArchived ? "Could not restore event" : "Could not archive event",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setTogglingArchive(false);
    }
  };

  const isArchived = Boolean(editingSpace?.status === "archived");

  return (
    <Modal
      open={modalOpen}
      onClose={closeModal}
      title={isEdit ? editingSpace?.name || "Event settings" : "New event"}
      size="md"
      footer={
        <div className="flex w-full items-center justify-between gap-2">
          <div>
            {isEdit && isAdmin && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                loading={togglingArchive}
                onClick={() => void handleToggleArchive()}
                className={cn(
                  isArchived
                    ? "text-[var(--ink-secondary)]"
                    : "text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                )}
              >
                {isArchived ? (
                  <>
                    <RotateCcw className="h-3.5 w-3.5" />
                    Restore event
                  </>
                ) : (
                  <>
                    <Archive className="h-3.5 w-3.5" />
                    Archive event
                  </>
                )}
              </Button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={closeModal}>
              {readOnly ? "Close" : "Cancel"}
            </Button>
            {!readOnly && (
              <Button
                type="button"
                variant="primary"
                size="sm"
                loading={saving}
                onClick={() => void handleSave()}
              >
                {isEdit ? "Save" : "Create"}
              </Button>
            )}
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        <Tabs
          variant="underline"
          value={tab}
          onChange={(v) => setTab(v as ModalTab)}
          items={[
            { id: "details", label: "Details" },
            { id: "brand", label: "Brand & Design" },
          ]}
        />

        <form onSubmit={(e) => void handleSave(e)} className="space-y-4">
          {tab === "details" ? (
            <>
              <Input
                label="Name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="DevFest Nepal 2027"
                disabled={readOnly}
                required
              />

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Input
                  label="Dates"
                  value={eventDates}
                  onChange={(e) => setEventDates(e.target.value)}
                  placeholder="Mar 2027"
                  disabled={readOnly}
                />
                <Input
                  label="Venue"
                  value={venue}
                  onChange={(e) => setVenue(e.target.value)}
                  placeholder="Kathmandu"
                  disabled={readOnly}
                />
              </div>

              <Textarea
                label="Description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Brief event overview"
                rows={3}
                disabled={readOnly}
              />

              <div className="flex flex-col gap-2">
                <span className="text-[13px] font-medium text-[var(--ink-primary)]">
                  Accent color
                </span>
                <div className="flex items-center gap-2.5">
                  {ACCENT_SWATCHES.map((swatch) => {
                    const selected =
                      accentColor.toLowerCase() === swatch.color.toLowerCase();
                    return (
                      <button
                        key={swatch.color}
                        type="button"
                        disabled={readOnly}
                        onClick={() => setAccentColor(swatch.color)}
                        title={swatch.label}
                        aria-label={`Accent color ${swatch.label}`}
                        aria-pressed={selected}
                        className={cn(
                          "h-6 w-6 rounded-full transition-transform cursor-pointer disabled:cursor-default",
                          selected
                            ? "ring-2 ring-[var(--ink-primary)] ring-offset-2 ring-offset-[var(--bg-surface)] scale-105"
                            : "opacity-80 hover:opacity-100"
                        )}
                        style={{ backgroundColor: swatch.color }}
                      />
                    );
                  })}
                </div>
              </div>
            </>
          ) : (
            <Textarea
              label="Brand & Design Guidelines"
              hint="Automatically referenced by Chat when creating HTML/CSS posts or visual assets for this event."
              value={brandGuidelines}
              onChange={(e) => setBrandGuidelines(e.target.value)}
              placeholder={`## Palette\n- Primary: #1A73E8\n- Surface: #0E1014\n\n## Typography & Style\n- Fonts, tone, visual cues, logo usage...`}
              rows={11}
              disabled={readOnly}
              className="font-mono text-[12.5px] leading-relaxed"
            />
          )}
        </form>
      </div>
    </Modal>
  );
}
