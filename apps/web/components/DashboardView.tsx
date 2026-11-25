"use client";

import React, { useEffect, useState, useMemo } from "react";
import {
  Sparkles,
  Compass,
  Cpu,
  BarChart3,
  Layers,
  CheckCircle2,
  XCircle,
  TrendingUp,
  RotateCw,
  ArrowRight,
  Database,
  ShieldCheck,
  Activity,
  Calendar,
  ExternalLink,
  Gauge,
  FileSpreadsheet,
  AlertOctagon,
  ChevronRight,
  Sliders,
} from "lucide-react";
import {
  RunSummary,
  EvaluationSummary,
  fetchRunEvaluations,
} from "../lib/api";
import { acceptedDifficultyCounts, evaluationMode, liveEvaluations } from "../lib/metrics";

interface DashboardViewProps {
  runs: RunSummary[];
  selectedRunId: string | null;
  onSelectRunId: (runId: string) => void;
  onNavigate: (view: "generator" | "explorer" | "evaluation" | "results") => void;
  onRefreshRuns: () => Promise<void>;
  reviewerKey: string;
}

export default function DashboardView({
  runs,
  selectedRunId,
  onSelectRunId,
  onNavigate,
  onRefreshRuns,
  reviewerKey,
}: DashboardViewProps) {
  const [allEvaluations, setAllEvaluations] = useState<EvaluationSummary[] | null>(null);
  const [loadingEvals, setLoadingEvals] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [hoveredDiffLevel, setHoveredDiffLevel] = useState<number | null>(null);

  // Fetch recent evaluations across recent runs
  useEffect(() => {
    if (runs.length === 0) {
      setAllEvaluations([]);
      return;
    }

    let isMounted = true;
    setLoadingEvals(true);

    Promise.all(runs.map((r) => fetchRunEvaluations(r.run_id)))
      .then((results) => {
        if (!isMounted) return;
        setAllEvaluations(results.flat());
      })
      .catch(() => { if (isMounted) setAllEvaluations(null); })
      .finally(() => {
        if (isMounted) setLoadingEvals(false);
      });

    return () => {
      isMounted = false;
    };
  }, [runs]);

  const handleManualRefresh = async () => {
    setIsRefreshing(true);
    await onRefreshRuns();
    setIsRefreshing(false);
  };

  // Aggregated KPI Stats
  const totalRuns = runs.length;
  const totalGenerated = useMemo(() => {
    return runs.reduce((sum, r) => sum + (r.total_generated || 0), 0);
  }, [runs]);

  const totalAccepted = useMemo(() => {
    return runs.reduce((sum, r) => sum + (r.total_accepted || 0), 0);
  }, [runs]);

  const totalEvaluated = useMemo(() => {
    return allEvaluations?.reduce((sum, e) => sum + e.successful_requests, 0) ?? null;
  }, [allEvaluations]);

  const validationPassRate = useMemo(() => {
    if (totalGenerated === 0) return "N/A";
    return `${((totalAccepted / totalGenerated) * 100).toFixed(1)}%`;
  }, [totalGenerated, totalAccepted]);

  // Best Model Accuracy (null-safe)
  const bestModelStat = useMemo(() => {
    const live = liveEvaluations(allEvaluations ?? []);
    if (live.length === 0) {
      return { accuracyStr: "N/A", counts: "No scored live responses", topModel: "No verified live evaluations", accPct: 0 };
    }
    const topEval = live.reduce((best, current) =>
      current.correct_count / current.successful_requests > best.correct_count / best.successful_requests ? current : best);
    const maxAcc = topEval.correct_count / topEval.successful_requests;

    return {
      accuracyStr: `${(maxAcc * 100).toFixed(1)}%`,
      counts: `${topEval.correct_count} correct / ${topEval.successful_requests} scored`,
      topModel: topEval.model_id,
      accPct: Math.round(maxAcc * 100),
    };
  }, [allEvaluations]);

  // Family counts
  const familyCounts = useMemo(() => {
    const counts: Record<string, { runs: number; tasks: number }> = {
      gauges: { runs: 0, tasks: 0 },
      charts: { runs: 0, tasks: 0 },
      synthetic_charts: { runs: 0, tasks: 0 },
      manufacturing_defects: { runs: 0, tasks: 0 },
    };
    runs.forEach((r) => {
      const fam = r.family || "gauges";
      if (!counts[fam]) counts[fam] = { runs: 0, tasks: 0 };
      counts[fam].runs += 1;
      counts[fam].tasks += r.total_accepted;
    });
    return counts;
  }, [runs]);

  // Difficulty Distribution L1–L5
  const difficultyStats = useMemo(() => {
    const counts = acceptedDifficultyCounts(runs);
    const maxVal = Math.max(...Object.values(counts ?? {}), 1);
    return { counts, maxVal };
  }, [runs]);

  // Active run for right rail
  const activeRun = runs.find(run => run.run_id === selectedRunId) ?? null;

  // Standby Empty State
  if (totalRuns === 0) {
    return (
      <div className="max-w-4xl mx-auto py-8 space-y-6">
        <div className="bento-hero p-8 sm:p-10 flex flex-col md:flex-row items-center justify-between gap-8">
          <div className="space-y-4 max-w-xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-md bg-white/80 dark:bg-black/30 border border-purple-200/60 dark:border-purple-500/20 text-xs font-semibold text-[#7C69EF] dark:text-[#9182FF]">
              <Sparkles className="w-3.5 h-3.5 text-[#7C69EF] dark:text-[#9182FF]" />
              <span>VisiProof AI · Precision Metrology</span>
            </div>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tracking-tight leading-tight">
              Visual intelligence, verified end-to-end.
            </h2>
            <p className="text-sm text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
              Automated synthetic visual reasoning benchmark and multimodal model evaluation engine.
              Procedurally synthesize gauges, bar charts, and defect inspection tasks with verifiable ground truth contracts.
            </p>
            <div className="pt-2 flex items-center gap-3">
              <button
                onClick={() => onNavigate("generator")}
                className="btn-pill-dark"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>+ Generate First Dataset</span>
              </button>
              <button
                onClick={handleManualRefresh}
                className="btn-pill-light"
              >
                <RotateCw className="w-3.5 h-3.5 text-zinc-500" />
                <span>Sync Backend</span>
              </button>
            </div>
          </div>

          <div className="relative w-44 h-44 shrink-0 flex items-center justify-center">
            <svg viewBox="0 0 200 200" className="w-full h-full drop-shadow-xl animate-pulse" style={{ animationDuration: "6s" }}>
              <defs>
                <radialGradient id="orbGrad" cx="35%" cy="35%" r="65%">
                  <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.9" />
                  <stop offset="40%" stopColor="#C4B5FD" stopOpacity="0.75" />
                  <stop offset="80%" stopColor="#7C69EF" stopOpacity="0.9" />
                  <stop offset="100%" stopColor="#4338CA" stopOpacity="0.95" />
                </radialGradient>
              </defs>
              <circle cx="100" cy="100" r="75" fill="url(#orbGrad)" />
              <ellipse cx="78" cy="65" rx="28" ry="14" fill="#FFFFFF" opacity="0.45" transform="rotate(-20 78 65)" />
              <circle cx="100" cy="100" r="50" fill="none" stroke="#FFFFFF" strokeWidth="2" strokeDasharray="6 4" opacity="0.6" />
            </svg>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div
            onClick={() => onNavigate("generator")}
            className="bento-inner p-5 hover-lift cursor-pointer space-y-2.5"
          >
            <div className="w-10 h-10 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center">
              <Sparkles className="w-5 h-5" />
            </div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">1. Task Studio</h3>
            <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
              Synthesize dial gauges, bar charts, or surface defects with mathematical contracts.
            </p>
          </div>

          <div
            onClick={() => onNavigate("explorer")}
            className="bento-inner p-5 hover-lift cursor-pointer space-y-2.5"
          >
            <div className="w-10 h-10 rounded-md bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#10B981] dark:text-emerald-400 flex items-center justify-center">
              <Compass className="w-5 h-5" />
            </div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">2. Dataset Explorer</h3>
            <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
              Inspect challenge images, defect masks, and oracle answer keys without leakage.
            </p>
          </div>

          <div
            onClick={() => onNavigate("evaluation")}
            className="bento-inner p-5 hover-lift cursor-pointer space-y-2.5"
          >
            <div className="w-10 h-10 rounded-md bg-[#EEF2FF] dark:bg-[#1E1B4B] text-[#4F46E5] dark:text-[#818CF8] flex items-center justify-center">
              <Cpu className="w-5 h-5" />
            </div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">3. Model Evaluation</h3>
            <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
              Benchmark GPT-4o, Claude 3.5 Sonnet, Gemini 1.5 Pro, or offline Mock Evaluator.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full max-w-[1720px] mx-auto space-y-5 pb-16">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Left Primary Bento Grid (xl:col-span-8) */}
        <div className="xl:col-span-8 space-y-5">
          {/* 1. Hero Banner (.bento-hero) */}
          <div className="bento-hero p-6 sm:p-7 flex flex-col sm:flex-row sm:items-center justify-between gap-6 hover-lift">
            <div className="space-y-2.5 max-w-lg">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-md bg-white/70 dark:bg-black/30 backdrop-blur-xs border border-purple-200/50 dark:border-purple-500/20 text-[11px] font-semibold text-[#7C69EF] dark:text-[#9182FF]">
                <Sparkles className="w-3 h-3" />
                <span>Active Metrology Telemetry</span>
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tracking-tight leading-snug">
                Visual intelligence, verified end-to-end.
              </h2>
              <p className="text-xs sm:text-sm text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
                {totalRuns} benchmark runs · {totalGenerated} generated · {totalAccepted} accepted · {runs.reduce((sum, run) => sum + run.total_rejected, 0)} rejected
              </p>
            </div>

            <div className="flex sm:flex-col items-center sm:items-end justify-between sm:justify-center gap-4 shrink-0">
              <div className="relative w-16 h-16 sm:w-20 sm:h-20 flex items-center justify-center">
                <svg viewBox="0 0 100 100" className="w-full h-full drop-shadow-md">
                  <defs>
                    <radialGradient id="orbGrad2" cx="35%" cy="35%" r="65%">
                      <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.95" />
                      <stop offset="45%" stopColor="#C4B5FD" stopOpacity="0.8" />
                      <stop offset="90%" stopColor="#7C69EF" stopOpacity="0.95" />
                    </radialGradient>
                  </defs>
                  <circle cx="50" cy="50" r="38" fill="url(#orbGrad2)" />
                  <ellipse cx="40" cy="35" rx="14" ry="7" fill="#FFFFFF" opacity="0.6" transform="rotate(-25 40 35)" />
                  <circle cx="50" cy="50" r="26" fill="none" stroke="#FFFFFF" strokeWidth="1.5" strokeDasharray="3 3" opacity="0.7" />
                </svg>
              </div>

              <button
                onClick={() => onNavigate("generator")}
                className="btn-pill-dark whitespace-nowrap"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>+ Generate Dataset</span>
              </button>
            </div>
          </div>

          {/* 2. Middle 2-Column Split */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Left Bento Card: Benchmark Families */}
            <div className="bento-card p-5 sm:p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Benchmark Families</h3>
                  <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Domain distributions &amp; readiness</p>
                </div>
                <button
                  onClick={() => onNavigate("generator")}
                  className="text-xs font-semibold text-[#7C69EF] dark:text-[#9182FF] hover:underline flex items-center gap-1"
                >
                  <span>Configure</span>
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3">
                {/* Analog Gauges */}
                <div
                  onClick={() => onNavigate("generator")}
                  className="bento-inner p-3.5 cursor-pointer hover-lift space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <div className="w-8 h-8 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center">
                      <Gauge className="w-4 h-4" />
                    </div>
                    <span className="w-2 h-2 rounded-full bg-emerald-400" title="Ready" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">Gauges</div>
                    <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] font-mono">
                      {familyCounts.gauges.tasks} tasks · {familyCounts.gauges.runs} runs
                    </div>
                  </div>
                </div>

                {/* Scientific Bar Charts */}
                <div
                  onClick={() => onNavigate("generator")}
                  className="bento-inner p-3.5 cursor-pointer hover-lift space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <div className="w-8 h-8 rounded-md bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#10B981] dark:text-emerald-400 flex items-center justify-center">
                      <BarChart3 className="w-4 h-4" />
                    </div>
                    <span className="w-2 h-2 rounded-full bg-emerald-400" title="Ready" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">Bar Charts</div>
                    <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] font-mono">
                      {familyCounts.charts.tasks} tasks · {familyCounts.charts.runs} runs
                    </div>
                  </div>
                </div>

                {/* Grounded Tabular Charts */}
                <div
                  onClick={() => onNavigate("generator")}
                  className="bento-inner p-3.5 cursor-pointer hover-lift space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <div className="w-8 h-8 rounded-md bg-[#EEF2FF] dark:bg-[#1E1B4B] text-[#4F46E5] dark:text-[#818CF8] flex items-center justify-center">
                      <FileSpreadsheet className="w-4 h-4" />
                    </div>
                    <span className="w-2 h-2 rounded-full bg-emerald-400" title="Ready" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">Grounded</div>
                    <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] font-mono">
                      {familyCounts.synthetic_charts.tasks} tasks · {familyCounts.synthetic_charts.runs} runs
                    </div>
                  </div>
                </div>

                {/* Manufacturing Defects */}
                <div
                  onClick={() => onNavigate("generator")}
                  className="bento-inner p-3.5 cursor-pointer hover-lift space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <div className="w-8 h-8 rounded-md bg-[#FFFBEB] dark:bg-amber-950/40 text-[#D97706] dark:text-amber-400 flex items-center justify-center">
                      <AlertOctagon className="w-4 h-4" />
                    </div>
                    <span className="w-2 h-2 rounded-full bg-amber-400" title="Pending CV backend" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">Defects</div>
                    <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] font-mono">
                      {familyCounts.manufacturing_defects.tasks} tasks · {familyCounts.manufacturing_defects.runs} runs
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Bento Card: Difficulty Distribution L1–L5 (Capsule Bar Chart) */}
            <div className="bento-card p-5 sm:p-6 space-y-3 flex flex-col justify-between">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Difficulty Spread</h3>
                  <div className="flex items-baseline gap-2 mt-0.5">
                    <span className="text-2xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tabular-nums tracking-tight">
                      {totalAccepted}
                    </span>
                    <span className="text-xs text-[#10B981] dark:text-emerald-400 font-bold">
                      {validationPassRate} accepted ({totalAccepted}/{totalGenerated})
                    </span>
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-[10px] font-mono font-semibold text-[#6E6E7A] dark:text-[#A1A1B3] uppercase">
                    L1 → L5
                  </span>
                </div>
              </div>

              {/* Capsule Bar Chart */}
              <div className="h-36 pt-2 flex items-end justify-between gap-3 px-2">
                {[1, 2, 3, 4, 5].map((lvl) => {
                  const count = difficultyStats.counts?.[lvl] ?? null;
                  const pct = Math.round(((count ?? 0) / difficultyStats.maxVal) * 100);
                  const isHovered = hoveredDiffLevel === lvl;

                  return (
                    <div
                      key={lvl}
                      className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end cursor-pointer group"
                      onMouseEnter={() => setHoveredDiffLevel(lvl)}
                      onMouseLeave={() => setHoveredDiffLevel(null)}
                    >
                      <span
                        className={`text-[10px] font-mono font-bold transition-opacity ${
                          isHovered ? "text-[#16161A] dark:text-white" : "text-[#6E6E7A] dark:text-[#A1A1B3]"
                        }`}
                      >
                        {count ?? "N/A"}
                      </span>

                      {/* Sharp Track with Filled Bar Inside */}
                      <div className="w-full max-w-[32px] h-28 bg-[#EAEAF2] dark:bg-[#242432] rounded-[3px] p-1 relative flex flex-col justify-end overflow-hidden group-hover:bg-[#E0E0EA] dark:group-hover:bg-[#2A2A3C] transition-colors">
                        <div
                          className={`w-full rounded-[2px] transition-all duration-500 ease-out ${
                            lvl === 5
                              ? "bg-rose-500"
                              : lvl === 4
                              ? "bg-[#7C69EF] dark:bg-[#9182FF]"
                              : lvl === 3
                              ? "bg-[#16161A] dark:bg-white"
                              : "bg-[#27272E] dark:bg-zinc-300"
                          }`}
                          style={{ height: `${pct}%` }}
                        />
                      </div>

                      <span className="text-[10px] font-bold text-[#6E6E7A] dark:text-[#A1A1B3] group-hover:text-[#16161A] dark:group-hover:text-white transition-colors">
                        L{lvl}
                      </span>
                    </div>
                  );
                })}
              </div>

              <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] flex items-center justify-between border-t border-black/[0.04] dark:border-white/[0.06] pt-2">
                <span>Perception (L1)</span>
                <span>Counterfactual (L5)</span>
              </div>
            </div>
          </div>

          {/* 3. Bottom 2-Column Split */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Left Bento Card: Validation & Coverage Stats */}
            <div className="bento-card p-5 sm:p-6 space-y-4">
              <div>
                <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Validation &amp; Coverage</h3>
                <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Ground truth integrity &amp; multimodal tests</p>
              </div>

              <div className="grid grid-cols-2 gap-3 py-1">
                <div className="bento-inner p-3.5 space-y-0.5">
                  <span className="text-[10px] font-mono uppercase text-[#6E6E7A] dark:text-[#A1A1B3] font-semibold">Accepted</span>
                  <div className="text-2xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tabular-nums">
                    {totalAccepted}
                  </div>
                  <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-semibold">{totalAccepted} / {totalGenerated} generated</span>
                </div>

                <div className="bento-inner p-3.5 space-y-0.5">
                  <span className="text-[10px] font-mono uppercase text-[#6E6E7A] dark:text-[#A1A1B3] font-semibold">Scored responses (all modes)</span>
                  <div className="text-2xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tabular-nums">
                    {totalEvaluated ?? "N/A"}
                  </div>
                  <span className="text-[10px] text-[#7C69EF] dark:text-[#9182FF] font-semibold">{allEvaluations?.length ?? "N/A"} evaluation runs</span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 pt-1">
                <button
                  onClick={() => onNavigate("explorer")}
                  className="bento-inner p-3 text-left hover-lift cursor-pointer flex items-center justify-between group"
                >
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center shrink-0">
                      <Compass className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8] group-hover:text-[#7C69EF] transition-colors">
                        Explore
                      </div>
                      <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Task grid</div>
                    </div>
                  </div>
                  <ChevronRight className="w-3.5 h-3.5 text-zinc-400 group-hover:translate-x-0.5 transition-transform" />
                </button>

                <button
                  onClick={() => onNavigate("evaluation")}
                  className="bento-inner p-3 text-left hover-lift cursor-pointer flex items-center justify-between group"
                >
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-md bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#10B981] dark:text-emerald-400 flex items-center justify-center shrink-0">
                      <Cpu className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8] group-hover:text-[#10B981] transition-colors">
                        Evaluate
                      </div>
                      <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Test models</div>
                    </div>
                  </div>
                  <ChevronRight className="w-3.5 h-3.5 text-zinc-400 group-hover:translate-x-0.5 transition-transform" />
                </button>
              </div>
            </div>

            {/* Right Bento Card: Model Accuracy Spotlight */}
            <div className="bento-card p-5 sm:p-6 space-y-4 flex flex-col justify-between">
              <div className="space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono font-bold tracking-wider text-[#7C69EF] dark:text-[#9182FF] uppercase">
                    LEADERBOARD SPOTLIGHT
                  </span>
                  <div className="w-6 h-6 rounded-md bg-[#ECE9FF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center">
                    <TrendingUp className="w-3.5 h-3.5" />
                  </div>
                </div>
                <h3 className="text-base font-bold text-[#16161A] dark:text-[#F4F4F8]">
                  {bestModelStat.topModel}
                </h3>
              </div>

              <div className="bento-inner p-4 space-y-2">
                <div className="flex items-baseline justify-between">
                  <span className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] font-medium">Top Accuracy</span>
                  <span className="text-2xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tabular-nums">
                    {bestModelStat.accuracyStr}
                  </span>
                </div>
                <p className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">{bestModelStat.counts}</p>
                <div className="w-full h-2.5 bg-[#EAEAF2] dark:bg-[#242432] rounded-[3px] overflow-hidden">
                  <div
                    className="h-full bg-[#7C69EF] dark:bg-[#9182FF] rounded-[2px] transition-all duration-500"
                    style={{ width: `${bestModelStat.accPct || 0}%` }}
                  />
                </div>
              </div>

              <div className="pt-1 flex items-center justify-between">
                <span className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">
                  {allEvaluations?.length ?? "N/A"} evaluation runs; verified live scores only
                </span>
                <button
                  onClick={() => onNavigate("results")}
                  className="btn-pill-dark"
                >
                  <span>View Full Analysis</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right Docked Bento Rail (xl:col-span-4) */}
        <div className="xl:col-span-4 space-y-5">
          {/* 1. Top Compact Run Quick Stats Strip */}
          <div className="bento-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Active Run Stats</h3>
              <span className="text-[10px] font-mono bg-white dark:bg-white/10 px-2 py-0.5 rounded-md text-[#6E6E7A] dark:text-[#A1A1B3] border border-black/[0.04] dark:border-white/[0.08]">
                {activeRun?.family || "all"}
              </span>
            </div>

            {activeRun ? (
              <div className="bento-inner p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8] capitalize">
                      {activeRun.family ? activeRun.family.replace(/_/g, " ") : "Benchmark"}
                    </div>
                    <div className="text-[10px] font-mono text-[#6E6E7A] dark:text-[#A1A1B3]">
                      Run ID: {activeRun.run_id.slice(-8)}
                    </div>
                  </div>
                  <span className="text-xs font-bold font-mono px-2 py-0.5 rounded-md bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#065F46] dark:text-emerald-300">
                    {activeRun.total_accepted} accepted tasks
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2 text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] pt-1 border-t border-zinc-100 dark:border-white/10">
                  <div>
                    <span className="text-[10px] block text-zinc-400">Created</span>
                    <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                      {activeRun.created_at ? new Date(activeRun.created_at).toLocaleDateString() : "Recent"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] block text-zinc-400">Format</span>
                    <span className="font-semibold text-zinc-800 dark:text-zinc-200 uppercase font-mono">
                      {activeRun.config?.format || "JSONL"}
                    </span>
                  </div>
                </div>

                <div className="pt-2 flex items-center gap-2">
                  <button
                    onClick={() => {
                      onSelectRunId(activeRun.run_id);
                      onNavigate("explorer");
                    }}
                    className="flex-1 btn-pill-dark text-[11px] py-2"
                  >
                    <Compass className="w-3.5 h-3.5" />
                    <span>Explore Tasks</span>
                  </button>
                  <button
                    onClick={() => {
                      onSelectRunId(activeRun.run_id);
                      onNavigate("evaluation");
                    }}
                    className="flex-1 btn-pill-light text-[11px] py-2"
                  >
                    <Cpu className="w-3.5 h-3.5" />
                    <span>Evaluate</span>
                  </button>
                </div>
              </div>
            ) : (
              <div className="p-4 text-center text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">
                No active runs initialized.
              </div>
            )}
          </div>

          {/* 2. Middle: Recent Benchmark Runs Preview Grid */}
          <div className="bento-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Recent Runs</h3>
              <span className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] font-mono">{runs.length} total</span>
            </div>

            <div className="space-y-2">
              {runs.slice(0, 4).map((r, idx) => {
                const isSelected = r.run_id === activeRun?.run_id;
                return (
                  <div
                    key={r.run_id}
                    onClick={() => {
                      onSelectRunId(r.run_id);
                    }}
                    className={`bento-inner p-3 flex items-center justify-between cursor-pointer hover-lift transition-all ${
                      isSelected ? "border-[#7C69EF] dark:border-[#9182FF] ring-2 ring-[#7C69EF]/20" : ""
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div className="w-7 h-7 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center shrink-0">
                        <Database className="w-3.5 h-3.5" />
                      </div>
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8] truncate capitalize">
                          {r.family ? r.family.replace(/_/g, " ") : "Run"}
                        </div>
                        <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] font-mono">
                          #{r.run_id.slice(-6)} · {r.total_accepted} accepted tasks
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectRunId(r.run_id);
                          onNavigate("explorer");
                        }}
                        className="p-1.5 rounded-lg text-zinc-400 hover:text-black dark:hover:text-white transition"
                        title="Explore this run"
                      >
                        <Compass className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* 3. Bottom: Live Telemetry & Activity Feed */}
          <div className="bento-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Activity className="w-3.5 h-3.5 text-[#7C69EF] dark:text-[#9182FF]" />
                <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Evaluation activity</h3>
              </div>
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            </div>

            <div className="space-y-2">
              {allEvaluations && allEvaluations.length > 0 ? (
                allEvaluations.slice(0, 3).map((ev) => (
                  <div key={ev.evaluation_id} className="bento-inner p-3 space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-bold text-[#16161A] dark:text-[#F4F4F8] truncate max-w-[140px]">
                        {ev.model_id.replace("mock_vision_v1", "Mock Evaluator")}
                      </span>
                      <span className="font-mono font-bold text-[#7C69EF] dark:text-[#9182FF]">
                        {ev.successful_requests > 0 ? `${(ev.correct_count / ev.successful_requests * 100).toFixed(1)}% (${ev.correct_count}/${ev.successful_requests})` : "N/A"}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">
                      <span>{evaluationMode(ev)} · {ev.provider_id || "unknown provider"}</span>
                      <span className="font-mono">{ev.created_at ? new Date(ev.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "Active"}</span>
                    </div>
                    <p className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">{ev.successful_requests} scored · {ev.failed_requests} failed requests</p>
                  </div>
                ))
              ) : (
                <div className="bento-inner p-4 text-center text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">
                  {allEvaluations === null ? (loadingEvals ? "Loading evaluation history…" : "Complete evaluation history unavailable. Refresh runs to retry.") : "No model evaluations run yet."}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
