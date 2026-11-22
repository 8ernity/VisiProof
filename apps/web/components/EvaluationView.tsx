"use client";

import React, { useEffect, useState } from "react";
import { Play, Bot, Key, Lock, Eye, EyeOff, ShieldCheck, CheckCircle2, AlertTriangle, ArrowRight, Clock } from "lucide-react";
import { fetchRunEvaluations, startEvaluation, EvaluationSummary } from "../lib/api";

interface EvaluationViewProps {
  runId: string;
  onEvaluationSelected: (evalId: string) => void;
  reviewerKey?: string;
}

const PRESET_MODELS = [
  { id: "mock_vision_v1", name: "Mock Vision Model (Offline Mode)", provider: "mock", desc: "Simulated offline evaluation with realistic reasoning heuristics. Free & instant." },
  { id: "google/gemini-2.0-flash-001", name: "Google Gemini 2.0 Flash", provider: "openrouter", desc: "Ultra-fast frontier multimodal reasoning model via OpenRouter API." },
  { id: "openai/gpt-4o-mini", name: "OpenAI GPT-4o Mini", provider: "openrouter", desc: "Efficient vision-language model with structured reasoning." },
  { id: "anthropic/claude-3.5-sonnet", name: "Anthropic Claude 3.5 Sonnet", provider: "openrouter", desc: "State-of-the-art vision and diagram understanding benchmark reference." },
];

