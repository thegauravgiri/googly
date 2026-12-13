"use client";

import React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Tabs } from "@/components/ui";
import { TeamPanel } from "@/components/settings/TeamPanel";
import { AiAuthPanel } from "@/components/settings/AiAuthPanel";
import { WorkspaceGeneralPanel } from "@/components/settings/WorkspaceGeneralPanel";

type SettingsTabId = "team" | "ai-auth" | "general";

export default function SettingsPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const rawTab = searchParams.get("tab");
  const activeTab: SettingsTabId =
    rawTab === "ai-auth" || rawTab === "general" ? rawTab : "team";

  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--bg-canvas)]">
      <header className="shrink-0 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-6 lg:px-8">
        <div className="flex h-14 items-center justify-between gap-4">
          <h1 className="text-[18px] font-semibold tracking-[-0.02em] text-[var(--ink-primary)]">
            Settings
          </h1>
        </div>
        <Tabs
          variant="underline"
          value={activeTab}
          onChange={(next) => router.replace(`/settings?tab=${next}`)}
          className="border-b-0"
          items={[
            { id: "team", label: "Team" },
            { id: "ai-auth", label: "AI & Keys" },
            { id: "general", label: "General" },
          ]}
        />
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-6 lg:px-8">
        <div className="mx-auto max-w-3xl">
          {activeTab === "team" && <TeamPanel />}
          {activeTab === "ai-auth" && <AiAuthPanel />}
          {activeTab === "general" && <WorkspaceGeneralPanel />}
        </div>
      </div>
    </div>
  );
}
