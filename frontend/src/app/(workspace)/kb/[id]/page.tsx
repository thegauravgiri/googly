"use client";

import React from "react";
import { useParams } from "next/navigation";
import { KnowledgeBaseWorkspace } from "@/components/kb/KnowledgeBaseWorkspace";

export default function KbDetailPage() {
  const params = useParams<{ id: string }>();
  return <KnowledgeBaseWorkspace initialDocId={params?.id} />;
}
