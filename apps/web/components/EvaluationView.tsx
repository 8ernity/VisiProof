"use client";

import React, { useState, useEffect } from "react";
import {
  Cpu,
  PlayCircle,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  History,
  KeyRound,
  ArrowRight,
  RotateCw,
  Zap,
  ShieldAlert,
  Bot,
  Brain,
  Layers,
  ChevronRight,
  ExternalLink,
  Check,
} from "lucide-react";
import {
  RunSummary,
  EvaluationSummary,
  startEvaluation,
  fetchRunEvaluations,
} from "../lib/api";

interface EvaluationViewProps {
  selectedRunId: string | null;
  runs: RunSummary[];
  apiKeyOverride: string;
  reviewerKey: string;
  onNavigateToResults: (evalId: string) => void;
  onOpenGenerator: () => void;
}

interface ModelOption {
  id: string;
  name: string;
  provider: "mock" | "openrouter";
  description: string;
  badge: string;
  tagline: string;
}

const AVAILABLE_MODELS: ModelOption[] = [
  {
    id: "mock_vision_v1",
    name: "Mock Vision Evaluator",
    provider: "mock",
    description: "Deterministic offline simulation with realistic metrological error distribution. Zero cost.",
    badge: "Local Mock",
    tagline: "Offline Simulator",
  },
  {
    id: "openai/gpt-4o",
    name: "OpenAI GPT-4o",
    provider: "openrouter",
    description: "Flagship omni-modal visual reasoning architecture for fine dial tick reading and defect classification.",
    badge: "OpenRouter",
    tagline: "Frontier Vision",
  },
  {
    id: "anthropic/claude-3.5-sonnet",
    name: "Anthropic Claude 3.5 Sonnet",
    provider: "openrouter",
    description: "SOTA visual reasoning model with exceptional scientific bar chart analysis and sub-interval interpolation.",
    badge: "OpenRouter",
    tagline: "SOTA Reasoning",
  },
  {
    id: "google/gemini-pro-1.5",
    name: "Google Gemini 1.5 Pro",
    provider: "openrouter",
    description: "Long-context multimodal architecture capable of high-density tabular chart aggregation queries.",
    badge: "OpenRouter",
    tagline: "High Capacity",
  },
];

