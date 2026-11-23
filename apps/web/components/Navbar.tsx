"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Menu,
  RotateCw,
  KeyRound,
  ShieldCheck,
  ShieldAlert,
  ChevronDown,
  Database,
  X,
  Lock,
  Unlock,
  Check,
  Sun,
  Moon,
} from "lucide-react";
import { RunSummary } from "../lib/api";
import { NavViewId } from "./Sidebar";

interface NavbarProps {
  activeView: NavViewId;
  onOpenMobileSidebar: () => void;
  runs: RunSummary[];
  selectedRunId: string | null;
  onSelectRunId: (runId: string) => void;
  onRefreshRuns: () => Promise<void>;
  reviewerKey: string;
  onUpdateReviewerKey: (key: string) => void;
  health: "online" | "connecting" | "offline";
  isRefreshingRuns?: boolean;
  theme?: "light" | "dark";
  onToggleTheme?: (e?: React.MouseEvent) => void;
}

const VIEW_METADATA: Record<NavViewId, { title: string; subtitle: string }> = {
  dashboard: { title: "Dashboard", subtitle: "Operational metrics & run telemetry" },
  generator: { title: "Generate Dataset", subtitle: "Procedural synthesis & multi-family benchmark generator" },
  explorer: { title: "Dataset Explorer", subtitle: "Verification grid, challenge cards & reviewer inspection" },
  evaluation: { title: "Model Evaluation", subtitle: "Multimodal benchmark runner & frontier model testing" },
  results: { title: "Results & Analysis", subtitle: "Accuracy curves, failure taxonomy & prediction inspector" },
  settings: { title: "Settings", subtitle: "Security keys, serialization defaults & session config" },
};

