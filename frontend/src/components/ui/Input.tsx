"use client";

import React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

export interface InputProps
  extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  hint?: string;
  error?: string;
  leftIcon?: React.ReactNode;
  rightSlot?: React.ReactNode;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  (
    { className, label, hint, error, leftIcon, rightSlot, id, ...props },
    ref
  ) => {
    const inputId =
      id ||
      (label ? `input-${label.toLowerCase().replace(/\s+/g, "-")}` : undefined);
    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="text-[13px] font-medium text-[var(--ink-primary)]"
          >
            {label}
          </label>
        )}
        <div className="relative flex items-center">
          {leftIcon && (
            <span className="pointer-events-none absolute left-3 text-[var(--ink-muted)] flex items-center">
              {leftIcon}
            </span>
          )}
          <input
            ref={ref}
            id={inputId}
            className={cn(
              "h-9 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[13px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] transition-colors hover:border-[var(--border-strong)] focus:border-[var(--accent)] disabled:opacity-50 disabled:cursor-not-allowed",
              leftIcon && "pl-9",
              rightSlot && "pr-9",
              error && "border-[var(--status-danger)] focus:border-[var(--status-danger)]",
              className
            )}
            {...props}
          />
          {rightSlot && (
            <span className="absolute right-2.5 flex items-center">
              {rightSlot}
            </span>
          )}
        </div>
        {error ? (
          <p className="text-[12px] text-[var(--status-danger)]">{error}</p>
        ) : hint ? (
          <p className="text-[12px] text-[var(--ink-muted)]">{hint}</p>
        ) : null}
      </div>
    );
  }
);
Input.displayName = "Input";

export interface TextareaProps
  extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  hint?: string;
  error?: string;
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className, label, hint, error, id, ...props }, ref) => {
    const inputId =
      id ||
      (label
        ? `textarea-${label.toLowerCase().replace(/\s+/g, "-")}`
        : undefined);
    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="text-[13px] font-medium text-[var(--ink-primary)]"
          >
            {label}
          </label>
        )}
        <textarea
          ref={ref}
          id={inputId}
          className={cn(
            "min-h-[84px] w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-2 text-[13px] leading-relaxed text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] transition-colors hover:border-[var(--border-strong)] focus:border-[var(--accent)] disabled:opacity-50 disabled:cursor-not-allowed",
            error && "border-[var(--status-danger)] focus:border-[var(--status-danger)]",
            className
          )}
          {...props}
        />
        {error ? (
          <p className="text-[12px] text-[var(--status-danger)]">{error}</p>
        ) : hint ? (
          <p className="text-[12px] text-[var(--ink-muted)]">{hint}</p>
        ) : null}
      </div>
    );
  }
);
Textarea.displayName = "Textarea";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps
  extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  hint?: string;
  error?: string;
  options?: SelectOption[];
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  (
    { className, label, hint, error, options, children, id, ...props },
    ref
  ) => {
    const selectId =
      id ||
      (label ? `select-${label.toLowerCase().replace(/\s+/g, "-")}` : undefined);
    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label
            htmlFor={selectId}
            className="text-[13px] font-medium text-[var(--ink-primary)]"
          >
            {label}
          </label>
        )}
        <div className="relative flex items-center">
          <select
            ref={ref}
            id={selectId}
            className={cn(
              "h-9 w-full appearance-none rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-3 pr-8 text-[13px] text-[var(--ink-primary)] transition-colors hover:border-[var(--border-strong)] focus:border-[var(--accent)] disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer",
              error && "border-[var(--status-danger)]",
              className
            )}
            {...props}
          >
            {options
              ? options.map((opt) => (
                  <option
                    key={opt.value}
                    value={opt.value}
                    disabled={opt.disabled}
                  >
                    {opt.label}
                  </option>
                ))
              : children}
          </select>
          <ChevronDown className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-[var(--ink-muted)]" />
        </div>
        {error ? (
          <p className="text-[12px] text-[var(--status-danger)]">{error}</p>
        ) : hint ? (
          <p className="text-[12px] text-[var(--ink-muted)]">{hint}</p>
        ) : null}
      </div>
    );
  }
);
Select.displayName = "Select";
