"use client";

import React, { Suspense } from "react";
import { AuthGuard } from "@/lib/auth";
import { ChatStreamProvider } from "@/lib/chat-streams";
import { SpaceProvider } from "@/lib/space";
import { AppShell } from "@/components/layout";

export default function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <AuthGuard>
      <SpaceProvider>
        <ChatStreamProvider>
          <Suspense fallback={null}>
            <AppShell>{children}</AppShell>
          </Suspense>
        </ChatStreamProvider>
      </SpaceProvider>
    </AuthGuard>
  );
}
