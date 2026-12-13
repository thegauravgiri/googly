"use client";

import React, { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Tabs, useToast } from "@/components/ui";
import { GoogleDriveTab } from "@/components/integrations/GoogleDriveTab";
import { ExternalMcpTab } from "@/components/integrations/ExternalMcpTab";
import { GooglyMcpTab } from "@/components/integrations/GooglyMcpTab";

type IntegrationsTabId = "google" | "external-mcp" | "googly-mcp";

export default function IntegrationsPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const toast = useToast();

  const rawTab = searchParams.get("tab");
  const activeTab: IntegrationsTabId =
    rawTab === "external-mcp" || rawTab === "googly-mcp" ? rawTab : "google";

  useEffect(() => {
    if (searchParams.get("connected") === "1") {
      toast.success("Google Workspace connected");
      router.replace("/integrations?tab=google");
    } else if (searchParams.get("google") === "error") {
      const reason = searchParams.get("error") || "oauth_failed";
      toast.error("Google OAuth failed", reason);
      router.replace("/integrations?tab=google");
    }
  }, [searchParams, toast, router]);

  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--bg-canvas)]">
      <header className="shrink-0 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-6 lg:px-8">
        <div className="flex h-14 items-center justify-between gap-4">
          <h1 className="text-[18px] font-semibold tracking-[-0.02em] text-[var(--ink-primary)]">
            Integrations
          </h1>
        </div>
        <Tabs
          variant="underline"
          value={activeTab}
          onChange={(next) => router.replace(`/integrations?tab=${next}`)}
          className="border-b-0"
          items={[
            { id: "google", label: "Google Workspace" },
            { id: "external-mcp", label: "Connected MCPs" },
            { id: "googly-mcp", label: "Googly MCP" },
          ]}
        />
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-6 lg:px-8">
        <div className="mx-auto max-w-4xl">
          {activeTab === "google" && <GoogleDriveTab />}
          {activeTab === "external-mcp" && <ExternalMcpTab />}
          {activeTab === "googly-mcp" && <GooglyMcpTab />}
        </div>
      </div>
    </div>
  );
}
