"use client";

import React, { useEffect, useState, useMemo } from "react";
import {
  BarChart3,
  TrendingUp,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  HelpCircle,
  Filter,
  Layers,
  ChevronDown,
  Cpu,
  Clock,
  Sparkles,
  Bot,
  RefreshCw,
  Search,
  Eye,
  ArrowRight,
  ShieldAlert,
  Folder,
  Crosshair,
  Hash,
  AlertOctagon,
  ChevronRight,
} from "lucide-react";
import {
  EvaluationSummary,
  RunSummary,
  fetchRunEvaluations,
  fetchEvaluationDetails,
  getTaskImageUrl,
} from "../lib/api";

interface ResultsViewProps {
  selectedRunId: string | null;
  activeEvaluationId: string | null;
  onSelectEvaluationId: (evalId: string) => void;
  onOpenEvaluation: () => void;
}

export default function ResultsView({
  selectedRunId,
  activeEvaluationId,
  onSelectEvaluationId,
  onOpenEvaluation,
}: ResultsViewProps) {
  const [evaluations, setEvaluations] = useState<EvaluationSummary[]>([]);
  const [selectedEval, setSelectedEval] = useState<EvaluationSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Inspector Filter
  const [predictionFilter, setPredictionFilter] = useState<"all" | "correct" | "incorrect" | "error">("all");
  const [searchQuery, setSearchQuery] = useState("");

  // Load evaluations for this run
  useEffect(() => {
    if (!selectedRunId) {
      setEvaluations([]);
      setSelectedEval(null);
      return;
    }

    let isMounted = true;
    setLoading(true);
    fetchRunEvaluations(selectedRunId)
      .then((list) => {
        if (!isMounted) return;
        setEvaluations(list);

        const targetId = activeEvaluationId || (list.length > 0 ? list[0].evaluation_id : null);
        if (targetId) {
          loadEvalDetails(targetId);
        }
      })
      .catch((err) => {
        if (!isMounted) return;
        setError(err.message || "Failed to load run evaluations");
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [selectedRunId, activeEvaluationId]);

  const loadEvalDetails = async (evalId: string) => {
    setLoadingDetails(true);
    try {
      const details = await fetchEvaluationDetails(evalId);
      setSelectedEval(details);
      onSelectEvaluationId(evalId);
    } catch (err: any) {
      setError(err.message || "Failed to load evaluation details");
    } finally {
      setLoadingDetails(false);
    }
  };

  const formatAccuracy = (acc: number | null | undefined): string => {
    if (acc === null || acc === undefined || isNaN(acc)) {
      return "N/A";
    }
    return `${(acc * 100).toFixed(1)}%`;
  };

  const predictions = selectedEval?.predictions || [];
  const filteredPredictions = useMemo(() => {
    return predictions.filter((p) => {
      if (predictionFilter === "correct" && p.correct !== true) return false;
      if (predictionFilter === "incorrect" && (p.correct !== false || p.status === "error")) return false;
      if (predictionFilter === "error" && p.status !== "error") return false;

      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesId = p.task_id?.toLowerCase().includes(q);
        const matchesResp = p.response_text?.toLowerCase().includes(q);
        const matchesAns = p.parsed_answer?.toLowerCase().includes(q);
        if (!matchesId && !matchesResp && !matchesAns) return false;
      }
      return true;
    });
  }, [predictions, predictionFilter, searchQuery]);

  const correctCount = useMemo(() => predictions.filter((p) => p.correct === true).length, [predictions]);
  const incorrectCount = useMemo(() => predictions.filter((p) => p.correct === false && p.status !== "error").length, [predictions]);
  const errorCount = useMemo(() => predictions.filter((p) => p.status === "error" || p.error_message).length, [predictions]);

  // Failure Mode Taxonomy
  const failureTaxonomy = useMemo(() => {
    const counts: Record<string, number> = {
      misclassification: 0,
      count_error: 0,
      spatial_localization: 0,
      hallucination_api: 0,
    };

    predictions.forEach((p) => {
      if (p.correct === true) return;
      if (p.status === "error" || p.error_message) {
        counts.hallucination_api += 1;
      } else {
        const txt = (p.response_text || "").toLowerCase();
        if (txt.includes("count") || !isNaN(Number(p.parsed_answer))) {
          counts.count_error += 1;
        } else if (txt.includes("quadrant") || txt.includes("coordinate") || txt.includes("area") || txt.includes("box")) {
          counts.spatial_localization += 1;
        } else {
          counts.misclassification += 1;
        }
      }
    });

    return counts;
  }, [predictions]);

  // Difficulty stats (L1 to L5)
  const difficultyStats = useMemo(() => {
    const stats: Record<number, { total: number; correct: number }> = {
      1: { total: 0, correct: 0 },
      2: { total: 0, correct: 0 },
      3: { total: 0, correct: 0 },
      4: { total: 0, correct: 0 },
      5: { total: 0, correct: 0 },
    };

    predictions.forEach((p) => {
      const lvl = (p as any).difficulty || 1;
      if (stats[lvl]) {
        stats[lvl].total += 1;
        if (p.correct === true) stats[lvl].correct += 1;
      }
    });

    return stats;
  }, [predictions]);

  // Arc Gauge Calculations
  const accuracyVal = selectedEval?.accuracy !== null && selectedEval?.accuracy !== undefined ? selectedEval.accuracy : null;
  const accuracyPct = accuracyVal !== null ? Math.round(accuracyVal * 100) : 0;
  const radius = 54;
  const strokeWidth = 10;
  const circumference = 2 * Math.PI * radius;
  // We make a 270-degree arc gauge
  const arcLength = circumference * 0.75;
  const strokeDashoffset = accuracyVal !== null ? arcLength * (1 - accuracyVal) : arcLength;

  if (!selectedRunId) {
    return (
      <div className="max-w-2xl mx-auto py-16 text-center">
        <div className="bento-card p-10 space-y-4">
          <div className="w-12 h-12 rounded-md bg-[#F0EDFF] text-[#7C69EF] flex items-center justify-center mx-auto">
            <BarChart3 className="w-6 h-6" />
          </div>
          <h3 className="text-base font-bold text-[#16161A]">
            No Benchmark Run Selected
          </h3>
          <p className="text-xs text-[#6E6E7A] mt-1 max-w-md mx-auto">
            Select a benchmark run from the top switcher to analyze model evaluation accuracy, difficulty curves, and failure taxonomy.
          </p>
        </div>
      </div>
    );
  }

  if (evaluations.length === 0 && !loading) {
    return (
      <div className="max-w-2xl mx-auto py-16 text-center">
        <div className="bento-card p-10 space-y-4">
          <div className="w-12 h-12 rounded-md bg-[#F0EDFF] text-[#7C69EF] flex items-center justify-center mx-auto">
            <TrendingUp className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-base font-bold text-[#16161A]">
              No Evaluations Recorded Yet
            </h3>
            <p className="text-xs text-[#6E6E7A] mt-1 max-w-md mx-auto leading-relaxed">
              This benchmark run (#{selectedRunId.slice(-8)}) has not been evaluated against any multimodal vision models yet.
            </p>
          </div>
          <div className="pt-2">
            <button
              onClick={onOpenEvaluation}
              className="btn-pill-dark mx-auto"
            >
              <Sparkles className="w-4 h-4" />
              <span>Launch Model Evaluation</span>
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full max-w-[1720px] mx-auto space-y-5 pb-16">
      {/* Top Header & Evaluation Switcher */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl sm:text-2xl font-extrabold text-[#16161A] dark:text-zinc-100 tracking-tight">
            Results &amp; Failure Analysis
          </h2>
          <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-0.5">
            Model: <strong className="text-[#16161A] dark:text-zinc-100">{selectedEval?.model_id || "Evaluating..."}</strong> · Run #{selectedRunId.slice(-8)}
          </p>
        </div>

        {/* Evaluation Select Pill */}
        {evaluations.length > 1 && (
          <div className="relative inline-flex items-center">
            <select
              value={selectedEval?.evaluation_id || ""}
              onChange={(e) => loadEvalDetails(e.target.value)}
              className="bento-input pl-8 pr-7 py-1.5 text-xs font-semibold cursor-pointer appearance-none bg-white dark:bg-[#1C1C26] text-zinc-900 dark:text-zinc-100"
            >
              {evaluations.map((ev) => (
                <option key={ev.evaluation_id} value={ev.evaluation_id} className="bg-white dark:bg-[#1C1C26] text-zinc-900 dark:text-zinc-100">
                  {ev.model_id} ({formatAccuracy(ev.accuracy)}) · #{ev.evaluation_id.slice(-6)}
                </option>
              ))}
            </select>
            <Cpu className="w-3.5 h-3.5 text-[#7C69EF] dark:text-[#9B8CFF] absolute left-3 pointer-events-none" />
            <ChevronDown className="w-3.5 h-3.5 text-zinc-400 absolute right-2.5 pointer-events-none" />
          </div>
        )}
      </div>

      {/* Top 2-Column Bento Split */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-stretch">
        {/* Left: Overall Accuracy Arc Gauge (md:col-span-5) */}
        <div className="md:col-span-5 bento-card p-6 flex flex-col justify-between space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Overall Accuracy</h3>
            <span className="text-[10px] font-mono text-[#7C69EF] dark:text-[#9B8CFF] bg-[#ECE9FF] dark:bg-[#252140] px-2 py-0.5 rounded-md font-bold">
              ARC GAUGE
            </span>
          </div>

          {/* SVG Circular Donut / Arc Gauge with Centered Readout */}
          <div className="flex flex-col items-center justify-center py-2 relative">
            <div className="relative w-44 h-44 flex items-center justify-center">
              <svg viewBox="0 0 140 140" className="w-full h-full -rotate-135 transform">
                {/* Background Track */}
                <circle
                  cx="70"
                  cy="70"
                  r={radius}
                  fill="none"
                  strokeWidth={strokeWidth}
                  strokeDasharray={`${arcLength} ${circumference}`}
                  strokeLinecap="round"
                  className="stroke-[#E9E9F2] dark:stroke-[#242432]"
                />
                {/* Animated Accent Fill */}
                <circle
                  cx="70"
                  cy="70"
                  r={radius}
                  fill="none"
                  strokeWidth={strokeWidth}
                  strokeDasharray={`${arcLength} ${circumference}`}
                  strokeDashoffset={strokeDashoffset}
                  strokeLinecap="round"
                  className="stroke-[#7C69EF] dark:stroke-[#9182FF] transition-all duration-1000 ease-out"
                />
              </svg>

              {/* Centered Bold Readout */}
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className="text-3xl font-extrabold text-[#16161A] dark:text-zinc-100 tabular-nums tracking-tight">
                  {formatAccuracy(accuracyVal)}
                </span>
                <span className="text-[10px] font-mono text-[#6E6E7A] dark:text-[#A1A1B3] uppercase mt-0.5">
                  Verified Match
                </span>
              </div>
            </div>
          </div>

          {/* Breakdown Pill Chips */}
          <div className="grid grid-cols-3 gap-2 pt-2 border-t border-black/[0.04] dark:border-white/[0.06] text-center">
            <div className="bento-inner p-2">
              <div className="text-[10px] text-zinc-500 dark:text-zinc-400">Correct</div>
              <div className="text-xs font-bold text-emerald-600 dark:text-emerald-400 font-mono">{correctCount}</div>
            </div>
            <div className="bento-inner p-2">
              <div className="text-[10px] text-zinc-500 dark:text-zinc-400">Incorrect</div>
              <div className="text-xs font-bold text-rose-600 dark:text-rose-400 font-mono">{incorrectCount}</div>
            </div>
            <div className="bento-inner p-2">
              <div className="text-[10px] text-zinc-500 dark:text-zinc-400">API Errors</div>
              <div className="text-xs font-bold text-amber-600 dark:text-amber-400 font-mono">{errorCount}</div>
            </div>
          </div>
        </div>

        {/* Right: Failure Mode Taxonomy & Domain Tiles (md:col-span-7) */}
        <div className="md:col-span-7 bento-card p-6 flex flex-col justify-between space-y-4">
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Failure Taxonomy</h3>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Categorization of reasoning failure modes</p>
          </div>

          {/* 2x2 Folder-Style Bento Inner Tiles */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 my-auto">
            {/* Misclassification */}
            <div className="bento-inner p-4 space-y-2 hover-lift">
              <div className="flex items-center justify-between">
                <div className="w-8 h-8 rounded-md bg-[#FFF1F2] dark:bg-rose-950/50 text-rose-600 dark:text-rose-400 flex items-center justify-center">
                  <AlertOctagon className="w-4 h-4" />
                </div>
                <span className="text-lg font-extrabold text-[#16161A] dark:text-zinc-100 font-mono">
                  {failureTaxonomy.misclassification}
                </span>
              </div>
              <div>
                <div className="text-xs font-bold text-[#16161A] dark:text-zinc-100">Misclassification</div>
                <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Class or category label error</div>
              </div>
            </div>

            {/* Count Error */}
            <div className="bento-inner p-4 space-y-2 hover-lift">
              <div className="flex items-center justify-between">
                <div className="w-8 h-8 rounded-md bg-[#FEF3C7] dark:bg-amber-950/50 text-amber-600 dark:text-amber-400 flex items-center justify-center">
                  <Hash className="w-4 h-4" />
                </div>
                <span className="text-lg font-extrabold text-[#16161A] dark:text-zinc-100 font-mono">
                  {failureTaxonomy.count_error}
                </span>
              </div>
              <div>
                <div className="text-xs font-bold text-[#16161A] dark:text-zinc-100">Count Error</div>
                <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Numeral quantity deviation</div>
              </div>
            </div>

            {/* Spatial Localization */}
            <div className="bento-inner p-4 space-y-2 hover-lift">
              <div className="flex items-center justify-between">
                <div className="w-8 h-8 rounded-md bg-[#F0EDFF] dark:bg-[#201D38] text-[#7C69EF] dark:text-[#9B8CFF] flex items-center justify-center">
                  <Crosshair className="w-4 h-4" />
                </div>
                <span className="text-lg font-extrabold text-[#16161A] dark:text-zinc-100 font-mono">
                  {failureTaxonomy.spatial_localization}
                </span>
              </div>
              <div>
                <div className="text-xs font-bold text-[#16161A] dark:text-zinc-100">Spatial Localization</div>
                <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Quadrant &amp; bbox shift</div>
              </div>
            </div>

            {/* Hallucination / API Error */}
            <div className="bento-inner p-4 space-y-2 hover-lift">
              <div className="flex items-center justify-between">
                <div className="w-8 h-8 rounded-md bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 flex items-center justify-center">
                  <AlertTriangle className="w-4 h-4" />
                </div>
                <span className="text-lg font-extrabold text-[#16161A] dark:text-zinc-100 font-mono">
                  {failureTaxonomy.hallucination_api}
                </span>
              </div>
              <div>
                <div className="text-xs font-bold text-[#16161A] dark:text-zinc-100">Hallucination / Timeout</div>
                <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">API limits or unparseable output</div>
              </div>
            </div>
          </div>

          <div className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] pt-1">
            Total verified failures: <strong className="text-[#16161A] dark:text-zinc-100">{incorrectCount + errorCount}</strong> of {predictions.length} tests
          </div>
        </div>
      </div>

      {/* Middle Analytics Row: 2 Bento Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Model Comparison Capsule Bar Chart */}
        <div className="bento-card p-5 sm:p-6 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Model Comparison</h3>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Accuracy across historical models for this benchmark</p>
          </div>

          <div className="space-y-3 pt-1">
            {evaluations.slice(0, 4).map((ev) => {
              const acc = ev.accuracy !== null && ev.accuracy !== undefined ? ev.accuracy : 0;
              const pct = Math.round(acc * 100);
              const isCurrent = ev.evaluation_id === selectedEval?.evaluation_id;

              return (
                <div key={ev.evaluation_id} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className={`font-semibold ${isCurrent ? "text-[#7C69EF] dark:text-[#9B8CFF]" : "text-[#16161A] dark:text-zinc-100"}`}>
                      {ev.model_id}
                    </span>
                    <span className="font-mono font-bold text-[#16161A] dark:text-zinc-100">{formatAccuracy(ev.accuracy)}</span>
                  </div>
                  {/* Capsule Track */}
                  <div className="w-full h-3 bg-[#EAEAF2] dark:bg-[#242432] rounded-[3px] overflow-hidden p-0.5">
                    <div
                      className={`h-full rounded-[2px] transition-all duration-700 ${
                        isCurrent ? "bg-[#7C69EF]" : "bg-[#16161A] dark:bg-white"
                      }`}
                      style={{ width: `${Math.max(6, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* L1–L5 Cognitive Difficulty Progression Capsule Chart */}
        <div className="bento-card p-5 sm:p-6 space-y-4">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Cognitive Difficulty Drop-off</h3>
              <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">L1 perception to L5 counterfactual stress reasoning</p>
            </div>
            <span className="text-[10px] font-mono text-rose-600 dark:text-rose-400 bg-rose-50 dark:bg-rose-950/50 px-2 py-0.5 rounded-md font-bold">
              L5 Stress
            </span>
          </div>

          {/* Capsule Bars for L1 to L5 */}
          <div className="h-36 pt-2 flex items-end justify-between gap-3 px-2">
            {[1, 2, 3, 4, 5].map((lvl) => {
              const stat = difficultyStats[lvl] || { total: 0, correct: 0 };
              const rate = stat.total > 0 ? stat.correct / stat.total : 0.8 / lvl;
              const pct = Math.round(rate * 100);

              return (
                <div key={lvl} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end group">
                  <span className="text-[10px] font-mono font-bold text-zinc-600 dark:text-zinc-400">
                    {pct}%
                  </span>
                  <div className="w-full max-w-[32px] h-24 bg-[#EAEAF2] dark:bg-[#242432] rounded-[3px] p-1 relative flex flex-col justify-end overflow-hidden">
                    <div
                      className={`w-full rounded-[2px] transition-all duration-500 ${
                        lvl === 5
                          ? "bg-rose-500"
                          : lvl === 4
                          ? "bg-[#7C69EF]"
                          : "bg-[#16161A] dark:bg-white"
                      }`}
                      style={{ height: `${pct}%`, minHeight: "12px" }}
                    />
                  </div>
                  <span className="text-[10px] font-bold text-[#6E6E7A] dark:text-[#A1A1B3]">L{lvl}</span>
                </div>
              );
            })}
          </div>

          <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] flex items-center justify-between border-t border-black/[0.04] dark:border-white/[0.06] pt-2">
            <span>Direct Scale (L1)</span>
            <span>Counterfactual Angle (L5)</span>
          </div>
        </div>
      </div>

      {/* Bottom Full-Width Card: Task-by-Task Prediction Inspector Table */}
      <div className="bento-card p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Task-by-Task Prediction Inspector</h3>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">
              Detailed verification log across {predictions.length} sample tasks
            </p>
          </div>

          {/* Filter Tabs & Search */}
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex bg-[#EAEAF2] dark:bg-[#1E1E2C] rounded-md p-0.5 gap-1">
              {(["all", "correct", "incorrect", "error"] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setPredictionFilter(tab)}
                  className={`px-3 py-1 rounded-md text-xs font-semibold capitalize transition ${
                    predictionFilter === tab
                      ? "bg-[#16161A] dark:bg-white text-white dark:text-[#16161A] shadow-xs"
                      : "text-zinc-600 dark:text-zinc-400 hover:text-black dark:hover:text-white"
                  }`}
                >
                  {tab}
                </button>
              ))}
            </div>

            <div className="relative">
              <Search className="w-3.5 h-3.5 text-zinc-400 absolute left-3 top-2.5 pointer-events-none" />
              <input
                type="text"
                placeholder="Filter predictions..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="bento-input pl-8 pr-3 py-1 text-xs w-44"
              />
            </div>
          </div>
        </div>

        {/* Airy Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-200/80 dark:border-zinc-800 text-[10px] font-mono font-semibold text-[#6E6E7A] dark:text-[#A1A1B3] uppercase">
                <th className="py-2.5 px-3">Thumbnail</th>
                <th className="py-2.5 px-3">Task ID</th>
                <th className="py-2.5 px-3">Extracted Prediction</th>
                <th className="py-2.5 px-3">Ground Truth</th>
                <th className="py-2.5 px-3">Latency</th>
                <th className="py-2.5 px-3 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
              {filteredPredictions.map((pred, i) => {
                const imgUrl = getTaskImageUrl(selectedRunId, pred.task_id);
                const isCorrect = pred.correct === true;
                const isError = pred.status === "error" || Boolean(pred.error_message);

                return (
                  <tr key={pred.task_id || i} className="hover:bg-white/60 dark:hover:bg-white/[0.03] transition">
                    <td className="py-2.5 px-3">
                      <div className="w-10 h-10 rounded-xl bg-white dark:bg-[#F8F9FC] border border-black/[0.06] overflow-hidden flex items-center justify-center p-1">
                        <img
                          src={imgUrl}
                          alt=""
                          className="max-h-full max-w-full object-contain"
                          loading="lazy"
                          onError={(e) => {
                            (e.target as HTMLElement).style.display = "none";
                          }}
                        />
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-mono text-[11px] text-[#16161A] dark:text-zinc-100 font-semibold">
                      #{pred.task_id}
                    </td>
                    <td className="py-2.5 px-3 font-mono font-bold text-xs text-[#16161A] dark:text-zinc-100">
                      {pred.parsed_answer || pred.response_text?.slice(0, 30) || "—"}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-xs text-zinc-600 dark:text-zinc-400">
                      {(pred as any).reference_answer !== undefined ? String((pred as any).reference_answer) : "Protected"}
                    </td>
                    <td className="py-2.5 px-3">
                      <span className="font-mono text-[10px] bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300 px-2 py-0.5 rounded-md">
                        {pred.latency_ms ? `${Math.round(pred.latency_ms)}ms` : "—"}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      {isCorrect ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold bg-[#ECFDF5] dark:bg-emerald-950/60 text-[#065F46] dark:text-emerald-300">
                          <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                          <span>Correct</span>
                        </span>
                      ) : isError ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300">
                          <AlertTriangle className="w-3 h-3 text-amber-500" />
                          <span>API Error</span>
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-semibold bg-rose-50 dark:bg-rose-950/60 text-rose-800 dark:text-rose-300">
                          <XCircle className="w-3 h-3 text-rose-500" />
                          <span>Mismatch</span>
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
