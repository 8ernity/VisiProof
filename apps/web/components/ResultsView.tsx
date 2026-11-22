"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, XCircle, AlertCircle, BarChart3, TrendingUp, Layers, RefreshCw, Filter, Clock } from "lucide-react";
import { fetchEvaluationDetails, EvaluationSummary } from "../lib/api";

interface ResultsViewProps {
  evaluationId: string;
}

export const ResultsView: React.FC<ResultsViewProps> = ({ evaluationId }) => {
  const [evaluation, setEvaluation] = useState<EvaluationSummary | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [predictionFilter, setPredictionFilter] = useState<"all" | "failures" | "correct">("all");

  useEffect(() => {
    if (evaluationId) {
      loadData();
    }
  }, [evaluationId]);

  const loadData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchEvaluationDetails(evaluationId);
      setEvaluation(data);
    } catch (err: any) {
      setError(err.message || "Failed to load evaluation results.");
    } finally {
      setIsLoading(false);
    }
  };

  if (isLoading) {
    return (
      <div className="p-12 text-center bg-white rounded-xl border border-slate-200">
        <div className="w-8 h-8 border-3 border-indigo-600 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
        <p className="text-sm font-medium text-slate-600">Loading benchmark evaluation metrics...</p>
      </div>
    );
  }

  if (error || !evaluation) {
    return (
      <div className="p-6 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-sm">
        {error || "Evaluation not found."}
      </div>
    );
  }

  const predictions = evaluation.predictions || [];
  const filteredPredictions = predictions.filter((p) => {
    if (predictionFilter === "failures") return p.correct === false || p.status === "failed";
    if (predictionFilter === "correct") return p.correct === true;
    return true;
  });

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-black text-[#14203E] tracking-tight">Evaluation Analytics</h1>
            <span className="font-mono text-xs clay-badge-recessed text-[#6758F3] px-3 py-1 rounded-full font-bold">
              {evaluation.model_id}
            </span>
            {evaluation.is_mock && (
              <span className="text-xs bg-amber-100 text-amber-800 font-bold px-3 py-1 rounded-full border border-amber-200">
                Mock Inference Mode
              </span>
            )}
          </div>
          <p className="text-xs font-bold text-slate-500 mt-1.5">
            Run: <strong className="font-mono text-[#14203E]">{evaluation.run_id}</strong> • ID: <span className="font-mono">{evaluation.evaluation_id}</span>
          </p>
        </div>

        <button
          onClick={loadData}
          className="clay-btn flex items-center space-x-1.5 text-xs font-black text-[#14203E] px-4 py-2 border border-white self-start sm:self-auto"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      {/* Top Level KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 sm:gap-5">
        <div className="clay-card-tile p-5 rounded-[24px] border-2 border-white/95">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500 mb-1">
            <span>Overall Accuracy</span>
            <TrendingUp className="w-4 h-4 text-[#F96C4F]" />
          </div>
          <div className="text-3xl font-black font-mono text-[#F96C4F]">
            {evaluation.accuracy !== null && evaluation.accuracy !== undefined
              ? `${(evaluation.accuracy * 100).toFixed(1)}%`
              : "N/A"}
          </div>
          <span className="text-[11px] font-semibold text-slate-400 mt-1 block">
            {evaluation.accuracy !== null && evaluation.accuracy !== undefined
              ? `${evaluation.correct_count} of ${evaluation.successful_requests} correct`
              : "0 successful requests"}
          </span>
        </div>

        <div className="clay-card-tile p-5 rounded-[24px] border-2 border-white/95">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500 mb-1">
            <span>Evaluated Tasks</span>
            <BarChart3 className="w-4 h-4 text-[#6758F3]" />
          </div>
          <div className="text-3xl font-black font-mono text-[#14203E]">
            {evaluation.evaluated_tasks}
          </div>
          <span className="text-[11px] font-semibold text-slate-400 mt-1 block">
            Out of {evaluation.total_tasks} benchmark tasks
          </span>
        </div>

        <div className="clay-card-tile p-5 rounded-[24px] border-2 border-white/95">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500 mb-1">
            <span>Successful Inferences</span>
            <CheckCircle2 className="w-4 h-4 text-[#059669]" />
          </div>
          <div className="text-3xl font-black font-mono text-[#059669]">
            {evaluation.successful_requests}
          </div>
          <span className="text-[11px] font-semibold text-slate-400 mt-1 block">100% valid responses scored</span>
        </div>

        <div className="clay-card-tile p-5 rounded-[24px] border-2 border-white/95">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500 mb-1">
            <span>API Job Failures</span>
            <AlertCircle className="w-4 h-4 text-rose-500" />
          </div>
          <div className="text-3xl font-black font-mono text-rose-500">
            {evaluation.failed_requests}
          </div>
          <span className="text-[11px] font-semibold text-slate-400 mt-1 block">Scored as unevaluated, not wrong</span>
        </div>
      </div>

      {/* Difficulty & Task Type Breakdowns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Difficulty Progression Breakdown */}
        <div className="clay-card p-6 md:p-7 rounded-[28px] border-2 border-white/95 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-black text-[#14203E]">Accuracy by Reasoning Difficulty (L1–L5)</h2>
            <span className="text-xs font-bold clay-badge-recessed px-2.5 py-0.5 rounded-full text-slate-600">Cognitive Staircase</span>
          </div>

          <div className="space-y-3.5">
            {Object.entries(evaluation.difficulty_breakdown || {}).map(([lvl, stats]) => {
              const pct = (stats.accuracy * 100).toFixed(0);
              return (
                <div key={lvl} className="space-y-1.5">
                  <div className="flex justify-between text-xs font-bold text-[#14203E]">
                    <span>{lvl}</span>
                    <span className="font-mono text-slate-700">{pct}% ({stats.correct}/{stats.total})</span>
                  </div>
                  <div className="w-full clay-badge-recessed rounded-full h-3 overflow-hidden p-0.5">
                    <div
                      className={`h-full rounded-full transition-all duration-500 shadow-[inset_0_1px_2px_#fff] ${
                        stats.accuracy >= 0.7
                          ? "bg-gradient-to-r from-[#34D399] to-[#059669]"
                          : stats.accuracy >= 0.4
                          ? "bg-gradient-to-r from-[#FBBF24] to-[#D97706]"
                          : "bg-gradient-to-r from-[#FB7185] to-[#E11D48]"
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Task Type Breakdown */}
        <div className="clay-card p-6 md:p-7 rounded-[28px] border-2 border-white/95 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-black text-[#14203E]">Accuracy by Question / Task Type</h2>
            <span className="text-xs font-bold clay-badge-recessed px-2.5 py-0.5 rounded-full text-slate-600">Operation Granularity</span>
          </div>

          <div className="space-y-3.5">
            {Object.entries(evaluation.task_type_breakdown || {}).map(([ttype, stats]) => {
              const pct = (stats.accuracy * 100).toFixed(0);
              return (
                <div key={ttype} className="space-y-1.5">
                  <div className="flex justify-between text-xs font-bold text-[#14203E] font-mono">
                    <span className="truncate max-w-[200px]">{ttype}</span>
                    <span className="text-slate-700">{pct}% ({stats.correct}/{stats.total})</span>
                  </div>
                  <div className="w-full clay-badge-recessed rounded-full h-3 overflow-hidden p-0.5">
                    <div
                      className={`h-full rounded-full transition-all duration-500 shadow-[inset_0_1px_2px_#fff] ${
                        stats.accuracy >= 0.7
                          ? "bg-gradient-to-r from-[#34D399] to-[#059669]"
                          : stats.accuracy >= 0.4
                          ? "bg-gradient-to-r from-[#FBBF24] to-[#D97706]"
                          : "bg-gradient-to-r from-[#FB7185] to-[#E11D48]"
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Prediction & Failure Inspector */}
      <div className="clay-card p-6 md:p-8 rounded-[32px] border-2 border-white/95 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100/80 pb-4">
          <div>
            <h2 className="text-base font-black text-[#14203E]">Task Predictions &amp; Failure Inspector</h2>
            <p className="text-xs font-medium text-slate-500 mt-0.5">
              Detailed inspection of raw model outputs, extracted answers, and ground-truth comparisons.
            </p>
          </div>

          {/* Filter toggle */}
          <div className="clay-badge-recessed p-1 rounded-full flex items-center gap-1 self-start sm:self-auto">
            <button
              onClick={() => setPredictionFilter("all")}
              className={`px-3.5 py-1.5 rounded-full text-xs font-black transition-all ${
                predictionFilter === "all"
                  ? "bg-white text-[#14203E] shadow-[0_3px_8px_rgba(25,65,120,0.15),inset_0_1.5px_2px_#fff]"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              All ({predictions.length})
            </button>
            <button
              onClick={() => setPredictionFilter("failures")}
              className={`px-3.5 py-1.5 rounded-full text-xs font-black transition-all ${
                predictionFilter === "failures"
                  ? "bg-white text-rose-600 shadow-[0_3px_8px_rgba(225,29,72,0.2),inset_0_1.5px_2px_#fff]"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Failures ({predictions.filter((p) => !p.correct).length})
            </button>
            <button
              onClick={() => setPredictionFilter("correct")}
              className={`px-3.5 py-1.5 rounded-full text-xs font-black transition-all ${
                predictionFilter === "correct"
                  ? "bg-white text-[#059669] shadow-[0_3px_8px_rgba(5,150,105,0.2),inset_0_1.5px_2px_#fff]"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Correct ({predictions.filter((p) => p.correct).length})
            </button>
          </div>
        </div>

        {/* Prediction Items */}
        <div className="space-y-3.5">
          {filteredPredictions.map((pred, i) => (
            <div
              key={i}
              className={`clay-card-tile p-4.5 rounded-[22px] border-2 border-white/95 text-xs space-y-2.5 transition-all`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono font-black text-[#14203E]">{pred.task_id}</span>
                <div className="flex items-center space-x-2">
                  <span className="text-[11px] font-bold text-slate-400 font-mono">{pred.latency_ms.toFixed(0)} ms</span>
                  <span
                    className={`font-black px-2.5 py-0.5 rounded-full text-[10px] ${
                      pred.correct
                        ? "clay-pill-validated"
                        : pred.status === "failed"
                        ? "clay-pill-l3"
                        : "clay-pill-l5"
                    }`}
                  >
                    {pred.correct ? "CORRECT" : pred.status === "failed" ? "API FAILED" : "INCORRECT"}
                  </span>
                </div>
              </div>

              {/* Response Details */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
                <div className="clay-badge-recessed p-3 rounded-xl border border-white/80">
                  <span className="text-[11px] text-slate-500 font-black block mb-0.5">Model Response:</span>
                  <p className="text-slate-800 italic line-clamp-3 font-serif">{pred.response_text || "No response received"}</p>
                </div>
                <div className="clay-badge-recessed p-3 rounded-xl border border-white/80">
                  <span className="text-[11px] text-slate-500 font-black block mb-0.5">Extracted Candidate:</span>
                  <span className="font-mono font-black text-[#14203E]">{pred.parsed_answer || "N/A"}</span>
                  {pred.error_message && (
                    <p className="text-rose-600 text-[11px] mt-1 font-mono font-bold">{pred.error_message}</p>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
