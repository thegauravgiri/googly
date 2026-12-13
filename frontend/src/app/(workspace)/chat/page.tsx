"use client";

import React, { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { ChatWorkspace } from "@/components/chat";

function NewChatInner() {
  const searchParams = useSearchParams();
  const initialSkillId = searchParams.get("skill");
  const initialPrompt = searchParams.get("prompt");

  return (
    <ChatWorkspace
      initialSkillId={initialSkillId}
      initialPrompt={initialPrompt}
    />
  );
}

export default function NewChatPage() {
  return (
    <Suspense fallback={null}>
      <NewChatInner />
    </Suspense>
  );
}
