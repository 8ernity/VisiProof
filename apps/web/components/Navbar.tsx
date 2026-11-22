"use client";

import React, { useState } from "react";
import { Layers, Zap, Database, BarChart2, Trophy, KeyRound, HelpCircle, Check } from "lucide-react";
import { RunSummary } from "../lib/api";

interface NavbarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
  runs: RunSummary[];
  selectedRunId: string;
  setSelectedRunId: (id: string) => void;
  healthStatus: "ok" | "error" | "loading";
  onOpenSpecs: () => void;
  reviewerKey: string;
  setReviewerKey: (key: string) => void;
  onCheckHealth?: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  setActiveTab,
  runs,
  selectedRunId,
  setSelectedRunId,
  healthStatus,
  onOpenSpecs,
  reviewerKey,
  setReviewerKey,
  onCheckHealth,
}) => {
  const [showKeyDialog, setShowKeyDialog] = useState(false);
  const [inputKey, setInputKey] = useState(reviewerKey);

  return (
    <header className="w-full clay-navbar px-4 py-2 flex items-center justify-between transition-all">
      {/* Logo and App Name */}
      <div className="flex items-center gap-3 cursor-pointer select-none" onClick={() => setActiveTab("generator")}>
        <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-[0_6px_14px_rgba(99,102,241,0.45),inset_0_2px_3px_rgba(255,255,255,0.8),inset_0_-2px_4px_rgba(0,0,0,0.2)] border border-white/60 text-white">
          <Layers className="w-5 h-5 drop-shadow" />
        </div>
        <div className="leading-tight">
          <h1 className="text-base font-extrabold text-[#111A34] tracking-tight">Visual Task Factory</h1>
          <p className="text-[11px] font-semibold text-[#64748B]">Synthetic Visual Reasoning Benchmark Engine</p>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="hidden md:flex items-center gap-1.5 text-xs font-bold text-[#475569]">
        <button
          onClick={() => setActiveTab("generator")}
          className={`flex items-center gap-1.5 px-4 py-1.5 rounded-full transition-all ${
            activeTab === "generator"
              ? "clay-primary"
              : "hover:bg-slate-100/80 text-[#475569]"
          }`}
        >
          <Zap className={`w-3.5 h-3.5 ${activeTab === "generator" ? "fill-white" : "text-[#FF7B59]"}`} />
          <span>Generator</span>
        </button>

        <button
          onClick={() => setActiveTab("explorer")}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full transition-all ${
            activeTab === "explorer"
              ? "bg-gradient-to-r from-purple-500 to-indigo-600 text-white shadow-[0_8px_16px_rgba(147,51,234,0.35),inset_0_2px_3px_#fff,inset_0_-2px_3px_rgba(0,0,0,0.2)]"
              : "hover:bg-slate-100/80 text-[#475569]"
          }`}
        >
          <Database className={`w-3.5 h-3.5 ${activeTab === "explorer" ? "text-white" : "text-purple-500"}`} />
          <span>Dataset Explorer</span>
        </button>

        <button
          onClick={() => setActiveTab("evaluator")}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full transition-all ${
            activeTab === "evaluator"
              ? "bg-gradient-to-r from-indigo-500 to-blue-600 text-white shadow-[0_8px_16px_rgba(99,102,241,0.35),inset_0_2px_3px_#fff,inset_0_-2px_3px_rgba(0,0,0,0.2)]"
              : "hover:bg-slate-100/80 text-[#475569]"
          }`}
        >
          <BarChart2 className={`w-3.5 h-3.5 ${activeTab === "evaluator" ? "text-white" : "text-indigo-500"}`} />
          <span>Model Evaluator</span>
        </button>

        <button
          onClick={() => setActiveTab("dashboard")}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full transition-all ${
            activeTab === "dashboard"
              ? "bg-gradient-to-r from-amber-500 to-orange-500 text-white shadow-[0_8px_16px_rgba(245,158,11,0.35),inset_0_2px_3px_#fff,inset_0_-2px_3px_rgba(0,0,0,0.2)]"
              : "hover:bg-slate-100/80 text-[#475569]"
          }`}
        >
          <Trophy className={`w-3.5 h-3.5 ${activeTab === "dashboard" ? "text-white" : "text-amber-500"}`} />
          <span>Results & Metrics</span>
        </button>
      </nav>

      {/* Status and Action Pills */}
      <div className="flex items-center gap-2">
        {/* Run Selector if runs exist */}
        {runs.length > 0 && (
          <div className="hidden xl:flex items-center gap-1.5 mr-1">
            <span className="text-[11px] font-bold text-slate-500">Run:</span>
            <select
              value={selectedRunId}
              onChange={(e) => setSelectedRunId(e.target.value)}
              className="text-xs font-mono font-bold bg-white/90 border border-slate-200/90 rounded-full px-2.5 py-1 text-slate-800 shadow-[inset_1px_1px_2px_rgba(0,0,0,0.06),0_2px_4px_rgba(0,0,0,0.03)] focus:outline-none focus:ring-1 focus:ring-indigo-500 cursor-pointer"
            >
              {runs.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {r.run_id.length > 22 ? r.run_id.substring(0, 22) + "..." : r.run_id}
                </option>
              ))}
            </select>
          </div>
        )}

        {/* Set Auth Key / Reviewer Key Button */}
        <div className="relative">
          <button
            onClick={() => {
              setInputKey(reviewerKey);
              setShowKeyDialog(!showKeyDialog);
            }}
            title="Reviewer Key Authorization"
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-gradient-to-b from-[#FFF5F0] to-[#FFE8DE] text-[#F96C4F] text-xs font-bold shadow-[4px_6px_12px_rgba(249,108,79,0.18),-2px_-2px_6px_#fff,inset_-2px_-2px_4px_rgba(249,108,79,0.15),inset_2px_2px_4px_#fff] border border-[#FED7C7] hover:brightness-105 transition-all"
          >
            <KeyRound className="w-3.5 h-3.5 text-[#F96C4F]" />
            <span>{reviewerKey ? "Reviewer Auth" : "Set Auth Key"}</span>
          </button>

          {showKeyDialog && (
            <div className="absolute right-0 mt-2 w-72 clay-card p-4 z-50">
              <div className="flex items-center space-x-2 mb-2 text-slate-800">
                <KeyRound className="w-4 h-4 text-[#F96C4F]" />
                <span className="text-xs font-bold uppercase tracking-wider">Reviewer Credentials</span>
              </div>
              <p className="text-[11px] text-slate-500 mb-3 leading-relaxed">
                Enter the secret key configured on the server via <code className="bg-slate-100 px-1 py-0.5 rounded text-slate-700 font-mono text-[10px]">REVIEWER_API_KEY</code> to unlock restricted ground-truth answers and answer key exports.
              </p>
              <input
                type="password"
                value={inputKey}
                onChange={(e) => setInputKey(e.target.value)}
                placeholder="Enter reviewer secret key..."
                className="w-full text-xs font-mono clay-input px-2.5 py-1.5 focus:outline-none focus:ring-2 focus:ring-[#F96C4F] mb-3"
              />
              <div className="flex justify-end items-center">
                <div className="flex space-x-2">
                  <button
                    type="button"
                    onClick={() => setShowKeyDialog(false)}
                    className="px-2.5 py-1 text-xs text-slate-500 hover:bg-slate-100 rounded-lg"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setReviewerKey(inputKey.trim());
                      setShowKeyDialog(false);
                    }}
                    className="clay-primary px-3 py-1 text-xs font-bold"
                  >
                    Save
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Track 2 Info Button */}
        <button
          onClick={onOpenSpecs}
          title="View Track 2 Problem Statement & Mission"
          className="w-7 h-7 rounded-full bg-gradient-to-b from-white to-slate-100 flex items-center justify-center text-slate-600 hover:text-slate-900 text-xs font-bold shadow-[2px_4px_8px_rgba(0,0,0,0.08),inset_1px_1px_2px_#fff] border border-white transition-all"
        >
          ?
        </button>

        {/* Health Status Pill */}
        <div
          onClick={onCheckHealth}
          title="Backend Status (Click to refresh)"
          className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold cursor-pointer transition-all ${
            healthStatus === "ok"
              ? "bg-gradient-to-b from-[#F0FDF4] to-[#DCFCE7] text-[#15803D] border border-[#B7F1D0] shadow-[4px_6px_12px_rgba(34,197,94,0.18),-2px_-2px_6px_#fff,inset_-2px_-2px_4px_rgba(34,197,94,0.15),inset_2px_2px_4px_#fff]"
              : healthStatus === "loading"
              ? "bg-amber-50 border border-amber-200 text-amber-700 shadow-sm"
              : "bg-rose-50 border border-rose-200 text-rose-700 shadow-sm"
          }`}
        >
          <span
            className={`w-2 h-2 rounded-full ring-2 ${
              healthStatus === "ok"
                ? "bg-[#22C55E] ring-[#86EFAC] animate-pulse"
                : healthStatus === "loading"
                ? "bg-amber-500 ring-amber-300"
                : "bg-rose-500 ring-rose-300"
            }`}
          />
          <span>{healthStatus === "ok" ? "Online" : healthStatus === "loading" ? "Connecting..." : "Offline"}</span>
        </div>
      </div>
    </header>
  );
};
