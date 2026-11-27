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
  StoredEvaluationRequest,
  startEvaluation,
  resumeEvaluation,
  fetchEvaluationRequest,
  fetchEvaluationDetails,
  fetchRunEvaluations,
  newEvaluationRequest,
  persistEvaluationRequest,
  readEvaluationJournal,
  acknowledgeEvaluationRequest,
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
  provider: "mock" | "openrouter" | "openai" | "groq" | "gemini";
  description: string;
  badge: string;
  tagline: string;
}

interface PendingEvaluation {
  runId: string;
  model: ModelOption;
  sampleSize: number;
}

type CheckpointAction = { kind: "resume"; evaluation: EvaluationSummary } | { kind: "uncertain"; evaluation: EvaluationSummary }
  | { kind: "recover"; request: StoredEvaluationRequest; requestCount: number };

const AVAILABLE_MODELS: ModelOption[] = [
  {
    id: "qwen/qwen3.8-27b",
    name: "Qwen 3.8 27B",
    provider: "groq",
    description: "Vision evaluation through Groq. Enter your Groq API key below, or use a server-configured Groq key with reviewer authorization. Free-plan limits apply on Free accounts.",
    badge: "Groq",
    tagline: "Live provider",
  },
  {
    id: "mock_vision_v1",
    name: "Mock Vision Evaluator",
    provider: "mock",
    description: "Offline simulated responses for checking the workflow. Scores do not measure a real vision model. Zero cost.",
    badge: "SIMULATED",
    tagline: "Offline Simulator",
  },
  {
    id: "gemini-3.8-flash",
    name: "Gemini 3.8 Flash (Direct)",
    provider: "gemini",
    description: "Current mainstream Google Gemini Flash model via Google AI Studio (supports free AI Studio AQ./AIza keys).",
    badge: "Google Gemini",
    tagline: "Free API key",
  },
  {
    id: "gemini-3.5-flash-lite",
    name: "Gemini 3.5 Flash-Lite (Direct)",
    provider: "gemini",
    description: "Lightweight high-throughput Google Gemini Flash-Lite model via Google AI Studio (supports free AQ./AIza keys).",
    badge: "Google Gemini",
    tagline: "Free API key",
  },
  {
    id: "gemini-4-hydrogen",
    name: "Gemini 4 Hydrogen (Direct)",
    provider: "gemini",
    description: "Current-generation Google Gemini reasoning & vision model via Google AI Studio (supports AQ./AIza keys).",
    badge: "Google Gemini",
    tagline: "AI Studio API key",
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
    id: "google/gemini-2.5-pro",
    name: "Gemini 2.5 Pro",
    provider: "openrouter",
    description: "Gemini 2.5 Pro multimodal reasoning through OpenRouter. Requires an OpenRouter override or authorized server credentials.",
    badge: "OpenRouter",
    tagline: "Live provider",
  },
  {
    id: "qwen/qwen2.5-vl-72b-instruct",
    name: "Qwen 2.5 VL 72B",
    provider: "openrouter",
    description: "Qwen 2.5 VL 72B vision-language model through OpenRouter. Requires an OpenRouter override or authorized server credentials.",
    badge: "OpenRouter",
    tagline: "Live provider",
  },
  {
    id: "meta-llama/llama-4-maverick",
    name: "Llama 4 Maverick",
    provider: "openrouter",
    description: "Meta Llama 4 Maverick multimodal model through OpenRouter. Requires an OpenRouter override or authorized server credentials.",
    badge: "OpenRouter",
    tagline: "Live provider",
  },
  {
    id: "google/gemma-4-31b-it:free",
    name: "Gemma 4 31B (:free)",
    provider: "openrouter",
    description: "Open-weights Gemma 4 31B vision model on OpenRouter free tier (rate-limited; requires OpenRouter key).",
    badge: "OpenRouter Free",
    tagline: "Free tier",
  },
  {
    id: "nvidia/nemotron-3.5-super-vl:free",
    name: "Nemotron 3.5 Super VL (:free)",
    provider: "openrouter",
    description: "NVIDIA Nemotron 3.5 Super VL reasoning model on OpenRouter free tier (rate-limited; requires OpenRouter key).",
    badge: "OpenRouter Free",
    tagline: "Free tier",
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
  const [recoveryRequests, setRecoveryRequests] = useState<StoredEvaluationRequest[]>([]);
  const [checkpointAction, setCheckpointAction] = useState<CheckpointAction | null>(null);
  const [duplicateChargeAcknowledged, setDuplicateChargeAcknowledged] = useState(false);
  const [groqApiKey, setGroqApiKey] = useState<string>("");
  const [customModelId, setCustomModelId] = useState<string>("");
  const [geminiApiKey, setGeminiApiKey] = useState<string>("");
  const historyVersion = useRef(0);
  const activeRun = useRef(selectedRunId);
  const requestInFlight = useRef(false);
  const retryDialogRef = useRef<HTMLDialogElement>(null);
  const retryTriggerRef = useRef<HTMLButtonElement | null>(null);
  const selectedModel = AVAILABLE_MODELS.find(model => model.id === selectedModelId);
  const effectiveModelId = ((selectedModel?.provider !== "mock" ? customModelId : "") || "").trim() || selectedModel?.id || "";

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
    setCheckpointAction(null);
    setDuplicateChargeAcknowledged(false);
    setEvalError(null);
    setLastResult(null);
    setProgressMsg(isRunning ? "An evaluation for the previously selected run is still finishing…" : "");
    loadHistory();
    return () => { historyVersion.current += 1; };
  }, [selectedRunId]);

  useEffect(() => {
    if (!retryTarget && !pendingEvaluation && !checkpointAction) return;
    const dialog = retryDialogRef.current;
    dialog?.showModal();
    return () => {
      dialog?.close();
      retryTriggerRef.current?.focus();
    };
  }, [retryTarget, pendingEvaluation, checkpointAction]);

  useEffect(() => {
    try { setRecoveryRequests(readEvaluationJournal()); }
    catch { setEvalError("The recovery journal could not be read. No request is executed automatically. Restore browser session storage before starting another evaluation."); }
  }, [selectedRunId]);

  const groqKey = (groqApiKey || "").trim();
  const geminiKey = (geminiApiKey || "").trim();
  const authorizationError = (provider: ModelOption["provider"]) => {
    if (provider === "groq" && !groqKey && !reviewerKey) {
      return "Groq requires reviewer authorization and a server-configured Groq key, or your own Groq API key below. The OpenRouter override cannot be used for Groq.";
    }
    if (provider === "gemini" && !geminiKey && !reviewerKey) {
      return "Google Gemini requires a Gemini API key below or reviewer authorization for a server-configured GEMINI_API_KEY.";
    }
    if (provider === "openai" && !reviewerKey) {
      return "Direct OpenAI requires reviewer authorization and a server-configured OpenAI key. The OpenRouter override cannot be used for OpenAI. Set OPENAI_API_KEY in .env (server) and enter REVIEWER_API_KEY in the top-right Reviewer Key button or Settings.";
    }
    if (provider === "openrouter" && !localApiKey && !reviewerKey) {
      return "OpenRouter requires an OpenRouter API key override above or reviewer authorization for server credentials.";
    }
    return null;
  };

  const providerCredentials = (provider: string) => {
    if (provider === "openrouter" && localApiKey) return { api_key: localApiKey };
    if (provider === "groq" && groqKey) return { api_key: groqKey };
    if (provider === "gemini" && geminiKey) return { api_key: geminiKey };
    return {};
  };
  const failedRetryCount = (evaluation: EvaluationSummary) => evaluation.retryable_failed ?? evaluation.failed_requests;
  const cancelConfirmation = () => {
    setRetryTarget(null);
    setPendingEvaluation(null);
    setCheckpointAction(null);
    setDuplicateChargeAcknowledged(false);
  };
  const acknowledgeResult = (result: EvaluationRunResult, request: StoredEvaluationRequest) => {
    if (!result?.evaluation_id) throw new Error("The response did not identify an evaluation. Recover the saved request using its original ID.");
    if (activeRun.current === request.run_id) setLastResult(result);
    acknowledgeEvaluationRequest(request.client_request_id);
    setRecoveryRequests(readEvaluationJournal());
  };
  const dispatchSavedRequest = (request: StoredEvaluationRequest) => startEvaluation(request.run_id, {
    ...request.payload, client_request_id: request.client_request_id, ...providerCredentials(request.payload.provider),
  }, reviewerKey);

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
    const effectiveModel = { ...selectedModel, id: effectiveModelId };
    const request = { runId: selectedRunId, model: effectiveModel, sampleSize };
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
      const request = newEvaluationRequest(runId, {
        model_id: model.id,
        provider: model.provider,
        sample_size: requestedCount,
      });
      setRecoveryRequests(readEvaluationJournal());
      const result = await dispatchSavedRequest(request);
      acknowledgeResult(result, request);
      if (activeRun.current === runId) {
        await loadHistory();
        if (activeRun.current === runId && result.status === "completed") onNavigateToResults(result.evaluation_id);
      }
    } catch (err: any) {
      if (activeRun.current === runId) setEvalError(`${err.message || "Evaluation request failed"} Check the saved request before starting a separate new evaluation. No automatic retry was made.`);
    } finally {
      requestInFlight.current = false;
      setIsRunning(false);
    }
  };

  const handleRetry = async () => {
    if (!retryTarget || retryTarget.run_id !== selectedRunId || retryTarget.run_id !== activeRun.current || isRunning || requestInFlight.current || !["mock", "openrouter", "openai", "groq", "gemini"].includes(retryTarget.provider_id || "")) return;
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
    setProgressMsg(`Retrying ${failedRetryCount(target)} failed requests as a new evaluation…`);
    try {
      const request = newEvaluationRequest(target.run_id, {
        model_id: target.model_id, provider: target.provider_id!, retry_failed_from: target.evaluation_id, expected_retry_count: failedRetryCount(target),
      });
      setRecoveryRequests(readEvaluationJournal());
      const result = await dispatchSavedRequest(request);
      acknowledgeResult(result, request);
      if (activeRun.current === target.run_id) {
        await loadHistory();
      }
    } catch (err: any) {
      if (activeRun.current === target.run_id) setEvalError(err.message || "Retry could not be completed.");
    } finally {
      requestInFlight.current = false;
      setIsRunning(false);
    }
  };

  const checkSavedRequest = async (request: StoredEvaluationRequest) => {
    if (requestInFlight.current || isRunning || request.run_id !== activeRun.current) return;
    requestInFlight.current = true;
    try {
      const evaluation = await fetchEvaluationRequest(request.client_request_id);
      if (evaluation.run_id !== request.run_id || evaluation.client_request_id !== request.client_request_id) throw new Error("Saved request identity does not match the returned evaluation.");
      acknowledgeResult({ evaluation_id: evaluation.evaluation_id, status: evaluation.status, summary: evaluation }, request);
      if (activeRun.current === request.run_id) await loadHistory();
    } catch (error: any) {
      if (activeRun.current !== request.run_id) return;
      if (error.status === 404) {
        try {
          let count = request.payload.sample_size;
          const parentId = request.payload.retry_failed_from || request.payload.retry_uncertain_from;
          if (parentId) {
            const parent = await fetchEvaluationDetails(parentId);
            if (parent.run_id !== request.run_id || parent.model_id !== request.payload.model_id || parent.provider_id !== request.payload.provider) throw new Error("The saved retry does not match its parent evaluation.");
            const available = request.payload.retry_uncertain_from ? parent.retryable_uncertain ?? 0 : failedRetryCount(parent);
            count = request.payload.expected_retry_count;
            if (!count || count !== available) throw new Error("The saved retry count no longer matches its parent. Its ID and payload are retained. Check linked evaluations or explicitly confirm a new retry; no request was sent.");
          }
          if (!count) throw new Error("No unreserved requests are available for this saved retry. Refresh history and check its linked evaluations.");
          if (activeRun.current === request.run_id) {
            setRetryTarget(null); setPendingEvaluation(null); setDuplicateChargeAcknowledged(false);
            setCheckpointAction({ kind: "recover", request, requestCount: count });
          }
        } catch (lookupError: any) { if (activeRun.current === request.run_id) setEvalError(lookupError.message || "The saved retry could not be verified."); }
      } else setEvalError(`${error.message || "Request status is unavailable."} The saved ID and payload are retained; no provider request was sent by this check.`);
    } finally { requestInFlight.current = false; }
  };

  const handleCheckpointAction = async () => {
    const action = checkpointAction;
    if (!action || requestInFlight.current || isRunning) return;
    const runId = action.kind === "recover" ? action.request.run_id : action.evaluation.run_id;
    const provider = action.kind === "recover" ? action.request.payload.provider : action.evaluation.provider_id;
    if (runId !== selectedRunId || runId !== activeRun.current || !["mock", "openrouter", "openai", "groq", "gemini"].includes(provider || "")) return;
    const requiresAcknowledgment = action.kind === "uncertain" || (action.kind === "recover" && !!action.request.payload.retry_uncertain_from);
    if (requiresAcknowledgment && !duplicateChargeAcknowledged) return;
    const error = authorizationError(provider as ModelOption["provider"]);
    if (error) { setEvalError(error); cancelConfirmation(); return; }
    requestInFlight.current = true;
    cancelConfirmation();
    setIsRunning(true);
    setElapsedSeconds(0);
    setEvalError(null);
    setLastResult(null);
    setProgressMsg(action.kind === "resume" ? "Recovering saved checkpoints; only pending requests may run…" : "Submitting the confirmed saved request…");
    try {
      let result: EvaluationRunResult;
      if (action.kind === "resume") {
        result = await resumeEvaluation(action.evaluation.evaluation_id, { confirmed: true, ...providerCredentials(provider!) }, reviewerKey);
        if (activeRun.current === runId) setLastResult(result);
      } else {
        const request = action.kind === "recover" ? persistEvaluationRequest(action.request) : newEvaluationRequest(runId, {
          model_id: action.evaluation.model_id, provider: provider!, retry_uncertain_from: action.evaluation.evaluation_id,
          expected_retry_count: action.evaluation.retryable_uncertain, confirmed: true, acknowledge_duplicate_charge: true,
        });
        setRecoveryRequests(readEvaluationJournal());
        result = await dispatchSavedRequest(request);
        acknowledgeResult(result, request);
      }
      if (activeRun.current === runId) await loadHistory();
    } catch (error: any) {
      if (activeRun.current === runId) setEvalError(`${error.message || "Recovery did not finish."} Refresh history to check persisted progress and the worker lease. No automatic retry was made.`);
    } finally { requestInFlight.current = false; setIsRunning(false); }
  };

  const savedRequests = (recoveryRequests || []).filter(request => request.run_id === selectedRunId);
  const actionEvaluation = checkpointAction && checkpointAction.kind !== "recover" ? checkpointAction.evaluation : null;
  const actionRequest = checkpointAction?.kind === "recover" ? checkpointAction.request : null;
  const consent = checkpointAction ? {
    runId: actionEvaluation?.run_id ?? actionRequest!.run_id,
    model: actionEvaluation?.model_id ?? actionRequest!.payload.model_id,
    provider: actionEvaluation ? actionEvaluation.provider_id : actionRequest!.payload.provider,
    count: checkpointAction.kind === "resume" ? actionEvaluation?.checkpoint_counts?.pending ?? 0
      : checkpointAction.kind === "uncertain" ? actionEvaluation?.retryable_uncertain ?? 0 : checkpointAction.requestCount,
    title: checkpointAction.kind === "resume" ? "Confirm checkpoint recovery" : checkpointAction.kind === "uncertain" ? "Confirm uncertain-request retry" : "Recover the same saved request",
  } : retryTarget ? { runId: retryTarget.run_id, model: retryTarget.model_id, provider: retryTarget.provider_id, count: failedRetryCount(retryTarget), title: "Confirm failed-request retry" }
    : pendingEvaluation ? { runId: pendingEvaluation.runId, model: pendingEvaluation.model.id, provider: pendingEvaluation.model.provider, count: pendingEvaluation.sampleSize, title: "Confirm live evaluation" } : null;
  const needsDuplicateAcknowledgment = checkpointAction?.kind === "uncertain" || !!actionRequest?.payload.retry_uncertain_from;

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
                onClick={() => {
                  setSelectedModelId(model.id);
                  setCustomModelId("");
                  setEvalError(null);
                }}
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

      {savedRequests.length > 0 && <div className="bento-card p-4 space-y-3 text-xs" role="status">
        <h3 className="font-semibold">Saved requests awaiting acknowledgment</h3>
        <p>A response may have been lost while the server kept working. Recover checks the saved ID first. Starting a separate new evaluation creates a new ID and may incur additional charges.</p>
        {savedRequests.map(request => <div key={request.client_request_id} className="bento-inner p-3 space-y-2">
          <p>{request.payload.model_id} · {request.payload.provider}</p>
          <p className="font-mono break-all">Request: {request.client_request_id}</p>
          <button type="button" disabled={isRunning} className="btn-pill-light disabled:opacity-50"
            onClick={(event) => { retryTriggerRef.current = event.currentTarget; return checkSavedRequest(request); }}>Recover same request</button>
        </div>)}
      </div>}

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

          {/* Provider Credentials Guidance / OpenRouter Override Input */}
          <div className="md:col-span-6 space-y-1.5">
            {selectedModel?.provider === "openrouter" ? (
              <>
                <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 flex items-center justify-between">
                  <span>OpenRouter API Key (Optional Override)</span>
                  <span className="text-[10px] font-mono text-zinc-400">sk-or-v1-...</span>
                </label>
                <input
                  type="password"
                  placeholder="Enter sk-or-v1-... (or leave blank to use authorized server key)"
                  value={localApiKey}
                  onChange={(e) => setLocalApiKey(e.target.value)}
                  className="bento-input w-full px-4 py-2 text-xs font-mono"
                />
              </>
            ) : selectedModel?.provider === "groq" ? (
              <>
                <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 flex items-center justify-between">
                  <span>Groq API Key (Optional Override)</span>
                  <span className="text-[10px] font-mono text-zinc-400">gsk_...</span>
                </label>
                <input
                  type="password"
                  placeholder="Enter gsk_... (or leave blank to use authorized server key)"
                  value={groqApiKey || ""}
                  onChange={(e) => setGroqApiKey(e.target.value)}
                  className="bento-input w-full px-4 py-2 text-xs font-mono"
                />
              </>
            ) : selectedModel?.provider === "gemini" ? (
              <>
                <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 flex items-center justify-between">
                  <span>Google Gemini API Key (Optional Override)</span>
                  <span className="text-[10px] font-mono text-zinc-400">AIza... or AQ....</span>
                </label>
                <input
                  type="password"
                  placeholder="Enter AQ.... or AIza... Google AI Studio key"
                  value={geminiApiKey || ""}
                  onChange={(e) => setGeminiApiKey(e.target.value)}
                  className="bento-input w-full px-4 py-2 text-xs font-mono"
                />
              </>
            ) : selectedModel?.provider === "mock" ? (
              <div className="bento-inner px-4 py-2.5 text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">
                <span className="font-semibold text-[#16161A] dark:text-zinc-100">Offline Simulator:</span>{" "}
                No API key or reviewer authorization required.
              </div>
            ) : (
              <div className="bento-inner px-4 py-2.5 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#16161A] dark:text-zinc-100">
                    OpenAI Server Key + Reviewer Auth
                  </span>
                  <span
                    className={`font-mono text-[10px] font-bold px-2 py-0.5 rounded-md border ${
                      reviewerKey
                        ? "bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#065F46] dark:text-emerald-300 border-[#A7F3D0] dark:border-emerald-600/30"
                        : "bg-amber-50 dark:bg-amber-950/40 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800"
                    }`}
                  >
                    {reviewerKey ? "Reviewer Key Set" : "Reviewer Key Needed"}
                  </span>
                </div>
                <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
                  Put <code className="font-mono text-[10px]">OPENAI_API_KEY</code> in{" "}
                  <code className="font-mono text-[10px]">.env</code> (backend), then enter{" "}
                  <code className="font-mono text-[10px]">REVIEWER_API_KEY</code> via the header{" "}
                  <span className="font-semibold">Reviewer Key</span> button or <span className="font-semibold">Settings</span>.
                </p>
              </div>
            )}
          </div>
        </div>
        {selectedModel && selectedModel.provider !== "mock" && (
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 flex items-center justify-between">
              <span>Custom Model ID (Optional Override)</span>
              <span className="text-[10px] font-mono text-zinc-400">Active: {effectiveModelId}</span>
            </label>
            <input
              type="text"
              placeholder={`Optional custom ${selectedModel.badge} model ID (default: ${selectedModel.id})`}
              value={customModelId || ""}
              onChange={(e) => setCustomModelId(e.target.value)}
              className="bento-input w-full px-4 py-2 text-xs font-mono"
            />
          </div>
        )}
        <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">
          {selectedModel?.provider === "groq"
            ? "Groq uses the Groq key entered above, or its server key with reviewer authorization. Confirm your account is on the Free plan for free testing; paid-plan usage is billed. Your OpenRouter override is never sent to Groq."
            : selectedModel?.provider === "gemini"
              ? "Google Gemini uses the AI Studio key entered above, or server GEMINI_API_KEY with reviewer authorization. Free-tier rate limits apply on free Google AI Studio keys."
              : selectedModel?.provider === "openai"
                ? "Direct OpenAI uses only the server's OpenAI key and requires reviewer authorization. Your OpenRouter override is never sent to OpenAI."
                : selectedModel?.provider === "openrouter"
                  ? "OpenRouter uses your session override, or its server key with reviewer authorization. Reasoning models may spend tokens thinking before emitting output."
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
                <span>{savedRequests.length > 0 ? "Start separate new evaluation" : "Run Benchmark Evaluation"}</span>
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
            <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Persisted evaluation progress. Refresh reads status without executing requests.</p>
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
                      {ev.checkpoint_counts && <div className="mt-1 text-[10px]">
                        {ev.checkpoint_counts.completed} completed · {ev.checkpoint_counts.pending} pending · {ev.checkpoint_counts.in_flight} in flight · {ev.checkpoint_counts.uncertain} uncertain
                      </div>}
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-md text-[10px] font-semibold bg-[#ECFDF5] dark:bg-emerald-950/60 text-[#065F46] dark:text-emerald-300">
                        {ev.status || "Completed"}
                      </span>
                      {ev.execution?.lease_active && <p className="mt-1 text-[10px] max-w-52">Worker lease active{ev.execution.lease_expires_at ? ` until ${new Date(ev.execution.lease_expires_at * 1000).toLocaleString()}` : ""}. Refresh after expiry; resume is unavailable while another worker owns it.</p>}
                    </td>
                    <td className="py-3 px-3 text-right">
                      <button
                        onClick={() => onNavigateToResults(ev.evaluation_id)}
                        className="btn-pill-light text-[11px] py-1 px-3 inline-flex items-center gap-1"
                      >
                        <span>Insights</span>
                        <ChevronRight className="w-3 h-3" />
                      </button>
                      {failedRetryCount(ev) > 0 && ["mock", "openrouter", "openai", "groq", "gemini"].includes(ev.provider_id || "") && <button
                        type="button" disabled={isRunning || ev.execution?.lease_active} className="btn-pill-light text-[11px] py-1 px-3 mt-1 disabled:opacity-50"
                        onClick={(event) => { retryTriggerRef.current = event.currentTarget; cancelConfirmation(); setRetryTarget(ev); }}>
                        Retry {failedRetryCount(ev)} failed requests
                      </button>}
                      {ev.resume_available && <button type="button" disabled={isRunning || ev.execution?.lease_active} className="btn-pill-light text-[11px] py-1 px-3 mt-1 disabled:opacity-50"
                        onClick={(event) => { retryTriggerRef.current = event.currentTarget; cancelConfirmation(); setCheckpointAction({ kind: "resume", evaluation: ev }); }}>
                        {(ev.checkpoint_counts?.pending ?? 0) > 0 ? `Resume ${ev.checkpoint_counts!.pending} pending requests` : "Recover interrupted evaluation (0 new requests)"}
                      </button>}
                      {(ev.retryable_uncertain ?? 0) > 0 && <button type="button" disabled={isRunning || ev.execution?.lease_active} className="btn-pill-light text-[11px] py-1 px-3 mt-1 disabled:opacity-50"
                        onClick={(event) => { retryTriggerRef.current = event.currentTarget; cancelConfirmation(); setCheckpointAction({ kind: "uncertain", evaluation: ev }); }}>
                        Retry {ev.retryable_uncertain} uncertain requests
                      </button>}
                      {!!ev.retry_children?.length && <p className="mt-1 text-[10px] break-all">Linked retries: {ev.retry_children.join(", ")}. Reserved requests cannot be retried again from this parent.</p>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {consent?.runId === selectedRunId && <dialog ref={retryDialogRef} role="alertdialog" aria-modal="true" aria-labelledby="retry-evaluation-title"
        aria-describedby="retry-evaluation-description" onCancel={cancelConfirmation}
        className="m-auto w-[calc(100%-2rem)] max-w-md max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-xl border border-zinc-200 bg-white p-5 space-y-4 text-[#16161A] shadow-xl backdrop:bg-black/50 dark:border-zinc-700 dark:bg-[#1C1C26] dark:text-[#F4F4F8]">
          <h3 id="retry-evaluation-title" className="text-sm font-bold">{consent.title}</h3>
          <p id="retry-evaluation-description" className="text-xs">{checkpointAction?.kind === "resume" && consent.count === 0 ? "0 new requests: reconcile saved checkpoints only. Expired in-flight work may become uncertain; no requests are replayed." : `Send ${consent.count} requests to ${consent.model} through ${consent.provider}. Each request contains its original image and public question/options, without answer keys or masks.`}</p>
          <p className="text-xs font-mono break-all">Run: {consent.runId} · Provider: {consent.provider} · Model: {consent.model}</p>
          {actionEvaluation && <p className="text-xs font-mono break-all">Evaluation: {actionEvaluation.evaluation_id}</p>}
          {actionRequest && <p className="text-xs font-mono break-all">Request: {actionRequest.client_request_id}</p>}
          {checkpointAction?.kind === "resume" ? <p className="text-xs">Only pending tasks may run in this evaluation. Completed answers, including incorrect answers, are retained. Uncertain requests are never replayed by resume.</p>
            : actionRequest ? <p className="text-xs">Reuse the exact saved ID and payload. If the server already created this evaluation, this submission only returns it and does not execute it. If the original request never arrived, this can start its saved batch.</p>
            : <p className="text-xs">This creates a new linked evaluation; previous results remain unchanged.</p>}
          <p className="text-xs">{consent.provider === "mock" ? "This is an offline simulation." : "Provider charges may apply. Failed requests are not retried automatically."}</p>
          {needsDuplicateAcknowledgment && <label className="flex items-start gap-2 text-xs text-amber-900 dark:text-amber-200">
            <input type="checkbox" checked={duplicateChargeAcknowledged} onChange={event => setDuplicateChargeAcknowledged(event.target.checked)} />
            <span>I understand these uncertain requests may already have been processed and charged. Retrying can cause duplicate provider charges and creates a separate linked evaluation.</span>
          </label>}
          <div className="flex gap-2 justify-end">
            <button type="button" autoFocus className="btn-pill-light" onClick={cancelConfirmation}>{retryTarget ? "Cancel retry" : "Cancel evaluation"}</button>
            <button type="button" disabled={needsDuplicateAcknowledgment && !duplicateChargeAcknowledged} className="btn-pill-dark disabled:opacity-50" onClick={() => checkpointAction ? handleCheckpointAction() : retryTarget ? handleRetry() : pendingEvaluation ? executeEvaluation(pendingEvaluation) : undefined}>Confirm {consent.count} requests</button>
          </div>
      </dialog>}
    </div>
  );
}
