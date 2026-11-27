"use client";

import React, { useEffect, useState, useMemo, useRef } from "react";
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
import { difficultyMetrics, evaluationMode, liveEvaluations } from "../lib/metrics";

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
  const requestVersion = useRef(0);

  // Inspector Filter
  const [predictionFilter, setPredictionFilter] = useState<"all" | "correct" | "incorrect" | "error">("all");
  const [searchQuery, setSearchQuery] = useState("");

  // Load evaluations for this run
  useEffect(() => {
    const version = ++requestVersion.current;
    setSelectedEval(null);
    setError(null);
    setLoadingDetails(false);
    if (!selectedRunId) {
      setEvaluations([]);
      setSelectedEval(null);
      return;
    }

    setLoading(true);
    fetchRunEvaluations(selectedRunId)
      .then(async (list) => {
        if (version !== requestVersion.current) return;
        setEvaluations(list);
        const targetId = list.some(item => item.evaluation_id === activeEvaluationId)
          ? activeEvaluationId : list[0]?.evaluation_id;
        if (targetId) {
          const details = await fetchEvaluationDetails(targetId);
          if (version === requestVersion.current && details.run_id === selectedRunId) setSelectedEval(details);
        }
      })
      .catch((err) => {
        if (version !== requestVersion.current) return;
        setError(err.message || "Failed to load run evaluations");
      })
      .finally(() => {
        if (version === requestVersion.current) setLoading(false);
      });

    return () => {
      requestVersion.current += 1;
    };
  }, [selectedRunId, activeEvaluationId]);

  const loadEvalDetails = async (evalId: string) => {
    const version = ++requestVersion.current;
    setLoadingDetails(true);
    setError(null);
    try {
      const details = await fetchEvaluationDetails(evalId);
      if (version !== requestVersion.current || details.run_id !== selectedRunId) return;
      setSelectedEval(details);
      onSelectEvaluationId(evalId);
    } catch (err: any) {
      if (version === requestVersion.current) setError(err.message || "Failed to load evaluation details");
    } finally {
      if (version === requestVersion.current) setLoadingDetails(false);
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
      if (predictionFilter === "correct" && (p.status !== "succeeded" || p.correct !== true)) return false;
      if (predictionFilter === "incorrect" && (p.status !== "succeeded" || p.correct !== false)) return false;
      if (predictionFilter === "error" && p.status !== "failed") return false;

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

  const correctCount = selectedEval?.correct_count ?? 0;
  const scoredCount = selectedEval?.successful_requests ?? 0;
  const incorrectCount = Math.max(0, scoredCount - correctCount);
  const errorCount = selectedEval?.failed_requests ?? 0;

  const difficultyStats = difficultyMetrics(selectedEval?.difficulty_breakdown);
  const comparisons = liveEvaluations(evaluations);

  // Arc Gauge Calculations
  const accuracyVal = scoredCount > 0 ? correctCount / scoredCount : null;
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

  if (loading || (loadingDetails && !selectedEval)) {
    return <div className="bento-card p-8 text-sm" role="status">Loading persisted evaluation results…</div>;
  }

  if (error) {
    return <div className="bento-card p-8 text-sm text-rose-700 dark:text-rose-300" role="alert">{error} Select this run again or refresh the page to retry.</div>;
  }

  if (evaluations.length === 0) {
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
          {selectedEval && <p className="text-xs font-semibold mt-1">{evaluationMode(selectedEval)} · Provider: {selectedEval.provider_id || "unverified"}</p>}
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
                  {ev.model_id} · {evaluationMode(ev)} · {formatAccuracy(ev.successful_requests > 0 ? ev.correct_count / ev.successful_requests : null)} ({ev.correct_count}/{ev.successful_requests}) · #{ev.evaluation_id.slice(-6)}
                </option>
              ))}
            </select>
            <Cpu className="w-3.5 h-3.5 text-[#7C69EF] dark:text-[#9B8CFF] absolute left-3 pointer-events-none" />
            <ChevronDown className="w-3.5 h-3.5 text-zinc-400 absolute right-2.5 pointer-events-none" />
          </div>
        )}
      </div>

      {!!selectedEval?.checkpoint_version && selectedEval.checkpoint_counts && <div className="bento-card p-4 text-xs space-y-2" role="status">
        <p className="font-semibold">Evaluation status: {selectedEval.status}</p>
        <p>{selectedEval.checkpoint_counts.completed} completed · {selectedEval.checkpoint_counts.pending} pending · {selectedEval.checkpoint_counts.in_flight} in flight · {selectedEval.checkpoint_counts.uncertain} uncertain</p>
        {!["completed", "partial"].includes(selectedEval.status) && <p>These scores cover committed responses only. This is an incomplete evaluation and is excluded from live comparisons. Pending work requires explicit recovery; uncertain requests are not replayed automatically.</p>}
        <button type="button" className="btn-pill-light" onClick={onOpenEvaluation}>Open evaluation progress and recovery</button>
      </div>}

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
                  {selectedEval ? evaluationMode(selectedEval) : "N/A"}
                </span>
                <span className="text-[10px] font-mono text-[#6E6E7A] dark:text-[#A1A1B3]">{correctCount}/{scoredCount} scored</span>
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

        {/* Category accuracy is measured from persisted scorer records. */}
        <div className="md:col-span-7 bento-card p-6 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Accuracy by question category</h3>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Correct / scored responses. Request failures are separate; this does not infer why a model was wrong.</p>
          </div>
          {Object.keys(selectedEval?.task_type_breakdown ?? {}).length === 0 ? <p className="text-xs">No category samples available.</p> :
            <div className="overflow-x-auto"><table className="w-full text-left text-xs">
              <thead><tr><th className="py-2">Category</th><th>Accuracy</th><th>Incorrect</th><th>Failed requests</th></tr></thead>
              <tbody>{Object.entries(selectedEval?.task_type_breakdown ?? {}).map(([category, row]) => {
                const scored = Math.max(0, row.total - row.failed);
                return <tr key={category} className="border-t border-black/[0.05] dark:border-white/[0.06]">
                  <td className="py-2">{category.replace(/_/g, " ")}</td>
                  <td>{formatAccuracy(scored > 0 ? row.correct / scored : null)} ({row.correct}/{scored})</td>
                  <td>{Math.max(0, scored - row.correct)}</td><td>{row.failed}</td>
                </tr>;
              })}</tbody>
            </table></div>}
          <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">{correctCount} correct / {scoredCount} scored responses; {incorrectCount} incorrect; {errorCount} failed requests (unscored).</p>
          <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Mean successful-request latency: {predictions.filter(p => p.status === "succeeded").length > 0 ? `${Math.round(predictions.filter(p => p.status === "succeeded").reduce((sum, p) => sum + p.latency_ms, 0) / predictions.filter(p => p.status === "succeeded").length)} ms` : "N/A"}</p>
        </div>
      </div>

      {/* Middle Analytics Row: 2 Bento Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Model Comparison Capsule Bar Chart */}
        <div className="bento-card p-5 sm:p-6 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Model Comparison</h3>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Verified live evaluations for this benchmark. Simulated and unverified results are excluded.</p>
            {(() => {
              const hashes = new Set(comparisons.slice(0, 4).map((ev) => ev.provenance?.task_set_sha256).filter(Boolean));
              const counts = new Set(comparisons.slice(0, 4).map((ev) => ev.total_tasks));
              if (comparisons.length > 1 && (hashes.size > 1 || (hashes.size === 0 && counts.size > 1))) {
                return (
                  <p className="text-[11px] font-semibold text-amber-700 dark:text-amber-300 mt-1" role="status">
                    Not directly comparable — task sets differ across compared evaluations.
                  </p>
                );
              }
              return null;
            })()}
          </div>

          <div className="space-y-3 pt-1">
            {comparisons.length === 0 && <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">No verified live evaluations available.</p>}
            {comparisons.slice(0, 4).map((ev) => {
              const acc = ev.successful_requests > 0 ? ev.correct_count / ev.successful_requests : 0;
              const pct = Math.round(acc * 100);
              const isCurrent = ev.evaluation_id === selectedEval?.evaluation_id;
              const selectedHash = selectedEval?.provenance?.task_set_sha256;
              const evHash = ev.provenance?.task_set_sha256;
              const differentSet = Boolean(selectedHash && evHash && selectedHash !== evHash);

              return (
                <div key={ev.evaluation_id} className="space-y-1">
                  <div className="flex items-center justify-between text-xs gap-2">
                    <span className={`font-semibold truncate ${isCurrent ? "text-[#7C69EF] dark:text-[#9B8CFF]" : "text-[#16161A] dark:text-zinc-100"}`}>
                      {ev.model_id}{differentSet ? " (different task set)" : ""}
                    </span>
                    <span className="font-mono font-bold text-[#16161A] dark:text-zinc-100 shrink-0">{formatAccuracy(acc)} ({ev.correct_count}/{ev.successful_requests})</span>
                  </div>
                  {/* Capsule Track */}
                  <div className="w-full h-3 bg-[#EAEAF2] dark:bg-[#242432] rounded-[3px] overflow-hidden p-0.5">
                    <div
                      className={`h-full rounded-[2px] transition-all duration-700 ${
                        isCurrent ? "bg-[#7C69EF]" : "bg-[#16161A] dark:bg-white"
                      }`}
                      style={{ width: `${pct}%` }}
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
              <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Persisted correct / scored responses by level. Failed requests are excluded.</p>
            </div>
          </div>

          {/* Capsule Bars for L1 to L5 */}
          <div className="h-36 pt-2 flex items-end justify-between gap-3 px-2">
            {difficultyStats.map((stat) => {
              const lvl = stat.level;
              const pct = stat.accuracy === null ? 0 : Math.round(stat.accuracy * 100);

              return (
                <div key={lvl} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end group">
                  <span className="text-[10px] font-mono font-bold text-zinc-600 dark:text-zinc-400">
                    {stat.accuracy === null ? "N/A" : `${pct}%`}
                  </span>
                  <span className="text-[10px] font-mono text-zinc-500" title={`${stat.correct} correct / ${stat.scored} scored; ${stat.failed} failed requests`}>{stat.correct}/{stat.scored}</span>
                  <div className="w-full max-w-[32px] h-24 bg-[#EAEAF2] dark:bg-[#242432] rounded-[3px] p-1 relative flex flex-col justify-end overflow-hidden">
                    <div
                      className={`w-full rounded-[2px] transition-all duration-500 ${
                        lvl === 5
                          ? "bg-rose-500"
                          : lvl === 4
                          ? "bg-[#7C69EF]"
                          : "bg-[#16161A] dark:bg-white"
                      }`}
                      style={{ height: `${pct}%` }}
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
                const isCorrect = pred.status === "succeeded" && pred.correct === true;
                const isError = pred.status === "failed";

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
