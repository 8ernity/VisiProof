"use client";

import React, { useEffect, useState } from "react";
import { fetchHealth } from "../lib/api";

const PLANNED_PAGES = [
  { id: "dashboard", name: "Dashboard", description: "Benchmark analytics overview, task counts, and evaluation metrics." },
  { id: "generator", name: "Generate Dataset", description: "Dataset synthesis configuration, defect parameters, and preview." },
  { id: "explorer", name: "Dataset Explorer", description: "Visual inspection grid, challenge images, and JSONL/Parquet export." },
  { id: "reviewer", name: "Review & Verify", description: "Authorized reviewer drawer with instance mask and bounding box toggles." },
  { id: "evaluation", name: "Model Evaluation", description: "Multimodal model API benchmarking (GPT-4o, Claude 3.5 Sonnet, Gemini 1.5 Pro)." },
  { id: "results", name: "Results & Analysis", description: "Accuracy charts, failure analysis, and error classification." },
  { id: "settings", name: "Settings", description: "Backend connection, reviewer authentication keys, and documentation links." },
];

export default function StarterPage() {
  const [healthStatus, setHealthStatus] = useState<"connecting" | "online" | "offline">("connecting");
  const [activeTab, setActiveTab] = useState<string>("dashboard");

  useEffect(() => {
    checkHealth();
  }, []);

  const checkHealth = async () => {
    try {
      await fetchHealth();
      setHealthStatus("online");
    } catch {
      setHealthStatus("offline");
    }
  };

  return (
    <main className="min-h-screen bg-[#130B33] text-white flex flex-col justify-between p-6 sm:p-12 font-sans">
      <div className="max-w-4xl mx-auto w-full space-y-8">
        {/* Header Header */}
        <header className="border-b border-[#382873] pb-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-[#6D3BF5] to-[#2589FF] flex items-center justify-center font-bold text-white text-xl shadow-lg">
                VP
              </div>
              <h1 className="text-3xl font-extrabold tracking-tight">VisiProof AI</h1>
            </div>
            <p className="text-sm font-medium text-[#9E95C2] mt-1 italic">
              Frontend development assigned to Member 3.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`inline-block w-2.5 h-2.5 rounded-full ${
                healthStatus === "online"
                  ? "bg-emerald-400 animate-pulse"
                  : healthStatus === "connecting"
                  ? "bg-amber-400"
                  : "bg-rose-500"
              }`}
            />
            <span className="text-xs font-semibold text-[#E2DFF0]">
              Backend API: {healthStatus === "online" ? "Online (127.0.0.1:8000)" : healthStatus === "connecting" ? "Connecting..." : "Offline"}
            </span>
          </div>
        </header>

        {/* Project Scope Banner */}
        <section className="bg-[#261858] border border-[#382873] rounded-2xl p-6 shadow-xl space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-[#E2DFF0]">Innodata Hackathon Track 2 — Visual Task Factory</h2>
            <span className="px-3 py-1 bg-[#6D3BF5]/30 border border-[#6D3BF5] text-[#E2DFF0] rounded-full text-xs font-semibold">
              Team Starter Split
            </span>
          </div>
          <p className="text-sm text-[#9E95C2] leading-relaxed">
            Welcome to the modular VisiProof AI starter repository. The Core Platform, FastAPI backend, SQLite storage, dataset export,
            and multimodal evaluation infrastructure are preserved and running. Frontend UI views and Computer Vision procedural defect engines
            are modularized for independent team development.
          </p>
        </section>

        {/* Planned Pages Placeholder Navigation */}
        <section className="space-y-4">
          <h3 className="text-sm font-bold uppercase tracking-wider text-[#9E95C2]">
            Planned Application Views (Member 3 Scope)
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {PLANNED_PAGES.map((page) => (
              <div
                key={page.id}
                onClick={() => setActiveTab(page.id)}
                className={`p-4 rounded-xl border transition-all cursor-pointer ${
                  activeTab === page.id
                    ? "bg-[#6D3BF5]/20 border-[#6D3BF5] shadow-lg"
                    : "bg-[#1D114A] border-[#382873] hover:border-[#6D3BF5]/60 hover:bg-[#261858]"
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <h4 className="font-semibold text-sm text-[#E2DFF0]">{page.name}</h4>
                  <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-black/30 text-[#9E95C2]">
                    Pending UI
                  </span>
                </div>
                <p className="text-xs text-[#9E95C2] leading-normal">{page.description}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Integration Instructions Card */}
        <section className="bg-[#1D114A] border border-[#382873] rounded-xl p-5 space-y-2 text-xs text-[#9E95C2]">
          <h4 className="font-bold text-[#E2DFF0] text-sm">Developer Quick-Links for Member 3:</h4>
          <ul className="list-disc list-inside space-y-1">
            <li>API Client: <code className="text-[#6D3BF5] font-mono">apps/web/lib/api.ts</code> (pre-configured typed endpoints)</li>
            <li>Tailwind Config & Theme Tokens: <code className="text-[#6D3BF5] font-mono">apps/web/tailwind.config.js</code></li>
            <li>API Documentation: <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer" className="text-cyan-400 hover:underline">http://127.0.0.1:8000/docs</a></li>
            <li>Team Handoff Contract: <code className="text-[#6D3BF5] font-mono">docs/team/MEMBER_3_FRONTEND_TASKS.md</code></li>
          </ul>
        </section>
      </div>

      {/* Footer */}
      <footer className="mt-12 text-center text-xs text-[#9E95C2]/60 border-t border-[#382873]/40 pt-4">
        VisiProof AI • Innodata Hackathon Track 2 • Modular Starter Baseline
      </footer>
    </main>
  );
}
