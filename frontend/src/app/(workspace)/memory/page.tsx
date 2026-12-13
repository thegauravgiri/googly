"use client";

import React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Tabs } from "@/components/ui";
import { ReferencesPanel } from "@/components/memory/ReferencesPanel";
import { MemoryPanel } from "@/components/memory/MemoryPanel";

export default function MemoryHubPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const activeTab =
    searchParams.get("tab") === "references" ? "references" : "memory";

  const handleTabChange = (next: string) => {
    router.replace(`/memory?tab=${next}`);
  };

  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--bg-canvas)]">
      <header className="shrink-0 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-6 lg:px-8">
        <div className="flex h-14 items-center justify-between gap-4">
          <h1 className="text-[18px] font-semibold tracking-[-0.02em] text-[var(--ink-primary)]">
            Memory
          </h1>
        </div>
        <Tabs
          variant="underline"
          value={activeTab}
          onChange={handleTabChange}
          className="border-b-0"
          items={[
            { id: "memory", label: "Memories" },
            { id: "references", label: "References" },
          ]}
        />
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-6 lg:px-8">
        <div className="mx-auto max-w-4xl">
          {activeTab === "references" ? <ReferencesPanel /> : <MemoryPanel />}
        </div>
      </div>
    </div>
  );
}
