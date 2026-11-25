"use client";

import React, { useEffect, useState, useCallback, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import Sidebar, { NavViewId } from "../components/Sidebar";
import Navbar from "../components/Navbar";
import SettingsView from "../components/SettingsView";
import GeneratorView from "../components/GeneratorView";
import ExplorerView from "../components/ExplorerView";
import EvaluationView from "../components/EvaluationView";
import ResultsView from "../components/ResultsView";
import DashboardView from "../components/DashboardView";
import {
  fetchHealth,
  fetchRuns,
  RunSummary,
} from "../lib/api";

const REVIEWER_KEY_STORAGE = "visiproof_reviewer_key";
const API_KEY_STORAGE = "visiproof_openrouter_key";
const FORMAT_STORAGE = "visiproof_default_format";
const THEME_STORAGE = "visiproof_theme";
const RUN_STORAGE = "visiproof_selected_run";

export default function MainPage() {
  const [activeView, setActiveView] = useState<NavViewId>("dashboard");
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [theme, setTheme] = useState<"light" | "dark">("light");

  // Lifted Shared State
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [isRefreshingRuns, setIsRefreshingRuns] = useState(false);
  const [health, setHealth] = useState<"online" | "connecting" | "offline">("connecting");
  const [reviewerKey, setReviewerKey] = useState<string>("");
  const [apiKeyOverride, setApiKeyOverride] = useState<string>("");
  const [defaultFormat, setDefaultFormat] = useState<"jsonl" | "parquet">("jsonl");
  const [activeEvaluationId, setActiveEvaluationId] = useState<string | null>(null);

  // Main scrollable workspace container ref
  const mainRef = useRef<HTMLElement>(null);

  // Smoothly scroll workspace container back to top: 0 when activeView changes
  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0, behavior: "smooth" });
  }, [activeView]);

  // Initialize theme from localStorage or system preference
  useEffect(() => {
    try {
      const storedTheme = localStorage.getItem(THEME_STORAGE) as "light" | "dark" | null;
      if (storedTheme === "light" || storedTheme === "dark") {
        setTheme(storedTheme);
        if (storedTheme === "dark") {
          document.documentElement.classList.add("dark");
          document.documentElement.setAttribute("data-theme", "dark");
        } else {
          document.documentElement.classList.remove("dark");
          document.documentElement.setAttribute("data-theme", "light");
        }
      } else {
        const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
        const initial = prefersDark ? "dark" : "light";
        setTheme(initial);
        if (prefersDark) {
          document.documentElement.classList.add("dark");
          document.documentElement.setAttribute("data-theme", "dark");
        }
      }
    } catch {}
  }, []);

  // Buttery-smooth View Transitions API Theme Switcher with circular expansion
  const toggleTheme = useCallback((e?: React.MouseEvent) => {
    if (typeof window === "undefined" || typeof document === "undefined") return;

    const nextTheme: "light" | "dark" = theme === "dark" ? "light" : "dark";
    const isDark = nextTheme === "dark";
    const doc = document;
    const hasViewTransition = typeof (doc as any).startViewTransition === "function";

    if (hasViewTransition) {
      const x = e ? e.clientX : window.innerWidth / 2;
      const y = e ? e.clientY : window.innerHeight / 2;
      const endRadius = Math.hypot(
        Math.max(x, window.innerWidth - x),
        Math.max(y, window.innerHeight - y)
      );

      const transition = (doc as any).startViewTransition(() => {
        if (isDark) {
          doc.documentElement.classList.add("dark");
          doc.documentElement.setAttribute("data-theme", "dark");
        } else {
          doc.documentElement.classList.remove("dark");
          doc.documentElement.setAttribute("data-theme", "light");
        }
        setTheme(nextTheme);
        try {
          localStorage.setItem(THEME_STORAGE, nextTheme);
        } catch {}
      });

      transition.ready.then(() => {
        doc.documentElement.animate(
          {
            clipPath: [
              `circle(0px at ${x}px ${y}px)`,
              `circle(${endRadius}px at ${x}px ${y}px)`,
            ],
          },
          {
            duration: 480,
            easing: "cubic-bezier(0.22, 1, 0.36, 1)",
            pseudoElement: "::view-transition-new(root)",
          }
        );
      });
    } else {
      // Fallback transition class
      doc.documentElement.classList.add("theme-transitioning");
      if (isDark) {
        doc.documentElement.classList.add("dark");
        doc.documentElement.setAttribute("data-theme", "dark");
      } else {
        doc.documentElement.classList.remove("dark");
        doc.documentElement.setAttribute("data-theme", "light");
      }
      setTheme(nextTheme);
      try {
        localStorage.setItem(THEME_STORAGE, nextTheme);
      } catch {}
      setTimeout(() => {
        doc.documentElement.classList.remove("theme-transitioning");
      }, 350);
    }
  }, [theme]);

  // Load session storage settings on mount
  useEffect(() => {
    try {
      const storedReviewerKey = sessionStorage.getItem(REVIEWER_KEY_STORAGE);
      if (storedReviewerKey) setReviewerKey(storedReviewerKey);

      const storedApiKey = sessionStorage.getItem(API_KEY_STORAGE);
      if (storedApiKey) setApiKeyOverride(storedApiKey);

      const storedFormat = sessionStorage.getItem(FORMAT_STORAGE) as "jsonl" | "parquet" | null;
      if (storedFormat === "jsonl" || storedFormat === "parquet") {
        setDefaultFormat(storedFormat);
      }
      const storedRun = sessionStorage.getItem(RUN_STORAGE);
      if (storedRun) setSelectedRunId(storedRun);
    } catch {}
  }, []);

  useEffect(() => {
    setActiveEvaluationId(null);
    if (selectedRunId) {
      try { sessionStorage.setItem(RUN_STORAGE, selectedRunId); } catch {}
    }
  }, [selectedRunId]);

  const handleUpdateReviewerKey = useCallback((key: string) => {
    setReviewerKey(key);
    try {
      if (key) {
        sessionStorage.setItem(REVIEWER_KEY_STORAGE, key);
      } else {
        sessionStorage.removeItem(REVIEWER_KEY_STORAGE);
      }
    } catch {}
  }, []);

  const handleUpdateApiKeyOverride = useCallback((key: string) => {
    setApiKeyOverride(key);
    try {
      if (key) {
        sessionStorage.setItem(API_KEY_STORAGE, key);
      } else {
        sessionStorage.removeItem(API_KEY_STORAGE);
      }
    } catch {}
  }, []);

  const handleUpdateDefaultFormat = useCallback((format: "jsonl" | "parquet") => {
    setDefaultFormat(format);
    try {
      sessionStorage.setItem(FORMAT_STORAGE, format);
    } catch {}
  }, []);

  const checkHealth = useCallback(async () => {
    try {
      await fetchHealth();
      setHealth("online");
    } catch {
      setHealth("offline");
    }
  }, []);

  const refreshRuns = useCallback(async () => {
    setIsRefreshingRuns(true);
    try {
      const list = await fetchRuns();
      setRuns(list);
      setSelectedRunId(prev => list.some(run => run.run_id === prev) ? prev : list[0]?.run_id ?? null);
      if (list.length === 0) {
        try { sessionStorage.removeItem(RUN_STORAGE); } catch {}
      }
    } catch {
    } finally {
      setIsRefreshingRuns(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
    refreshRuns();
    const interval = setInterval(checkHealth, 30000);
    return () => clearInterval(interval);
  }, [checkHealth, refreshRuns]);

  return (
    <div className="h-screen w-screen overflow-hidden flex bg-[var(--bg-outer)] p-2 sm:p-3 lg:p-3.5 gap-3 lg:gap-3.5 relative select-none">
      {/* Detached Floating Dark Pill Rail */}
      <Sidebar
        activeView={activeView}
        onViewChange={(v) => setActiveView(v)}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        health={health}
        runsCount={runs.length}
        reviewerKey={reviewerKey}
        theme={theme}
        onToggleTheme={toggleTheme}
      />

      {/* Main Bento Workspace Canvas */}
      <div className="flex-1 flex flex-col h-full min-w-0 overflow-hidden bg-[var(--bg-workspace)] rounded-2xl border border-black/[0.05] dark:border-white/[0.08] shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
        {/* Top Airy Inline Navbar */}
        <Navbar
          activeView={activeView}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
          runs={runs}
          selectedRunId={selectedRunId}
          onSelectRunId={(id) => setSelectedRunId(id)}
          onRefreshRuns={refreshRuns}
          reviewerKey={reviewerKey}
          onUpdateReviewerKey={handleUpdateReviewerKey}
          health={health}
          isRefreshingRuns={isRefreshingRuns}
          theme={theme}
          onToggleTheme={toggleTheme}
        />

        {/* Scrollable Bento Workspace View Container */}
        <main
          ref={mainRef}
          className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 2xl:px-10 py-5 sm:py-6"
        >
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={activeView}
              initial={{ opacity: 0, y: 12, scale: 0.992 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -8, scale: 0.995 }}
              transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
              className="w-full"
            >
              {activeView === "dashboard" && (
                <DashboardView
                  runs={runs}
                  selectedRunId={selectedRunId}
                  onSelectRunId={(id) => setSelectedRunId(id)}
                  onNavigate={(v) => setActiveView(v)}
                  onRefreshRuns={refreshRuns}
                  reviewerKey={reviewerKey}
                />
              )}

              {activeView === "generator" && (
                <GeneratorView
                  onSuccess={(newRunId) => {
                    setSelectedRunId(newRunId);
                  }}
                  onNavigateToExplorer={() => setActiveView("explorer")}
                  defaultFormat={defaultFormat}
                  onRefreshRuns={refreshRuns}
                />
              )}

              {activeView === "explorer" && (
                <ExplorerView
                  selectedRunId={selectedRunId}
                  onOpenGenerator={() => setActiveView("generator")}
                  reviewerKey={reviewerKey}
                  onUpdateReviewerKey={handleUpdateReviewerKey}
                />
              )}

              {activeView === "evaluation" && (
                <EvaluationView
                  selectedRunId={selectedRunId}
                  runs={runs}
                  apiKeyOverride={apiKeyOverride}
                  reviewerKey={reviewerKey}
                  onNavigateToResults={(evalId) => {
                    setActiveEvaluationId(evalId);
                    setActiveView("results");
                  }}
                  onOpenGenerator={() => setActiveView("generator")}
                />
              )}

              {activeView === "results" && (
                <ResultsView
                  selectedRunId={selectedRunId}
                  activeEvaluationId={activeEvaluationId}
                  onSelectEvaluationId={(id) => setActiveEvaluationId(id)}
                  onOpenEvaluation={() => setActiveView("evaluation")}
                />
              )}

              {activeView === "settings" && (
                <SettingsView
                  reviewerKey={reviewerKey}
                  onUpdateReviewerKey={handleUpdateReviewerKey}
                  apiKeyOverride={apiKeyOverride}
                  onUpdateApiKeyOverride={handleUpdateApiKeyOverride}
                  defaultFormat={defaultFormat}
                  onUpdateDefaultFormat={handleUpdateDefaultFormat}
                  health={health}
                  totalRuns={runs.length}
                  theme={theme}
                  onToggleTheme={toggleTheme}
                />
              )}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