export const EvaluationView: React.FC<EvaluationViewProps> = ({ runId, onEvaluationSelected, reviewerKey }) => {
  const [selectedPreset, setSelectedPreset] = useState<string>("mock_vision_v1");
  const [providerType, setProviderType] = useState<string>("mock");
  const [modelId, setModelId] = useState<string>("mock_vision_v1");
  const [apiKey, setApiKey] = useState<string>("");
  const [showApiKey, setShowApiKey] = useState<boolean>(false);
  const [sampleSize, setSampleSize] = useState<number>(25);
  const [isEvaluating, setIsEvaluating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [evalHistory, setEvalHistory] = useState<EvaluationSummary[]>([]);

  useEffect(() => {
    if (runId) {
      loadHistory();
    }
  }, [runId]);

  const loadHistory = async () => {
    try {
      const history = await fetchRunEvaluations(runId);
      setEvalHistory(history);
    } catch {
      // Ignore if no evaluations yet
    }
  };

  const handleSelectPreset = (presetId: string) => {
    setSelectedPreset(presetId);
    const preset = PRESET_MODELS.find((m) => m.id === presetId);
    if (preset) {
      setProviderType(preset.provider);
      setModelId(preset.id);
    }
  };

  const handleStartEvaluation = async () => {
    setIsEvaluating(true);
    setError(null);

    try {
      const resp = await startEvaluation(runId, {
        model_id: modelId,
        provider: providerType,
        api_key: apiKey.trim() || undefined,
        sample_size: sampleSize,
      }, reviewerKey);

      await loadHistory();
      if (resp.evaluation_id) {
        onEvaluationSelected(resp.evaluation_id);
      }
    } catch (err: any) {
      setError(err.message || "Model evaluation failed to complete.");
    } finally {
      setIsEvaluating(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-black text-[#14203E] tracking-tight">Frontier Multimodal Evaluation</h1>
        <p className="text-xs font-semibold text-slate-600 mt-1">
          Evaluate multimodal models against generated benchmark tasks with automated answer-type-aware scoring and anti-leakage protection.
        </p>
      </div>

      {/* Main Configuration Card */}
      <div className="clay-card p-6 md:p-8 rounded-[32px] border-2 border-white/95 space-y-6">
        <div>
          <label className="block text-sm font-black text-[#14203E] mb-1">
            Step 1: Choose Evaluation Model
          </label>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-3">
            {PRESET_MODELS.map((model) => {
              const isSelected = selectedPreset === model.id;
              return (
                <div
                  key={model.id}
                  onClick={() => handleSelectPreset(model.id)}
                  className={`p-4 rounded-2xl cursor-pointer transition-all ${
                    isSelected
                      ? "clay-card-purple border-2 border-[#7666F6] scale-[1.01]"
                      : "clay-btn border-2 border-white/80 text-left"
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <div className="flex items-center space-x-2">
                      <Bot className={`w-4 h-4 ${isSelected ? "text-[#503EE0]" : "text-slate-500"}`} />
                      <span className="text-xs font-black text-[#14203E]">{model.name}</span>
                    </div>
                    <span className="text-[10px] font-mono font-bold uppercase bg-white/90 text-slate-700 px-2 py-0.5 rounded-full shadow-[0_2px_4px_rgba(0,0,0,0.06),inset_0_1px_1.5px_#fff] border border-white">
                      {model.provider}
                    </span>
                  </div>
                  <p className="text-xs font-medium text-slate-500 mt-1 leading-relaxed">{model.desc}</p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Custom Model ID & API Key if OpenRouter */}
        {providerType === "openrouter" && (
          <div className="clay-badge-recessed p-5 rounded-2xl border border-white/80 space-y-4">
            <div>
              <label className="block text-xs font-bold text-[#14203E] mb-1">
                Model Identifier (OpenRouter Slug)
              </label>
              <input
                type="text"
                value={modelId}
                onChange={(e) => setModelId(e.target.value)}
                className="w-full clay-input px-3.5 py-2 text-xs font-mono font-bold text-[#14203E] focus:outline-none focus:ring-2 focus:ring-[#F96C4F]"
              />
            </div>

            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="text-xs font-bold text-[#14203E] flex items-center space-x-1">
                  <Key className="w-3.5 h-3.5 text-slate-500" />
                  <span>OpenRouter API Key (Server-Side Only)</span>
                </label>
                <span className="text-[11px] font-medium text-slate-400">Never saved to disk or logs</span>
              </div>
              <div className="relative">
                <input
                  type={showApiKey ? "text" : "password"}
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk-or-v1-..."
                  className="w-full clay-input pl-3.5 pr-10 py-2 text-xs font-mono font-bold text-[#14203E] focus:outline-none focus:ring-2 focus:ring-[#F96C4F]"
                />
                <button
                  type="button"
                  onClick={() => setShowApiKey(!showApiKey)}
                  className="absolute right-3.5 top-2.5 text-slate-400 hover:text-slate-600 cursor-pointer"
                >
                  {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Sample Size Controls */}
        <div className="space-y-2">
          <div className="flex justify-between items-center">
            <label className="text-sm font-black text-[#14203E]">
              Evaluation Sample Size
            </label>
            <span className="text-xs font-black font-mono clay-badge-recessed px-3 py-0.5 rounded-full text-[#F96C4F]">{sampleSize} tasks</span>
          </div>
          <input
            type="range"
            min="1"
            max="100"
            value={sampleSize}
            onChange={(e) => setSampleSize(parseInt(e.target.value) || 1)}
            className="w-full"
          />
        </div>

        {/* Security Anti-Leakage Notice */}
        <div className="flex items-start space-x-2 text-xs text-slate-600 clay-badge-recessed p-3.5 rounded-2xl border border-white/80">
          <ShieldCheck className="w-4 h-4 text-[#059669] flex-shrink-0 mt-0.5" />
          <span>
            <strong className="text-[#14203E]">Anti-Contamination Enforcement:</strong> Prompt payloads sent to evaluated models contain strictly the image raster bytes and the question text. Reference answers, oracle metadata, and evidence IDs are quarantined server-side.
          </span>
        </div>

        {/* Launch Button */}
        <div>
          <button
            onClick={handleStartEvaluation}
            disabled={isEvaluating}
            className="clay-primary w-full py-3.5 px-6 font-black text-sm flex items-center justify-center space-x-2 disabled:opacity-50 cursor-pointer"
          >
            {isEvaluating ? (
              <>
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                <span>Evaluating Model Inference &amp; Scoring...</span>
              </>
            ) : (
              <>
                <Play className="w-4 h-4 fill-current" />
                <span>Launch Evaluation on Run {runId}</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl flex items-start space-x-3 text-rose-800 text-sm shadow-sm">
          <AlertTriangle className="w-5 h-5 flex-shrink-0 mt-0.5 text-rose-600" />
          <div>
            <h4 className="font-bold">Evaluation Error</h4>
            <p className="mt-0.5 text-xs text-rose-700">{error}</p>
          </div>
        </div>
      )}

      {/* Evaluation History for this Run */}
      {evalHistory.length > 0 && (
        <div className="space-y-4">
          <h2 className="text-lg font-black text-[#14203E] tracking-tight">Evaluations on Run {runId}</h2>
          <div className="space-y-3">
            {evalHistory.map((ev) => (
              <div
                key={ev.evaluation_id}
                className="clay-card-tile p-5 rounded-[24px] border-2 border-white/95 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-black text-[#14203E]">{ev.evaluation_id}</span>
                    <span className="text-xs font-bold clay-badge-recessed text-[#6758F3] px-2.5 py-0.5 rounded-full">
                      {ev.model_id}
                    </span>
                    {ev.is_mock && (
                      <span className="text-[10px] font-black uppercase tracking-wider bg-amber-100 text-amber-800 px-2 py-0.5 rounded-full border border-amber-200">
                        Mock Inference
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-xs font-bold text-slate-500 mt-2">
                    <span>Evaluated: <strong className="text-[#14203E]">{ev.evaluated_tasks}</strong></span>
                    <span>•</span>
                    <span className="text-emerald-600">Correct: <strong>{ev.correct_count}</strong></span>
                    <span>•</span>
                    <span className="text-rose-600">Failures: <strong>{ev.failed_requests}</strong></span>
                    <span>•</span>
                    <span className="flex items-center space-x-1 text-slate-400">
                      <Clock className="w-3 h-3" />
                      <span>{new Date(ev.created_at).toLocaleTimeString()}</span>
                    </span>
                  </div>
                </div>

                <div className="flex items-center space-x-4">
                  <div className="text-right">
                    <span className="text-[11px] font-bold text-slate-400 block">Calculated Accuracy</span>
                    <span className="text-xl font-black font-mono text-[#F96C4F]">
                      {ev.accuracy !== null && ev.accuracy !== undefined
                        ? `${(ev.accuracy * 100).toFixed(1)}%`
                        : "N/A"}
                    </span>
                  </div>

                  <button
                    onClick={() => onEvaluationSelected(ev.evaluation_id)}
                    className="clay-primary flex items-center space-x-1.5 text-xs font-black px-4 py-2"
                  >
                    <span>View Analytics</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
