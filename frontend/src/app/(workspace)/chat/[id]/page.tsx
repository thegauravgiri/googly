"use client";

import React from "react";
import { useParams } from "next/navigation";
import { ChatWorkspace } from "@/components/chat";

export default function ActiveChatPage() {
  const params = useParams<{ id: string }>();
  const chatId = params?.id;

  return <ChatWorkspace key={chatId} chatId={chatId} />;
}