export default function Navbar({
  activeView,
  onOpenMobileSidebar,
  runs,
  selectedRunId,
  onSelectRunId,
  onRefreshRuns,
  reviewerKey,
  onUpdateReviewerKey,
  health,
  isRefreshingRuns = false,
  theme = "light",
  onToggleTheme,
}: NavbarProps) {
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [tempKeyInput, setTempKeyInput] = useState("");

  const currentMeta = VIEW_METADATA[activeView] || { title: "Dashboard", subtitle: "Command Center" };

  const handleOpenKeyModal = () => {
    setTempKeyInput(reviewerKey);
    setShowKeyModal(true);
  };

  const handleSaveKey = (e: React.FormEvent) => {
    e.preventDefault();
    onUpdateReviewerKey(tempKeyInput.trim());
    setShowKeyModal(false);
  };

  const handleClearKey = () => {
    setTempKeyInput("");
    onUpdateReviewerKey("");
    setShowKeyModal(false);
  };

  const formatRunLabel = (r: RunSummary) => {
    const familyName = r.family ? r.family.replace(/_/g, " ") : "run";
    const count = r.total_accepted || r.total_generated || 0;
    const shortId = r.run_id.length > 10 ? r.run_id.slice(-6) : r.run_id;
    return `${familyName} · ${count} tasks (#${shortId})`;
  };

  return (
    <>
      <header data-testid="workspace-header" className="min-h-14 px-3 sm:px-6 py-2 sm:py-0 sm:h-14 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-2 sm:gap-4 border-b border-black/[0.04] dark:border-white/[0.06] bg-white/70 dark:bg-[#14141C]/70 backdrop-blur-md rounded-t-2xl select-none shrink-0">
        {/* Left: Mobile hamburger & Clean page title */}
        <div className="flex flex-1 items-center gap-3 min-w-0">
          <button
            onClick={onOpenMobileSidebar}
            className="lg:hidden w-11 h-11 shrink-0 sm:w-9 sm:h-9 rounded-md bg-[#F4F4F9] dark:bg-[#1C1C26] text-zinc-600 dark:text-zinc-300 hover:text-black dark:hover:text-white transition flex items-center justify-center"
            aria-label="Open navigation menu"
          >
            <Menu className="w-4 h-4" />
          </button>

          <div className="min-w-0">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={activeView}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                className="min-w-0"
              >
                <h1 className="font-display text-lg font-semibold tracking-[-0.015em] text-[#16161A] dark:text-[#F4F4F8] truncate flex items-center gap-2">
                  <span>{currentMeta.title}</span>
                </h1>
              </motion.div>
            </AnimatePresence>
          </div>
        </div>

        {/* Right: Sharp Run Selector dropdown + Refresh button + Theme Toggle + Reviewer Key pill */}
        <div className="flex items-center gap-2 sm:gap-2.5 min-w-0 sm:shrink-0">
          {/* Clean Sharp Run Selector Dropdown */}
          <div className="relative flex flex-1 min-w-0 sm:flex-none items-center">
            {runs.length === 0 ? (
              <div className="h-11 sm:h-9 px-3.5 rounded-md bg-[#F4F4F9] dark:bg-[#1C1C26] text-zinc-500 text-xs font-medium flex items-center gap-2 border border-black/[0.04] dark:border-white/[0.06]">
                <Database className="w-3.5 h-3.5 text-zinc-400" />
                <span className="hidden sm:inline">No runs yet</span>
              </div>
            ) : (
              <div className="relative inline-flex items-center w-full min-w-0">
                <select
                  value={selectedRunId || ""}
                  onChange={(e) => onSelectRunId(e.target.value)}
                  className="h-11 sm:h-9 w-full min-w-0 pl-8 pr-7 rounded-md bg-[#F4F4F9] dark:bg-[#1C1C26] hover:bg-[#EEEEF5] dark:hover:bg-[#242434] border border-black/[0.04] dark:border-white/[0.08] text-xs font-semibold text-[#16161A] dark:text-[#F4F4F8] focus:outline-none focus:ring-2 focus:ring-[#7C69EF]/20 transition appearance-none cursor-pointer sm:max-w-[260px] truncate"
                  title="Select active benchmark run"
                  aria-label="Select active benchmark run"
                >
                  {runs.map((r) => (
                    <option
                      key={r.run_id}
                      value={r.run_id}
                      className="bg-white dark:bg-[#1C1C26] text-zinc-900 dark:text-zinc-100"
                    >
                      {formatRunLabel(r)}
                    </option>
                  ))}
                </select>
                <Database className="w-3.5 h-3.5 text-[#7C69EF] dark:text-[#9182FF] absolute left-3 pointer-events-none" />
                <ChevronDown className="w-3.5 h-3.5 text-zinc-400 absolute right-2.5 pointer-events-none" />
              </div>
            )}
          </div>

          {/* Clean Sharp Refresh Button */}
          <button
            onClick={() => onRefreshRuns()}
            disabled={isRefreshingRuns}
            className="w-11 h-11 sm:w-9 sm:h-9 shrink-0 rounded-md bg-[#F4F4F9] dark:bg-[#1C1C26] hover:bg-[#EEEEF5] dark:hover:bg-[#242434] border border-black/[0.04] dark:border-white/[0.08] flex items-center justify-center text-zinc-600 dark:text-zinc-300 hover:text-black dark:hover:text-white transition disabled:opacity-40 cursor-pointer"
            title="Refresh runs from backend"
            aria-label="Refresh runs"
          >
            <RotateCw className={`w-3.5 h-3.5 ${isRefreshingRuns ? "animate-spin text-[#7C69EF] dark:text-[#9182FF]" : ""}`} />
          </button>

          {/* Theme Toggle Button with Animated Sun / Moon */}
          {onToggleTheme && (
            <button
              onClick={(e) => onToggleTheme(e)}
              className="w-11 h-11 sm:w-9 sm:h-9 shrink-0 rounded-md bg-[#F4F4F9] dark:bg-[#1C1C26] hover:bg-[#EEEEF5] dark:hover:bg-[#242434] border border-black/[0.04] dark:border-white/[0.08] flex items-center justify-center text-zinc-600 dark:text-zinc-300 hover:text-black dark:hover:text-white transition cursor-pointer"
              title={`Switch to ${theme === "dark" ? "Light" : "Dark"} mode`}
              aria-label="Toggle dark mode"
            >
              {theme === "dark" ? (
                <Sun className="w-4 h-4 text-amber-300 animate-spin-once" />
              ) : (
                <Moon className="w-4 h-4 text-indigo-400 animate-spin-once" />
              )}
            </button>
          )}

          {/* Reviewer Key Button Badge */}
          <button
            onClick={handleOpenKeyModal}
            className={`w-11 h-11 sm:w-auto sm:h-9 sm:px-3 shrink-0 rounded-md text-xs font-semibold flex items-center justify-center gap-2 transition cursor-pointer border ${
              reviewerKey
                ? "bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#065F46] dark:text-emerald-300 border-[#A7F3D0] dark:border-emerald-600/30 hover:bg-[#D1FAE5]"
                : "bg-[#F4F4F9] dark:bg-[#1C1C26] text-zinc-600 dark:text-zinc-300 border-black/[0.04] dark:border-white/[0.08] hover:bg-[#EEEEF5] dark:hover:bg-[#242434]"
            }`}
            title="Configure human reviewer key for ground truth answer inspection"
            aria-label="Configure reviewer key"
          >
            {reviewerKey ? (
              <>
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                <span className="hidden sm:inline">Reviewer Key</span>
                <span className="hidden sm:inline text-[10px] font-mono font-bold text-emerald-700 dark:text-emerald-300 bg-emerald-100/80 dark:bg-emerald-900/40 px-1.5 py-0.5 rounded-md">
                  SET
                </span>
              </>
            ) : (
              <>
                <ShieldAlert className="w-3.5 h-3.5 text-zinc-400" />
                <span className="hidden sm:inline">Reviewer Key</span>
                <span className="hidden sm:inline text-[10px] font-mono text-zinc-500 bg-zinc-200/60 dark:bg-zinc-800 px-1.5 py-0.5 rounded-md">
                  LOCKED
                </span>
              </>
            )}
          </button>
        </div>
      </header>

      {/* Reviewer Key Modal with Frosted Backdrop & Sharp Sheet */}
      {showKeyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-fadeIn">
          <div
            className="w-full max-w-md bg-white dark:bg-[#161622] rounded-lg shadow-2xl p-6 border border-black/[0.06] dark:border-white/[0.1] space-y-5 animate-scaleUp"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-zinc-100 dark:border-white/10">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center">
                  <KeyRound className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Reviewer Verification Key</h3>
                  <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Unlocks ground-truth answers &amp; defect bounding boxes</p>
                </div>
              </div>
              <button
                onClick={() => setShowKeyModal(false)}
                className="w-7 h-7 rounded-md bg-[#F4F4F9] dark:bg-[#1C1C26] text-zinc-400 hover:text-black dark:hover:text-white flex items-center justify-center transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveKey} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 flex items-center justify-between">
                  <span>Secret Key Token</span>
                  <span className="text-[10px] font-mono text-zinc-400">Header: X-Reviewer-Key</span>
                </label>
                <input
                  type="password"
                  value={tempKeyInput}
                  onChange={(e) => setTempKeyInput(e.target.value)}
                  placeholder="Enter secret reviewer key..."
                  className="bento-input w-full h-10 px-4 text-xs font-mono"
                  autoFocus
                />
                <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
                  Use the reviewer key configured for your backend session. There is no default key. Access is verified by the server when a protected operation is requested.
                </p>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                {reviewerKey && (
                  <button
                    type="button"
                    onClick={handleClearKey}
                    className="px-3 py-1.5 rounded-md text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30 transition"
                  >
                    Clear Key
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setShowKeyModal(false)}
                  className="btn-pill-light"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn-pill-dark"
                >
                  Save &amp; Unlock
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
