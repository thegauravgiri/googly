"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function ReferencesDirectPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/memory?tab=references");
  }, [router]);
  return null;
}