export default function EvaluationView({
  selectedRunId,
  runs,
  apiKeyOverride,
  reviewerKey,
  onNavigateToResults,
  onOpenGenerator,
}: EvaluationViewProps) {
  const currentRun = runs.find((r) => r.run_id === selectedRunId) || null;
  const maxAvailableTasks = currentRun?.total_accepted || currentRun?.total_generated || 10;

  const [selectedModelId, setSelectedModelId] = useState<string>("mock_vision_v1");
  const [sampleSize, setSampleSize] = useState<number>(Math.min(10, maxAvailableTasks));
  const [localApiKey, setLocalApiKey] = useState<string>(apiKeyOverride);

  // Execution state
  const [isRunning, setIsRunning] = useState(false);
  const [progressMsg, setProgressMsg] = useState("");
  const [progressPercent, setProgressPercent] = useState(0);
  const [evalError, setEvalError] = useState<string | null>(null);

  // Past evaluations for this run
  const [evaluations, setEvaluations] = useState<EvaluationSummary[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // Adapt sample size when run changes
  useEffect(() => {
    if (currentRun) {
      const runTotal = currentRun.total_accepted || currentRun.total_generated || 10;
      setSampleSize((prev) => Math.min(prev, runTotal) || runTotal);
    }
  }, [currentRun]);

  // Sync apiKeyOverride
  useEffect(() => {
    if (apiKeyOverride) setLocalApiKey(apiKeyOverride);
  }, [apiKeyOverride]);

  // Load evaluations history
  const loadHistory = async () => {
    if (!selectedRunId) return;
    setLoadingHistory(true);
    try {
      const list = await fetchRunEvaluations(selectedRunId);
      setEvaluations(list);
    } catch {
      // ignore
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, [selectedRunId]);

  // Handle Trigger Evaluation
  const handleRunEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRunId) return;

    const selectedModel = AVAILABLE_MODELS.find((m) => m.id === selectedModelId);
    if (!selectedModel) return;

    if (selectedModel.provider === "openrouter" && !localApiKey && !reviewerKey) {
      setEvalError(
        "OpenRouter live evaluation requires either a session OpenRouter API Key or Reviewer Key authorization."
      );
      return;
    }

    setIsRunning(true);
    setEvalError(null);
    setProgressPercent(20);
    setProgressMsg("Dispatching visual challenges to model inference pipeline...");

    try {
      setProgressPercent(50);
      setProgressMsg(`Sending benchmark queries to ${selectedModel.name}...`);

      const payload: {
        model_id: string;
        provider: string;
        api_key?: string;
        sample_size?: number;
      } = {
        model_id: selectedModel.id,
        provider: selectedModel.provider,
        sample_size: sampleSize,
      };

      if (localApiKey) {
        payload.api_key = localApiKey;
      }

      const result = await startEvaluation(selectedRunId, payload, reviewerKey);
      setProgressPercent(100);
      setProgressMsg("Evaluation complete! Compiling accuracy analytics...");

      await loadHistory();

      if (result && result.evaluation_id) {
        setTimeout(() => {
          onNavigateToResults(result.evaluation_id);
        }, 500);
      }
    } catch (err: any) {
      setEvalError(err.message || "Evaluation protocol failed");
    } finally {
      setIsRunning(false);
    }
  };

  // Safe accuracy formatter
  const formatAccuracy = (acc: number | null | undefined): string => {
    if (acc === null || acc === undefined || isNaN(acc)) {
      return "—";
    }
    return `${(acc * 100).toFixed(1)}%`;
  };

  if (!selectedRunId) {
    return (
      <div className="max-w-2xl mx-auto py-16 text-center">
        <div className="bento-card p-10 space-y-4">
          <div className="w-12 h-12 rounded-md bg-[#F0EDFF] text-[#7C69EF] flex items-center justify-center mx-auto">
            <Cpu className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-base font-bold text-[#16161A]">
              No Benchmark Run Selected
            </h3>
            <p className="text-xs text-[#6E6E7A] mt-1 max-w-md mx-auto leading-relaxed">
              Model evaluation benchmarks multimodal vision reasoning against verified ground truth. Select an active run from the top switcher to start evaluating.
            </p>
          </div>
          <div className="pt-2">
            <button
              onClick={onOpenGenerator}
              className="btn-pill-dark mx-auto"
            >
              <Sparkles className="w-4 h-4" />
              <span>Generate Benchmark Run</span>
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Smart sample presets based on actual count
  const samplePresets = [
    { label: `All (${maxAvailableTasks})`, value: maxAvailableTasks },
    ...(maxAvailableTasks >= 25 ? [{ label: "25", value: 25 }] : []),
    ...(maxAvailableTasks >= 50 ? [{ label: "50", value: 50 }] : []),
    ...(maxAvailableTasks > 5 && maxAvailableTasks !== 10 ? [{ label: "5", value: 5 }] : []),
  ].filter((p, i, arr) => arr.findIndex((x) => x.value === p.value) === i);

  return (
    <div className="w-full max-w-[1720px] mx-auto space-y-5 pb-16">
      {/* 2x2 Bento Model Selection Grid */}
      <div className="bento-card p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base sm:text-lg font-bold text-[#16161A] dark:text-zinc-100 tracking-tight">
              Select Vision Reasoning Model
            </h2>
            <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">
              Benchmarking against Run #{selectedRunId.slice(-8)} ({maxAvailableTasks} available tasks)
            </p>
          </div>
          <span className="text-[11px] font-mono text-[#7C69EF] dark:text-[#9B8CFF] bg-[#ECE9FF] dark:bg-[#252140] px-2.5 py-0.5 rounded-md font-bold">
            {AVAILABLE_MODELS.length} Models Ready
          </span>
        </div>

        {/* 2x2 Grid of Bento Inner Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {AVAILABLE_MODELS.map((model) => {
            const isSelected = selectedModelId === model.id;
            return (
              <div
                key={model.id}
                onClick={() => setSelectedModelId(model.id)}
                className={`bento-inner p-4 cursor-pointer hover-lift space-y-3 transition-all ${
                  isSelected
                    ? "border-[#16161A] dark:border-white ring-2 ring-[#16161A]/10 dark:ring-white/10 bg-white dark:bg-[#1E1E2C]"
                    : "hover:border-zinc-300 dark:hover:border-zinc-600 bg-white/50 dark:bg-[#14141C]/60"
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-md bg-[#F0EDFF] dark:bg-[#201D38] text-[#7C69EF] dark:text-[#9B8CFF] flex items-center justify-center">
                      <Cpu className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-[#16161A] dark:text-zinc-100">{model.name}</div>
                      <div className="text-[10px] text-zinc-400 font-mono">{model.tagline}</div>
                    </div>
                  </div>

                  {/* Provider Pill */}
                  <span
                    className={`px-2.5 py-0.5 rounded-md text-[10px] font-semibold border ${
                      model.provider === "mock"
                        ? "bg-[#ECFDF5] dark:bg-emerald-950/60 text-[#065F46] dark:text-emerald-300 border-[#A7F3D0] dark:border-emerald-800"
                        : "bg-[#F0EDFF] dark:bg-purple-950/60 text-[#5B21B6] dark:text-purple-300 border-[#DDD6FE] dark:border-purple-800"
                    }`}
                  >
                    {model.badge}
                  </span>
                </div>

                <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] line-clamp-2 leading-relaxed">
                  {model.description}
                </p>

                <div className="pt-1 flex items-center justify-between text-[11px] border-t border-zinc-100 dark:border-zinc-800">
                  <span className="text-zinc-400 font-mono text-[10px]">{model.id}</span>
                  <div className="flex items-center gap-1 font-semibold text-xs text-[#16161A] dark:text-zinc-100">
                    {isSelected ? (
                      <span className="flex items-center gap-1 text-[#7C69EF] dark:text-[#9B8CFF]">
                        <Check className="w-3.5 h-3.5" /> Selected
                      </span>
                    ) : (
                      <span className="text-zinc-400 hover:text-black dark:hover:text-white">Select &rarr;</span>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Execution Controls Bento Card */}
      <form onSubmit={handleRunEvaluation} className="bento-card p-5 sm:p-6 space-y-4">
        <div>
          <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Evaluation Parameters</h3>
          <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Set sample size and optional API key tokens</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
          {/* Smart Sample Size Pill Selector */}
          <div className="md:col-span-6 space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">Sample Size</label>
            <div className="flex flex-wrap gap-2">
              {samplePresets.map((preset) => (
                <button
                  key={preset.value}
                  type="button"
                  onClick={() => setSampleSize(preset.value)}
                  className={`px-3 py-1.5 rounded-md text-xs font-semibold transition ${
                    sampleSize === preset.value
                      ? "bg-[#16161A] dark:bg-white text-white dark:text-[#16161A] shadow-xs"
                      : "bg-white dark:bg-[#1C1C26] text-zinc-700 dark:text-zinc-300 border border-black/[0.06] dark:border-white/[0.08] hover:bg-zinc-50 dark:hover:bg-zinc-800"
                  }`}
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>

          {/* Masked API Key Pill Input */}
          <div className="md:col-span-6 space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 flex items-center justify-between">
              <span>OpenRouter API Key (Optional Override)</span>
              <span className="text-[10px] font-mono text-zinc-400">sk-or-v1-...</span>
            </label>
            <input
              type="password"
              placeholder="Leave blank to use mock evaluator or server key..."
              value={localApiKey}
              onChange={(e) => setLocalApiKey(e.target.value)}
              className="bento-input w-full px-4 py-2 text-xs font-mono"
            />
          </div>
        </div>

        {/* Animated Progress Bar */}
        {isRunning && (
          <div className="space-y-2 pt-2">
            <div className="flex items-center justify-between text-xs text-[#16161A] dark:text-zinc-100 font-semibold">
              <span className="flex items-center gap-2">
                <RotateCw className="w-3.5 h-3.5 animate-spin text-[#7C69EF] dark:text-[#9B8CFF]" />
                <span>{progressMsg}</span>
              </span>
              <span className="font-mono">{progressPercent}%</span>
            </div>
            <div className="w-full h-2 bg-[#EAEAF2] dark:bg-[#242432] rounded-[3px] overflow-hidden">
              <div
                className="h-full bg-[#7C69EF] rounded-[2px] transition-all duration-300"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          </div>
        )}

        {/* Error Callout */}
        {evalError && (
          <div className="bento-inner p-3 text-xs bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-rose-800 dark:text-rose-300 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0" />
            <span>{evalError}</span>
          </div>
        )}

        {/* Submit Button */}
        <div className="pt-2 flex items-center justify-between">
          <span className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">
            Evaluating {sampleSize} visual reasoning challenges
          </span>
          <button
            type="submit"
            disabled={isRunning}
            className="btn-pill-dark px-6 py-2.5 text-xs font-bold disabled:opacity-50"
          >
            {isRunning ? (
              <>
                <RotateCw className="w-3.5 h-3.5 animate-spin" />
                <span>Evaluating...</span>
              </>
            ) : (
              <>
                <PlayCircle className="w-3.5 h-3.5" />
                <span>Run Benchmark Evaluation</span>
              </>
            )}
          </button>
        </div>
      </form>

      {/* Clean Historical Evaluations Table */}
      <div className="bento-card p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100">Historical Evaluations</h3>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Completed evaluation runs for this benchmark</p>
          </div>
          <button
            onClick={loadHistory}
            className="btn-pill-light text-xs py-1.5 px-3 flex items-center gap-1.5"
          >
            <RotateCw className={`w-3 h-3 ${loadingHistory ? "animate-spin text-[#7C69EF]" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>

        {evaluations.length === 0 ? (
          <div className="bento-inner p-8 text-center text-xs text-[#6E6E7A] dark:text-[#A1A1B3] space-y-1">
            <p className="font-semibold text-zinc-700 dark:text-zinc-300">No evaluations recorded for this run</p>
            <p>Run a mock or OpenRouter evaluation above to populate accuracy telemetry.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-zinc-200/80 dark:border-zinc-800 text-[10px] font-mono font-semibold text-[#6E6E7A] dark:text-[#A1A1B3] uppercase">
                  <th className="py-2.5 px-3">Model</th>
                  <th className="py-2.5 px-3">Accuracy</th>
                  <th className="py-2.5 px-3">Sample Count</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {evaluations.map((ev) => (
                  <tr key={ev.evaluation_id} className="hover:bg-white/60 dark:hover:bg-white/[0.03] transition">
                    <td className="py-3 px-3">
                      <div className="font-bold text-[#16161A] dark:text-zinc-100">{ev.model_id}</div>
                      <div className="text-[10px] font-mono text-zinc-400">#{ev.evaluation_id.slice(-8)}</div>
                    </td>
                    <td className="py-3 px-3">
                      <span className="font-mono font-bold text-sm text-[#16161A] dark:text-zinc-100">
                        {formatAccuracy(ev.accuracy)}
                      </span>
                    </td>
                    <td className="py-3 px-3 font-mono text-zinc-600 dark:text-zinc-400">
                      {ev.evaluated_tasks || ev.total_tasks || 0} tasks
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-md text-[10px] font-semibold bg-[#ECFDF5] dark:bg-emerald-950/60 text-[#065F46] dark:text-emerald-300">
                        {ev.status || "Completed"}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right">
                      <button
                        onClick={() => onNavigateToResults(ev.evaluation_id)}
                        className="btn-pill-light text-[11px] py-1 px-3 inline-flex items-center gap-1"
                      >
                        <span>Insights</span>
                        <ChevronRight className="w-3 h-3" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
