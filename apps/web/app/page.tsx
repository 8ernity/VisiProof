"use client";

import React, { useEffect, useState } from "react";
import { Sidebar } from "../components/Sidebar";
import { DashboardView } from "../components/DashboardView";
import { GeneratorView } from "../components/GeneratorView";
import { ExplorerView } from "../components/ExplorerView";
import { EvaluationView } from "../components/EvaluationView";
import { ResultsView } from "../components/ResultsView";
import { Track2InfoModal } from "../components/Track2InfoModal";
import { fetchHealth, fetchRuns, RunSummary } from "../lib/api";
import { KeyRound } from "lucide-react";

export default function Home() {
  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const [activeEvaluationId, setActiveEvaluationId] = useState<string>("");
  const [healthStatus, setHealthStatus] = useState<"ok" | "error" | "loading">("loading");
  const [showSpecsModal, setShowSpecsModal] = useState<boolean>(false);
  const [showReviewerModal, setShowReviewerModal] = useState<boolean>(false);
  const [reviewerKey, setReviewerKey] = useState<string>("");
  const [inputKey, setInputKey] = useState<string>("");
  const [isMobileOpen, setIsMobileOpen] = useState<boolean>(false);

  useEffect(() => {
    checkHealth();
    loadRuns();

    const interval = setInterval(() => {
      checkHealth();
    }, 4000);

    const onFocus = () => {
      checkHealth();
      loadRuns();
    };
    window.addEventListener("focus", onFocus);

    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", onFocus);
    };
  }, []);

  const checkHealth = async () => {
    try {
      await fetchHealth();
      setHealthStatus("ok");
    } catch {
      setHealthStatus("error");
    }
  };

  const loadRuns = async () => {
    try {
      const runList = await fetchRuns();
      setRuns(runList);
      if (runList.length > 0 && !selectedRunId) {
        setSelectedRunId(runList[0].run_id);
      }
    } catch {
      // Runs might be empty on initial start
    }
  };

  const handleRunCreated = async (newRunId: string) => {
    await loadRuns();
    setSelectedRunId(newRunId);
    setActiveTab("explorer");
  };

  const handleEvaluationSelected = (evalId: string) => {
    setActiveEvaluationId(evalId);
    setActiveTab("results");
  };

  return (
    <div className="h-screen w-full flex flex-col lg:flex-row bg-sidebar-bg font-body antialiased overflow-hidden">
      {/* Mobile Top Header */}
      <header className="lg:hidden flex items-center justify-between px-gutter-md py-gutter-md bg-sidebar-bg text-light-on-primary border-b border-sidebar-border z-40 shrink-0">
        <div
          onClick={() => {
            setActiveTab("dashboard");
            setIsMobileOpen(false);
          }}
          className="flex items-center gap-gutter-sm cursor-pointer"
        >
          <svg aria-hidden="true" fill="none" height="28" viewBox="0 0 32 32" width="28">
            <path d="M16 3L28 9.5L16 16L4 9.5L16 3Z" fill="#A78BFA"></path>
            <path d="M4 15.5L16 22L28 15.5" stroke="#7C3AED" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3"></path>
            <path d="M4 21.5L16 28L28 21.5" stroke="#6D3BF5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3"></path>
          </svg>
          <span className="font-headline text-headline-sm text-light-on-primary" data-design-text-token="headline-sm">
            VisiProof AI
          </span>
        </div>
        <button
          aria-label="Toggle navigation"
          className="inline-flex items-center justify-center w-10 h-10 rounded-md bg-sidebar-card text-sidebar-text border border-sidebar-border cursor-pointer"
          onClick={() => setIsMobileOpen(!isMobileOpen)}
          type="button"
        >
          <span aria-hidden="true" className="material-symbols-outlined text-[22px]">
            {isMobileOpen ? "close" : "menu"}
          </span>
        </button>
      </header>

      {/* Persistent Left Sidebar */}
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onOpenSpecs={() => setShowSpecsModal(true)}
        onOpenReviewer={() => {
          setInputKey(reviewerKey);
          setShowReviewerModal(true);
        }}
        reviewerKey={reviewerKey}
        isMobileOpen={isMobileOpen}
        setIsMobileOpen={setIsMobileOpen}
      />

      {/* Main Analytical Workspace */}
      <main className="flex-1 h-full min-h-0 min-w-0 overflow-y-auto bg-light-background text-light-on-background lg:rounded-l-xl px-gutter-md py-gutter-lg lg:px-gutter-xl lg:py-gutter-lg flex flex-col gap-gutter-lg">
        {activeTab === "dashboard" && (
          <DashboardView
            onNavigate={(tab) => setActiveTab(tab)}
            runs={runs}
            onOpenReviewer={() => {
              setInputKey(reviewerKey);
              setShowReviewerModal(true);
            }}
          />
        )}

        {activeTab === "generator" && (
          <GeneratorView onRunCreated={handleRunCreated} />
        )}

        {activeTab === "explorer" && (
          selectedRunId ? (
            <ExplorerView runId={selectedRunId} reviewerKey={reviewerKey} />
          ) : (
            <div className="bg-light-surface border border-light-outline-variant rounded-lg p-12 text-center max-w-xl mx-auto my-12 shadow-sm">
              <h3 className="font-headline font-bold text-light-on-surface text-base">No Benchmark Runs Available</h3>
              <p className="font-body text-xs text-light-on-surface-variant mt-2">
                Generate a benchmark dataset first using the Generate Dataset tab.
              </p>
              <button
                onClick={() => setActiveTab("generator")}
                className="mt-5 px-6 py-2.5 text-xs font-label font-semibold rounded bg-brand-violet hover:bg-brand-violet-hover text-light-on-primary transition-colors cursor-pointer"
              >
                Go to Generator
              </button>
            </div>
          )
        )}

        {activeTab === "evaluator" && (
          selectedRunId ? (
            <EvaluationView
              runId={selectedRunId}
              onEvaluationSelected={handleEvaluationSelected}
              reviewerKey={reviewerKey}
            />
          ) : (
            <div className="bg-light-surface border border-light-outline-variant rounded-lg p-12 text-center max-w-xl mx-auto my-12 shadow-sm">
              <h3 className="font-headline font-bold text-light-on-surface text-base">No Benchmark Runs Selected</h3>
              <p className="font-body text-xs text-light-on-surface-variant mt-2">
                Please generate or select a benchmark dataset first.
              </p>
              <button
                onClick={() => setActiveTab("generator")}
                className="mt-5 px-6 py-2.5 text-xs font-label font-semibold rounded bg-brand-violet hover:bg-brand-violet-hover text-light-on-primary transition-colors cursor-pointer"
              >
                Go to Generator
              </button>
            </div>
          )
        )}

        {activeTab === "results" && (
          activeEvaluationId ? (
            <ResultsView evaluationId={activeEvaluationId} />
          ) : (
            <div className="bg-light-surface border border-light-outline-variant rounded-lg p-12 text-center max-w-xl mx-auto my-12 shadow-sm">
              <h3 className="font-headline font-bold text-light-on-surface text-base">No Evaluation Selected</h3>
              <p className="font-body text-xs text-light-on-surface-variant mt-2">
                Run a model evaluation from the Model Evaluation tab to view granular analysis.
              </p>
              <button
                onClick={() => setActiveTab("evaluator")}
                className="mt-5 px-6 py-2.5 text-xs font-label font-semibold rounded bg-brand-violet hover:bg-brand-violet-hover text-light-on-primary transition-colors cursor-pointer"
              >
                Go to Evaluation
              </button>
            </div>
          )
        )}

        {/* Global Footer */}
        <footer className="pt-gutter-md border-t border-light-outline-variant/60 flex flex-wrap items-center justify-between text-xs text-light-on-surface-variant gap-2 mt-auto">
          <div className="flex items-center space-x-2">
            <span className="font-headline font-semibold text-light-on-surface">VisiProof AI</span>
            <span>•</span>
            <span>Visual Task Factory for Manufacturing AI</span>
          </div>
          <div>
            <button
              onClick={() => setShowSpecsModal(true)}
              className="text-brand-violet hover:underline transition-colors font-medium cursor-pointer"
            >
              System Specifications &amp; Architecture
            </button>
          </div>
        </footer>
      </main>

      {/* Reviewer Credentials Modal */}
      {showReviewerModal && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center z-50 p-4">
          <div className="bg-light-surface border border-light-outline-variant rounded-xl p-6 max-w-sm w-full shadow-2xl">
            <div className="flex items-center space-x-2.5 mb-2 text-light-on-surface">
              <div className="w-8 h-8 rounded-lg bg-icon-lavender-bg flex items-center justify-center text-brand-violet">
                <KeyRound className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-headline font-bold uppercase tracking-wider text-light-on-surface">
                Reviewer Credentials
              </h3>
            </div>
            <p className="text-xs text-light-on-surface-variant mb-4 leading-relaxed">
              Enter the secret key configured on the server via{" "}
              <code className="bg-light-surface-container-high px-1 py-0.5 rounded text-light-on-surface font-mono text-[10px]">
                REVIEWER_API_KEY
              </code>{" "}
              to unlock restricted ground-truth answers and answer key exports.
            </p>
            <input
              type="password"
              value={inputKey}
              onChange={(e) => setInputKey(e.target.value)}
              placeholder="Enter reviewer secret key..."
              className="w-full text-xs font-mono bg-light-surface-container-lowest border border-light-outline rounded px-3 py-2 text-light-on-surface focus:outline-none focus:ring-2 focus:ring-brand-violet mb-4"
            />
            <div className="flex justify-end items-center gap-2">
              <button
                type="button"
                onClick={() => setShowReviewerModal(false)}
                className="px-3 py-1.5 text-xs font-label font-medium text-light-on-surface-variant hover:bg-light-surface-container-high rounded"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  setReviewerKey(inputKey.trim());
                  setShowReviewerModal(false);
                }}
                className="px-4 py-1.5 text-xs font-label font-semibold rounded bg-brand-violet hover:bg-brand-violet-hover text-light-on-primary transition-colors cursor-pointer"
              >
                Save Key
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Track 2 Info Modal */}
      <Track2InfoModal
        isOpen={showSpecsModal}
        onClose={() => setShowSpecsModal(false)}
      />
    </div>
  );
}
