"use client";

import React, { Suspense } from "react";
import { AuthGuard } from "@/lib/auth";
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
        <Suspense fallback={null}>
          <AppShell>{children}</AppShell>
        </Suspense>
      </SpaceProvider>
    </AuthGuard>
  );
}
