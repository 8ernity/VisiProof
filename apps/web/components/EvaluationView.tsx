"use client";

import React, { useState, useEffect, useRef } from "react";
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
  EvaluationRunResult,
  startEvaluation,
  fetchRunEvaluations,
} from "../lib/api";
import { evaluationMode } from "../lib/metrics";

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
  provider: "mock" | "openrouter" | "openai";
  description: string;
  badge: string;
  tagline: string;
}

interface PendingEvaluation {
  runId: string;
  model: ModelOption;
  sampleSize: number;
}

const AVAILABLE_MODELS: ModelOption[] = [
  {
    id: "mock_vision_v1",
    name: "Mock Vision Evaluator",
    provider: "mock",
    description: "Offline simulated responses for checking the workflow. Scores do not measure a real vision model. Zero cost.",
    badge: "SIMULATED",
    tagline: "Offline Simulator",
  },
  {
    id: "google/gemini-2.5-flash",
    name: "Gemini 2.5 Flash",
    provider: "openrouter",
    description: "Live evaluation through OpenRouter. Requires an OpenRouter override or authorized server credentials.",
    badge: "OpenRouter",
    tagline: "Live provider",
  },
  {
    id: "gpt-6-luna",
    name: "OpenAI GPT-6 Luna",
    provider: "openai",
    description: "Live evaluation directly through OpenAI. Requires a reviewer key and server-configured OpenAI credentials.",
    badge: "Direct OpenAI",
    tagline: "Live provider",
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
  const maxAvailableTasks = currentRun?.total_accepted ?? 0;

  const [selectedModelId, setSelectedModelId] = useState<string>("mock_vision_v1");
  const [sampleSize, setSampleSize] = useState<number>(Math.min(10, maxAvailableTasks));
  const [localApiKey, setLocalApiKey] = useState<string>(apiKeyOverride);

  // Execution state
  const [isRunning, setIsRunning] = useState(false);
  const [progressMsg, setProgressMsg] = useState("");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [evalError, setEvalError] = useState<string | null>(null);

  // Past evaluations for this run
  const [evaluations, setEvaluations] = useState<EvaluationSummary[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [retryTarget, setRetryTarget] = useState<EvaluationSummary | null>(null);
  const [lastResult, setLastResult] = useState<EvaluationRunResult | null>(null);
  const [pendingEvaluation, setPendingEvaluation] = useState<PendingEvaluation | null>(null);
  const historyVersion = useRef(0);
  const activeRun = useRef(selectedRunId);
  const requestInFlight = useRef(false);
  const retryDialogRef = useRef<HTMLDialogElement>(null);
  const retryTriggerRef = useRef<HTMLButtonElement | null>(null);
  const selectedModel = AVAILABLE_MODELS.find(model => model.id === selectedModelId);

  useEffect(() => {
    if (!isRunning) return;
    const started = Date.now();
    const timer = setInterval(() => setElapsedSeconds(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [isRunning]);

  // Adapt sample size when run changes
  useEffect(() => {
    if (currentRun) {
      const runTotal = currentRun.total_accepted;
      setSampleSize(prev => Math.min(Math.max(1, prev), runTotal));
    }
  }, [currentRun]);

  // Sync apiKeyOverride
  useEffect(() => {
    setLocalApiKey(apiKeyOverride);
  }, [apiKeyOverride]);

  // Load evaluations history
  const loadHistory = async () => {
    if (!selectedRunId) return;
    const version = ++historyVersion.current;
    setLoadingHistory(true);
    try {
      const list = await fetchRunEvaluations(selectedRunId);
      if (version === historyVersion.current) setEvaluations(list);
    } catch (err: any) {
      if (version === historyVersion.current) setEvalError(err.message || "Evaluation history could not be loaded.");
    } finally {
      if (version === historyVersion.current) setLoadingHistory(false);
    }
  };

  useEffect(() => {
    activeRun.current = selectedRunId;
    setEvaluations([]);
    setRetryTarget(null);
    setPendingEvaluation(null);
    setEvalError(null);
    setLastResult(null);
    setProgressMsg(isRunning ? "An evaluation for the previously selected run is still finishing…" : "");
    loadHistory();
    return () => { historyVersion.current += 1; };
  }, [selectedRunId]);

  useEffect(() => {
    if (!retryTarget && !pendingEvaluation) return;
    const dialog = retryDialogRef.current;
    dialog?.showModal();
    return () => {
      dialog?.close();
      retryTriggerRef.current?.focus();
    };
  }, [retryTarget, pendingEvaluation]);

  const authorizationError = (provider: ModelOption["provider"]) => {
    if (provider === "openai" && !reviewerKey) return "Direct OpenAI requires reviewer authorization and a server-configured OpenAI key. The OpenRouter override cannot be used for OpenAI.";
    if (provider === "openrouter" && !localApiKey && !reviewerKey) return "OpenRouter requires an OpenRouter API key override or reviewer authorization for server credentials.";
    return null;
  };

  // Handle Trigger Evaluation
  const handleRunEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRunId || maxAvailableTasks === 0 || sampleSize < 1 || isRunning || requestInFlight.current) return;

    if (!selectedModel) return;
    const error = authorizationError(selectedModel.provider);
    if (error) {
      setEvalError(error);
      return;
    }
    const request = { runId: selectedRunId, model: selectedModel, sampleSize };
    if (selectedModel.provider !== "mock") {
      retryTriggerRef.current = e.currentTarget?.querySelector<HTMLButtonElement>('button[type="submit"]') ?? null;
      setRetryTarget(null);
      setPendingEvaluation(request);
      return;
    }
    await executeEvaluation(request);
  };

  const executeEvaluation = async (request: PendingEvaluation) => {
    if (requestInFlight.current || isRunning || request.runId !== selectedRunId || request.runId !== activeRun.current) return;
    const error = authorizationError(request.model.provider);
    setPendingEvaluation(null);
    if (error) { setEvalError(error); return; }
    const { runId, model, sampleSize: requestedCount } = request;

    requestInFlight.current = true;
    setIsRunning(true);
    setEvalError(null);
    setLastResult(null);
    setElapsedSeconds(0);
    setProgressMsg(`Running ${model.name} on ${requestedCount} accepted tasks…`);

    try {
      const payload: {
        model_id: string;
        provider: string;
        api_key?: string;
        sample_size?: number;
      } = {
        model_id: model.id,
        provider: model.provider,
        sample_size: requestedCount,
      };

      if (localApiKey && model.provider === "openrouter") {
        payload.api_key = localApiKey;
      }

      const result = await startEvaluation(runId, payload, reviewerKey);
      if (activeRun.current === runId) {
        setLastResult(result);
        await loadHistory();
        if (activeRun.current === runId && result.status === "completed") onNavigateToResults(result.evaluation_id);
      }
    } catch (err: any) {
      if (activeRun.current === runId) setEvalError(err.message || "Evaluation protocol failed");
    } finally {
      requestInFlight.current = false;
      setIsRunning(false);
    }
  };

  const handleRetry = async () => {
    if (!retryTarget || retryTarget.run_id !== selectedRunId || retryTarget.run_id !== activeRun.current || isRunning || requestInFlight.current || !["mock", "openrouter", "openai"].includes(retryTarget.provider_id || "")) return;
    const error = authorizationError(retryTarget.provider_id as ModelOption["provider"]);
    if (error) {
      setEvalError(error);
      setRetryTarget(null);
      return;
    }
    const target = retryTarget;
    requestInFlight.current = true;
    setRetryTarget(null);
    setIsRunning(true);
    setElapsedSeconds(0);
    setEvalError(null);
    setLastResult(null);
    setProgressMsg(`Retrying ${target.failed_requests} failed requests as a new evaluation…`);
    try {
      const result = await startEvaluation(target.run_id, {
        model_id: target.model_id, provider: target.provider_id!, retry_failed_from: target.evaluation_id,
        ...(target.provider_id === "openrouter" && localApiKey ? { api_key: localApiKey } : {}),
      }, reviewerKey);
      if (activeRun.current === target.run_id) {
        setLastResult(result);
        await loadHistory();
      }
    } catch (err: any) {
      if (activeRun.current === target.run_id) setEvalError(err.message || "Retry could not be completed.");
    } finally {
      requestInFlight.current = false;
      setIsRunning(false);
    }
  };

  // Safe accuracy formatter
  const formatAccuracy = (acc: number | null | undefined): string => {
    if (acc === null || acc === undefined || isNaN(acc)) {
      return "N/A";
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
      {/* Evaluation provider choices */}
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
            {AVAILABLE_MODELS.length} evaluation options
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {AVAILABLE_MODELS.map((model) => {
            const isSelected = selectedModelId === model.id;
            return (
              <button
                key={model.id}
                type="button"
                aria-pressed={isSelected}
                onClick={() => setSelectedModelId(model.id)}
                className={`bento-inner p-4 text-left cursor-pointer hover-lift space-y-3 transition-all ${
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
              </button>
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
              placeholder="OpenRouter only; blank uses authorized server key"
              value={localApiKey}
              disabled={selectedModel?.provider !== "openrouter"}
              onChange={(e) => setLocalApiKey(e.target.value)}
              className="bento-input w-full px-4 py-2 text-xs font-mono"
            />
          </div>
        </div>
        <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">
          {selectedModel?.provider === "openai"
            ? "Direct OpenAI uses only the server's OpenAI key and requires reviewer authorization. Your OpenRouter override is never sent to OpenAI."
            : selectedModel?.provider === "openrouter"
              ? "OpenRouter uses your session override, or its server key with reviewer authorization. Provider charges may apply."
              : "The mock evaluator runs locally without provider credentials or charges."}
        </p>

        {maxAvailableTasks === 0 && <p className="text-xs text-amber-800 dark:text-amber-300" role="status">This run has no accepted tasks. Inspect its rejected tasks or generate another run before evaluating.</p>}

        {/* The synchronous API provides terminal results, not percentage progress. */}
        {isRunning && (
          <div className="space-y-2 pt-2" role="status" aria-live="polite">
            <div className="flex items-center justify-between text-xs text-[#16161A] dark:text-zinc-100 font-semibold">
              <span className="flex items-center gap-2">
                <RotateCw className="w-3.5 h-3.5 animate-spin text-[#7C69EF] dark:text-[#9B8CFF]" />
                <span>{progressMsg}</span>
              </span>
              <span className="font-mono">{elapsedSeconds}s elapsed</span>
            </div>
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Progress is indeterminate. The server reports successful and failed requests when this evaluation finishes.</p>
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
            disabled={isRunning || maxAvailableTasks === 0 || sampleSize < 1}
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
      {lastResult && lastResult.summary.run_id === selectedRunId && !isRunning && <div className="bento-card p-4 text-xs space-y-2" role="status">
        <p className="font-semibold">Evaluation {lastResult.status}: {lastResult.summary.successful_requests} scored · {lastResult.summary.failed_requests} failed requests</p>
        <p>Saved as {lastResult.evaluation_id}. Failed requests are unscored; retries require a separate confirmation.</p>
        {lastResult.summary.run_id === selectedRunId && <button type="button" className="btn-pill-light" onClick={() => onNavigateToResults(lastResult.evaluation_id)}>Inspect saved results</button>}
      </div>}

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
            <p>Run an offline simulation or a confirmed live evaluation above to record results.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-zinc-200/80 dark:border-zinc-800 text-[10px] font-mono font-semibold text-[#6E6E7A] dark:text-[#A1A1B3] uppercase">
                  <th className="py-2.5 px-3">Model</th>
                  <th className="py-2.5 px-3">Accuracy</th>
                  <th className="py-2.5 px-3">Scored / Failed requests</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {evaluations.map((ev) => (
                  <tr key={ev.evaluation_id} className="hover:bg-white/60 dark:hover:bg-white/[0.03] transition">
                    <td className="py-3 px-3">
                      <div className="font-bold text-[#16161A] dark:text-zinc-100">{ev.model_id}</div>
                      <div className="text-[10px] font-semibold text-[#6E6E7A] dark:text-[#A1A1B3]">{evaluationMode(ev)} · Provider: {ev.provider_id || "unverified"}</div>
                      <div className="text-[10px] font-mono text-zinc-400">#{ev.evaluation_id.slice(-8)}</div>
                    </td>
                    <td className="py-3 px-3">
                      <span className="font-mono font-bold text-sm text-[#16161A] dark:text-zinc-100">
                        {formatAccuracy(ev.successful_requests > 0 ? ev.correct_count / ev.successful_requests : null)} ({ev.correct_count}/{ev.successful_requests})
                      </span>
                    </td>
                    <td className="py-3 px-3 font-mono text-zinc-600 dark:text-zinc-400">
                      {ev.successful_requests} scored / {ev.failed_requests} failed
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
                      {ev.failed_requests > 0 && ["mock", "openrouter", "openai"].includes(ev.provider_id || "") && <button
                        type="button" disabled={isRunning} className="btn-pill-light text-[11px] py-1 px-3 mt-1 disabled:opacity-50"
                        onClick={(event) => { retryTriggerRef.current = event.currentTarget; setPendingEvaluation(null); setRetryTarget(ev); }}>
                        Retry {ev.failed_requests} failed requests
                      </button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {(retryTarget?.run_id === selectedRunId || pendingEvaluation?.runId === selectedRunId) && <dialog ref={retryDialogRef} role="alertdialog" aria-modal="true" aria-labelledby="retry-evaluation-title"
        aria-describedby="retry-evaluation-description" onCancel={() => { setRetryTarget(null); setPendingEvaluation(null); }}
        className="m-auto w-[calc(100%-2rem)] max-w-md max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-xl border border-zinc-200 bg-white p-5 space-y-4 text-[#16161A] shadow-xl backdrop:bg-black/50 dark:border-zinc-700 dark:bg-[#1C1C26] dark:text-[#F4F4F8]">
          <h3 id="retry-evaluation-title" className="text-sm font-bold">{retryTarget ? "Confirm failed-request retry" : "Confirm live evaluation"}</h3>
          <p id="retry-evaluation-description" className="text-xs">Send {retryTarget?.failed_requests ?? pendingEvaluation?.sampleSize} requests to {retryTarget?.model_id ?? pendingEvaluation?.model.id} through {retryTarget?.provider_id ?? pendingEvaluation?.model.provider}. Each request contains its original image and public question/options, without answer keys or masks.</p>
          <p className="text-xs font-mono break-all">Run: {retryTarget?.run_id ?? pendingEvaluation?.runId}</p>
          <p className="text-xs">This creates a new evaluation; previous results remain unchanged. {retryTarget?.provider_id === "mock" ? "This is an offline simulation." : "Provider charges may apply. Each task is attempted once; failed requests are not retried automatically."}</p>
          <div className="flex gap-2 justify-end">
            <button type="button" autoFocus className="btn-pill-light" onClick={() => { setRetryTarget(null); setPendingEvaluation(null); }}>{retryTarget ? "Cancel retry" : "Cancel evaluation"}</button>
            <button type="button" className="btn-pill-dark" onClick={() => retryTarget ? handleRetry() : pendingEvaluation ? executeEvaluation(pendingEvaluation) : undefined}>Confirm {retryTarget?.failed_requests ?? pendingEvaluation?.sampleSize} requests</button>
          </div>
      </dialog>}
    </div>
  );
}
