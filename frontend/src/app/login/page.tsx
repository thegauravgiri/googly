"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Moon, Sun } from "lucide-react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { googleSignInEnabled } from "@/lib/firebase";
import { useTheme } from "@/lib/theme";
import { BrandMark, Button, Input, useToast } from "@/components/ui";

function LoginForm() {
  const { user, loading, login, loginWithGoogle } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const toast = useToast();
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextUrl = searchParams.get("next") || "/chat";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && user) {
      router.replace(nextUrl);
    }
  }, [loading, user, router, nextUrl]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setSubmitting(true);
    try {
      const signedIn = await login({
        email: email.trim().toLowerCase(),
        password,
      });
      toast.success(`Welcome back, ${signedIn.full_name}`);
      router.replace(nextUrl);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.detail
          : "Unable to sign in. Check your credentials.";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogle = async () => {
    setError(null);
    setSubmitting(true);
    try {
      const signedIn = await loginWithGoogle();
      toast.success(`Welcome, ${signedIn.full_name}`);
      router.replace(nextUrl);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Google sign-in was cancelled or failed.",
      );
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
              Sign in to Googly
            </h1>
          </div>

          {googleSignInEnabled && (
            <>
              <Button
                type="button"
                variant="secondary"
                size="md"
                loading={submitting}
                onClick={handleGoogle}
                className="mb-4 w-full"
              >
                Continue with Google
              </Button>
              <div className="mb-4 text-center text-[12px] text-[var(--ink-muted)]">
                or use email
              </div>
            </>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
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
              autoComplete="current-password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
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
              Sign in
            </Button>
          </form>

          <p className="mt-6 text-center text-[13px] text-[var(--ink-secondary)]">
            No account?{" "}
            <Link
              href="/register"
              className="font-medium text-[var(--accent)] hover:underline"
            >
              Create one
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}
