"use client";

import React, { useState } from "react";
import {
  ShieldCheck,
  KeyRound,
  Eye,
  EyeOff,
  Check,
  Server,
  FileCode,
  Lock,
  ExternalLink,
  Cpu,
  Database,
  ArrowRight,
  ShieldAlert,
  Sun,
  Moon,
  Laptop,
} from "lucide-react";

interface SettingsViewProps {
  reviewerKey: string;
  onUpdateReviewerKey: (key: string) => void;
  apiKeyOverride: string;
  onUpdateApiKeyOverride: (key: string) => void;
  defaultFormat: "jsonl" | "parquet";
  onUpdateDefaultFormat: (format: "jsonl" | "parquet") => void;
  health: "online" | "connecting" | "offline";
  totalRuns: number;
  theme?: "light" | "dark";
  onToggleTheme?: (e?: React.MouseEvent) => void;
}

export default function SettingsView({
  reviewerKey,
  onUpdateReviewerKey,
  apiKeyOverride,
  onUpdateApiKeyOverride,
  defaultFormat,
  onUpdateDefaultFormat,
  health,
  totalRuns,
  theme = "light",
  onToggleTheme,
}: SettingsViewProps) {
  const [localReviewerKey, setLocalReviewerKey] = useState(reviewerKey);
  const [showReviewerKey, setShowReviewerKey] = useState(false);
  const [reviewerSaved, setReviewerSaved] = useState(false);

  const [localApiKey, setLocalApiKey] = useState(apiKeyOverride);
  const [showApiKey, setShowApiKey] = useState(false);
  const [apiSaved, setApiSaved] = useState(false);

  const handleSaveReviewerKey = (e: React.FormEvent) => {
    e.preventDefault();
    onUpdateReviewerKey(localReviewerKey.trim());
    setReviewerSaved(true);
    setTimeout(() => setReviewerSaved(false), 2000);
  };

  const handleClearReviewerKey = () => {
    setLocalReviewerKey("");
    onUpdateReviewerKey("");
  };

  const handleSaveApiKey = (e: React.FormEvent) => {
    e.preventDefault();
    onUpdateApiKeyOverride(localApiKey.trim());
    setApiSaved(true);
    setTimeout(() => setApiSaved(false), 2000);
  };

  const handleClearApiKey = () => {
    setLocalApiKey("");
    onUpdateApiKeyOverride("");
  };

  return (
    <div className="w-full max-w-4xl 2xl:max-w-5xl mx-auto space-y-5 pb-20">
      {/* Page Title */}
      <div>
        <h2 className="text-xl sm:text-2xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tracking-tight">
          Settings &amp; Access Controls
        </h2>
        <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-1 leading-relaxed">
          Manage workspace themes, reviewer access, your OpenRouter session override, and export defaults.
        </p>
      </div>

      {/* Card 0: Appearance & Workspace Theme */}
      <div className="bento-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center shrink-0">
              {theme === "dark" ? <Moon className="w-5 h-5 text-indigo-300" /> : <Sun className="w-5 h-5 text-amber-500" />}
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">
                Appearance &amp; Workspace Theme
              </h3>
              <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-0.5">
                Switch between Light Airy Bento and Obsidian Midnight Dark Mode.
              </p>
            </div>
          </div>

          <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded-md border bg-white/5 border-black/[0.06] dark:border-white/10 text-zinc-600 dark:text-zinc-300 capitalize">
            {theme} MODE ACTIVE
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 pt-2 border-t border-black/[0.04] dark:border-white/[0.06]">
          {/* Light Theme Card */}
          <button
            type="button"
            onClick={(e) => {
              if (theme !== "light" && onToggleTheme) onToggleTheme(e);
            }}
            className={`bento-inner p-4 text-left transition-all cursor-pointer ${
              theme === "light"
                ? "border-[#7C69EF] ring-2 ring-[#7C69EF]/20 shadow-md"
                : "opacity-70 hover:opacity-100"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sun className="w-4 h-4 text-amber-500" />
                <span className="text-xs font-bold text-[#16161A]">Light Airy Bento</span>
              </div>
              {theme === "light" && <Check className="w-4 h-4 text-[#7C69EF]" />}
            </div>
            <p className="text-[11px] text-[#6E6E7A] mt-1.5 leading-relaxed">
              Clean white frame, pastel lavender gradients, obsidian pill buttons.
            </p>
          </button>

          {/* Dark Theme Card */}
          <button
            type="button"
            onClick={(e) => {
              if (theme !== "dark" && onToggleTheme) onToggleTheme(e);
            }}
            className={`bento-inner p-4 text-left transition-all cursor-pointer ${
              theme === "dark"
                ? "border-[#9182FF] ring-2 ring-[#9182FF]/30 shadow-md"
                : "opacity-70 hover:opacity-100"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Moon className="w-4 h-4 text-indigo-300" />
                <span className="text-xs font-bold text-[#F4F4F8]">Obsidian Midnight</span>
              </div>
              {theme === "dark" && <Check className="w-4 h-4 text-[#9182FF]" />}
            </div>
            <p className="text-[11px] text-[#A1A1B3] mt-1.5 leading-relaxed">
              Deep carbon panels, luminous periwinkle accents, high-contrast specimen slides.
            </p>
          </button>
        </div>
      </div>

      {/* Card 1: Reviewer Verification Key */}
      <div className="bento-card p-6 space-y-4">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center shrink-0">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">
                Reviewer Verification Key
              </h3>
              <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-0.5">
                Authorizes access to ground-truth answers, defect masks, and bounding boxes via <code className="font-mono text-[11px] bg-white dark:bg-white/10 px-1.5 py-0.5 rounded-md border border-black/[0.04] dark:border-white/[0.08]">X-Reviewer-Key</code>.
              </p>
            </div>
          </div>

          <span
            className={`font-mono text-[10px] font-bold px-2 py-0.5 rounded-md shrink-0 border ${
              reviewerKey ? "bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#065F46] dark:text-emerald-300 border-[#A7F3D0] dark:border-emerald-600/30" : "bg-zinc-100 dark:bg-white/10 text-zinc-600 dark:text-zinc-300 border-zinc-200 dark:border-white/10"
            }`}
          >
            {reviewerKey ? "CONFIGURED" : "LOCKED"}
          </span>
        </div>

        <form onSubmit={handleSaveReviewerKey} className="space-y-3 pt-2 border-t border-black/[0.04] dark:border-white/[0.06]">
          <div className="space-y-1.5">
            <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Reviewer Secret
            </label>
            <div className="relative">
              <input
                type={showReviewerKey ? "text" : "password"}
                placeholder="Enter authorized reviewer secret..."
                value={localReviewerKey}
                onChange={(e) => setLocalReviewerKey(e.target.value)}
                className="bento-input w-full pl-4 pr-10 py-2 text-xs font-mono"
              />
              <button
                type="button"
                onClick={() => setShowReviewerKey(!showReviewerKey)}
                className="absolute right-3 top-2.5 text-zinc-400 hover:text-black dark:hover:text-white"
                tabIndex={-1}
              >
                {showReviewerKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between pt-1">
            <div className="text-[11px] text-zinc-500">
              {reviewerSaved && (
                <span className="text-emerald-600 dark:text-emerald-400 font-semibold flex items-center gap-1">
                  <Check className="w-3.5 h-3.5" /> Key applied in memory
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              {reviewerKey && (
                <button
                  type="button"
                  onClick={handleClearReviewerKey}
                  className="btn-pill-light text-xs text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/30"
                >
                  Clear Key
                </button>
              )}
              <button
                type="submit"
                className="btn-pill-dark text-xs py-2 px-5"
              >
                Save Reviewer Key
              </button>
            </div>
          </div>
        </form>
      </div>

      {/* Card 2: Model Provider Override */}
      <div className="bento-card p-6 space-y-4">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-md bg-[#EEF2FF] dark:bg-[#1E1B4B] text-[#4F46E5] dark:text-[#818CF8] flex items-center justify-center shrink-0">
              <Cpu className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">
                OpenRouter API Key (Session Override)
              </h3>
              <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-0.5">
                Used only for OpenRouter evaluations. Direct OpenAI uses a separate server-configured OpenAI key and requires reviewer authorization; this override is never sent to OpenAI.
              </p>
            </div>
          </div>

          <span
            className={`font-mono text-[10px] font-bold px-2 py-0.5 rounded-md shrink-0 border ${
              apiKeyOverride ? "bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#065F46] dark:text-emerald-300 border-[#A7F3D0] dark:border-emerald-600/30" : "bg-zinc-100 dark:bg-white/10 text-zinc-600 dark:text-zinc-300 border-zinc-200 dark:border-white/10"
            }`}
          >
            {apiKeyOverride ? "CONFIGURED" : "NO OVERRIDE"}
          </span>
        </div>

        <form onSubmit={handleSaveApiKey} className="space-y-3 pt-2 border-t border-black/[0.04] dark:border-white/[0.06]">
          <div className="space-y-1.5">
            <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              OpenRouter API Key
            </label>
            <div className="relative">
              <input
                type={showApiKey ? "text" : "password"}
                placeholder="sk-or-v1-..."
                value={localApiKey}
                onChange={(e) => setLocalApiKey(e.target.value)}
                className="bento-input w-full pl-4 pr-10 py-2 text-xs font-mono"
              />
              <button
                type="button"
                onClick={() => setShowApiKey(!showApiKey)}
                className="absolute right-3 top-2.5 text-zinc-400 hover:text-black dark:hover:text-white"
                tabIndex={-1}
              >
                {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">
              Kept strictly in React memory for this active page session. Never persisted to browser storage, database, or source control.
            </p>
          </div>

          <div className="flex items-center justify-between pt-1">
            <div className="text-[11px] text-zinc-500">
              {apiSaved && (
                <span className="text-emerald-600 dark:text-emerald-400 font-semibold flex items-center gap-1">
                  <Check className="w-3.5 h-3.5" /> Token applied in memory
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              {apiKeyOverride && (
                <button
                  type="button"
                  onClick={handleClearApiKey}
                  className="btn-pill-light text-xs text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/30"
                >
                  Clear Override
                </button>
              )}
              <button
                type="submit"
                className="btn-pill-dark text-xs py-2 px-5"
              >
                Save Override
              </button>
            </div>
          </div>
        </form>
      </div>

      {/* Card 3: Export & Serialization Preferences */}
      <div className="bento-card p-6 space-y-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-md bg-[#FEF3C7] dark:bg-amber-950/40 text-[#D97706] dark:text-amber-400 flex items-center justify-center shrink-0">
            <FileCode className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">
              Dataset Serialization Defaults
            </h3>
            <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-0.5">
              Choose the primary container format when exporting synthetic benchmark corpora.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-black/[0.04] dark:border-white/[0.06]">
          <button
            type="button"
            onClick={() => onUpdateDefaultFormat("jsonl")}
            className={`bento-inner p-4 text-left transition-all ${
              defaultFormat === "jsonl"
                ? "border-[#7C69EF] dark:border-[#9182FF] ring-2 ring-[#7C69EF]/20"
                : "hover:border-zinc-300 dark:hover:border-zinc-700"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">
                JSON Lines (.jsonl)
              </span>
              {defaultFormat === "jsonl" && (
                <span className="w-2.5 h-2.5 rounded-full bg-[#7C69EF] dark:bg-[#9182FF]" />
              )}
            </div>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] mt-1.5 leading-relaxed">
              Standard line-delimited JSON. Best for streaming, quick inspection, and standard HuggingFace/LLM training pipelines.
            </p>
          </button>

          <button
            type="button"
            onClick={() => onUpdateDefaultFormat("parquet")}
            className={`bento-inner p-4 text-left transition-all ${
              defaultFormat === "parquet"
                ? "border-[#7C69EF] dark:border-[#9182FF] ring-2 ring-[#7C69EF]/20"
                : "hover:border-zinc-300 dark:hover:border-zinc-700"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">
                Apache Parquet (.parquet)
              </span>
              {defaultFormat === "parquet" && (
                <span className="w-2.5 h-2.5 rounded-full bg-[#7C69EF] dark:bg-[#9182FF]" />
              )}
            </div>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] mt-1.5 leading-relaxed">
              Columnar compressed binary format. Best for large-scale analytical benchmarks, Polars, DuckDB, and fast PyTorch dataloaders.
            </p>
          </button>
        </div>
      </div>

      {/* Card 4: Security & Physical Isolation Posture */}
      <div className="bento-card p-6 space-y-3">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-md bg-zinc-200/80 dark:bg-white/10 text-zinc-700 dark:text-zinc-300 flex items-center justify-center shrink-0">
            <Lock className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">
              Security &amp; Anti-Leakage Posture
            </h3>
            <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-0.5">
              Enforced invariants ensuring multimodal benchmarks cannot leak answers into evaluated models.
            </p>
          </div>
        </div>

        <div className="bento-inner p-4 space-y-2.5 text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">
          <div className="flex items-start gap-2.5">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
            <span>
              <strong className="text-[#16161A] dark:text-[#F4F4F8]">Public Endpoint Sanitization:</strong> Public tasks APIs (<code className="font-mono text-[11px] bg-zinc-100 dark:bg-white/10 px-1 py-0.5 rounded">/tasks</code>, <code className="font-mono text-[11px] bg-zinc-100 dark:bg-white/10 px-1 py-0.5 rounded">/public</code>) completely strip reference answers and oracle inputs.
            </span>
          </div>
          <div className="flex items-start gap-2.5">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
            <span>
              <strong className="text-[#16161A] dark:text-[#F4F4F8]">Deterministic Synthesis:</strong> Challenge images are generated in memory without external cloud dependencies.
            </span>
          </div>
          <div className="flex items-start gap-2.5">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
            <span>
              <strong className="text-[#16161A] dark:text-[#F4F4F8]">In-Memory Keys:</strong> Credentials stay strictly in React memory and are cleared immediately upon page reload or tab close; never persisted to <code className="font-mono text-[11px] bg-zinc-100 dark:bg-white/10 px-1 py-0.5 rounded">sessionStorage</code> or <code className="font-mono text-[11px] bg-zinc-100 dark:bg-white/10 px-1 py-0.5 rounded">localStorage</code>.
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
