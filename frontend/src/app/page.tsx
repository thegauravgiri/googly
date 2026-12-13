"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { BrandMark } from "@/components/ui";

export default function RootRedirectPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (user) {
      router.replace("/chat");
    } else {
      router.replace("/login");
    }
  }, [loading, user, router]);

  return (
    <div className="flex h-screen w-full items-center justify-center bg-[var(--bg-canvas)]">
      <div className="flex flex-col items-center gap-3">
        <BrandMark size="lg" />
        <p className="text-[13px] text-[var(--ink-secondary)]">
          Loading...
        </p>
      </div>
    </div>
  );
}
