"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Moon, Sun } from "lucide-react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useTheme } from "@/lib/theme";
import type { CommunityRole } from "@/lib/types";
import { COMMUNITY_ROLES } from "@/lib/utils";
import { BrandMark, Button, Input, Select, useToast } from "@/components/ui";

export default function RegisterPage() {
  const { user, loading, register } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const toast = useToast();
  const router = useRouter();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<CommunityRole>("technical");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && user) {
      router.replace("/chat");
    }
  }, [loading, user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!fullName.trim() || !email.trim() || password.length < 6) {
      setError("Complete all fields (password must be at least 6 characters).");
      return;
    }

    setSubmitting(true);
    try {
      const created = await register({
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        password,
        community_role: role,
        invite_token: null,
      });
      toast.success(
        created.is_admin
          ? "Workspace admin created"
          : `Welcome, ${created.full_name}`
      );
      router.replace("/chat");
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.detail
          : "Could not create account. Please try again.";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col bg-[var(--bg-canvas)]">
      <div className="flex items-center justify-end px-6 py-4">
        <button
          type="button"
          onClick={toggleTheme}
          aria-label="Toggle theme"
          className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
        >
          {theme === "dark" ? (
            <Sun className="h-4 w-4" />
          ) : (
            <Moon className="h-4 w-4" />
          )}
        </button>
      </div>

      <div className="flex flex-1 items-center justify-center px-4 pb-20">
        <div className="w-full max-w-[340px]">
          <div className="mb-7 flex flex-col items-start gap-3">
            <BrandMark size="lg" />
            <h1 className="text-[20px] font-semibold leading-tight tracking-[-0.02em] text-[var(--ink-primary)]">
              Create account
            </h1>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="Full name"
              type="text"
              autoComplete="name"
              placeholder="Your name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              placeholder="name@gdgkathmandu.org"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <Input
              label="Password"
              type="password"
              autoComplete="new-password"
              placeholder="At least 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <Select
              label="Role"
              value={role}
              onChange={(e) => setRole(e.target.value as CommunityRole)}
              options={COMMUNITY_ROLES.map((r) => ({
                value: r.id,
                label: r.label,
              }))}
            />

            {error && (
              <div className="rounded-[7px] border border-[var(--danger-border)] bg-[var(--danger-tint)] px-3 py-2 text-[12.5px] text-[var(--status-danger)]">
                {error}
              </div>
            )}

            <Button
              type="submit"
              variant="primary"
              size="md"
              loading={submitting}
              className="w-full"
            >
              Create account
            </Button>
          </form>

          <p className="mt-6 text-center text-[13px] text-[var(--ink-secondary)]">
            Have an account?{" "}
            <Link
              href="/login"
              className="font-medium text-[var(--accent)] hover:underline"
            >
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
