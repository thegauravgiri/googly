"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AlertCircle, Moon, Sun } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useTheme } from "@/lib/theme";
import type { InviteVerifyOut } from "@/lib/types";
import { getRoleMeta } from "@/lib/utils";
import { BrandMark, Button, Input, Skeleton, useToast } from "@/components/ui";

export default function InviteAcceptancePage() {
  const params = useParams<{ token: string }>();
  const token = params?.token || "";
  const router = useRouter();
  const { register } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const toast = useToast();

  const [invite, setInvite] = useState<InviteVerifyOut | null>(null);
  const [verifying, setVerifying] = useState(true);
  const [verifyError, setVerifyError] = useState<string | null>(null);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    setVerifying(true);
    setVerifyError(null);
    api.invites
      .verify(token)
      .then((res) => {
        if (cancelled) return;
        setInvite(res);
        if (res.email) {
          setEmail(res.email);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        setVerifyError(
          err instanceof ApiError
            ? err.detail
            : "This invite link is invalid or expired."
        );
      })
      .finally(() => {
        if (!cancelled) setVerifying(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const handleJoin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!invite) return;
    setSubmitError(null);
    if (!fullName.trim() || !email.trim() || password.length < 6) {
      setSubmitError(
        "Complete all fields (password must be at least 6 characters)."
      );
      return;
    }

    setSubmitting(true);
    try {
      const user = await register({
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        password,
        community_role: invite.community_role,
        invite_token: token,
      });
      toast.success(
        `Joined ${invite.workspace_name}`,
        `Welcome, ${user.full_name}`
      );
      router.replace("/chat");
    } catch (err) {
      setSubmitError(
        err instanceof ApiError
          ? err.detail
          : "Could not accept invite. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const roleLabel = invite ? getRoleMeta(invite.community_role).label : "";
  const expiresLabel = invite
    ? new Date(invite.expires_at).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
      })
    : "";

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
          {verifying ? (
            <div className="space-y-4">
              <Skeleton className="h-7 w-7 rounded-full" />
              <Skeleton className="h-6 w-2/3" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
            </div>
          ) : verifyError || !invite ? (
            <div className="text-center">
              <AlertCircle className="mx-auto mb-3 h-6 w-6 text-[var(--status-danger)]" />
              <h1 className="text-[18px] font-semibold text-[var(--ink-primary)]">
                Invite unavailable
              </h1>
              <p className="mt-1.5 text-[13px] text-[var(--ink-secondary)]">
                {verifyError || "This invite could not be verified."}
              </p>
              <div className="mt-5">
                <Link href="/login">
                  <Button variant="primary">Sign in</Button>
                </Link>
              </div>
            </div>
          ) : (
            <>
              <div className="mb-7 flex flex-col items-start gap-2.5">
                <BrandMark size="lg" />
                <div>
                  <h1 className="text-[20px] font-semibold leading-tight tracking-[-0.02em] text-[var(--ink-primary)]">
                    Join {invite.workspace_name}
                  </h1>
                  <p className="mt-1 text-[13px] text-[var(--ink-secondary)] tabular-nums">
                    {invite.invited_by_name
                      ? `Invited by ${invite.invited_by_name} as ${roleLabel}`
                      : roleLabel}
                    {expiresLabel ? ` · Expires ${expiresLabel}` : ""}
                  </p>
                </div>
              </div>

              <form onSubmit={handleJoin} className="space-y-4">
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
                  disabled={Boolean(invite.email)}
                  hint={invite.email ? "Locked to invite" : undefined}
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

                {submitError && (
                  <div className="rounded-[7px] border border-[var(--danger-border)] bg-[var(--danger-tint)] px-3 py-2 text-[12.5px] text-[var(--status-danger)]">
                    {submitError}
                  </div>
                )}

                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  loading={submitting}
                  className="w-full"
                >
                  Join workspace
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
            </>
          )}
        </div>
      </div>
    </div>
  );
}
