"use client";

import React, { useState, useEffect } from "react";
import {
  Sparkles,
  Gauge,
  BarChart3,
  Layers,
  CheckCircle2,
  AlertTriangle,
  PlayCircle,
  HelpCircle,
  Sliders,
  ShieldAlert,
  ArrowRight,
  RotateCw,
  FileCode,
  Info,
  Check,
  Zap,
  Dice5,
  Dices,
  AlertOctagon,
  FileSpreadsheet,
} from "lucide-react";
import {
  GenerationSpec,
  GenerationRunResult,
  FamilyMetadata,
  fetchFamilies,
  createGenerationRun,
} from "../lib/api";

interface GeneratorViewProps {
  onSuccess: (newRunId: string) => void;
  onNavigateToExplorer: () => void;
  defaultFormat: "jsonl" | "parquet";
  onRefreshRuns: () => Promise<void>;
}

function formatTaskTypeName(name: string): string {
  return name
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

const DIFFICULTY_CONFIG = [
  { level: 1, name: "Level 1", desc: "Difficulty rules depend on question category", dotColor: "bg-emerald-500" },
  { level: 2, name: "Level 2", desc: "Difficulty rules depend on question category", dotColor: "bg-teal-500" },
  { level: 3, name: "Level 3", desc: "Difficulty rules depend on question category", dotColor: "bg-sky-500" },
  { level: 4, name: "Level 4", desc: "Difficulty rules depend on question category", dotColor: "bg-[#7C69EF]" },
  { level: 5, name: "Level 5", desc: "Difficulty rules depend on question category", dotColor: "bg-rose-500" },
];

interface LocalFamilyItem {
  id: string;
  name: string;
  description: string;
  task_types: string[];
  difficulty_range: [number, number];
  status?: string;
}

export default function GeneratorView({
  onSuccess,
  onNavigateToExplorer,
  defaultFormat,
  onRefreshRuns,
}: GeneratorViewProps) {
  const [families, setFamilies] = useState<LocalFamilyItem[]>([]);
  const [loadingFamilies, setLoadingFamilies] = useState<boolean>(true);

  // Form State
  const [selectedFamily, setSelectedFamily] = useState<string>("manufacturing_defects");
  const [selectedTaskTypes, setSelectedTaskTypes] = useState<string[]>([]);
  const [selectedDifficulties, setSelectedDifficulties] = useState<number[]>([1, 2, 3]);
  const [count, setCount] = useState<number>(10);
  const [seed, setSeed] = useState<number>(42);
  const [outputFormat, setOutputFormat] = useState<"jsonl" | "parquet">(defaultFormat);

  // Surface Defect Options
  const [defectType, setDefectType] = useState<string>("crack");
  const [surfaceType, setSurfaceType] = useState<string>("brushed_steel");
  const [lightingCondition, setLightingCondition] = useState<string>("normal");

  // Pipeline Execution State
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [progressMsg, setProgressMsg] = useState<string>("");
  const [generationError, setGenerationError] = useState<string | null>(null);
  const [isServiceUnavailable503, setIsServiceUnavailable503] = useState<boolean>(false);
  const [generatedRunId, setGeneratedRunId] = useState<string | null>(null);
  const [generationSummary, setGenerationSummary] = useState<GenerationRunResult | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  useEffect(() => {
    if (!isGenerating) return;
    const started = Date.now();
    const timer = setInterval(() => setElapsedSeconds(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [isGenerating]);

  // Load families on mount
  useEffect(() => {
    let isMounted = true;
    setLoadingFamilies(true);
    fetchFamilies()
      .then((data) => {
        if (!isMounted) return;
        const mapped: LocalFamilyItem[] = data.map((d: any) => ({
          id: d.id,
          name: d.name,
          description: d.description,
          task_types: d.supported_task_types || d.task_types || [],
          difficulty_range: [
            Array.isArray(d.supported_difficulty_levels) && d.supported_difficulty_levels.length > 0
              ? Math.min(...d.supported_difficulty_levels)
              : 1,
            Array.isArray(d.supported_difficulty_levels) && d.supported_difficulty_levels.length > 0
              ? Math.max(...d.supported_difficulty_levels)
              : 5,
          ],
          status: "ready",
        }));
        setFamilies(mapped);
        const currentFam = mapped.find((f) => f.id === selectedFamily) || mapped[0];
        if (currentFam) {
          setSelectedFamily(currentFam.id);
          setSelectedTaskTypes(currentFam.task_types);
        }
      })
      .catch(() => {
        if (!isMounted) return;
        setFamilies([]);
        setGenerationError("Supported benchmark families could not be loaded. Check the backend connection and refresh the page.");
      })
      .finally(() => {
        if (isMounted) setLoadingFamilies(false);
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const handleFamilyChange = (famId: string) => {
    setSelectedFamily(famId);
    setGenerationError(null);
    setIsServiceUnavailable503(false);
    setGeneratedRunId(null);
    setGenerationSummary(null);

    const fam = families.find((f) => f.id === famId);
    if (fam) {
      setSelectedTaskTypes(fam.task_types);
      const [minD, maxD] = fam.difficulty_range;
      const validDiffs = [1, 2, 3, 4, 5].filter((d) => d >= minD && d <= maxD);
      setSelectedDifficulties(validDiffs.slice(0, 3));
    }
  };

  const toggleTaskType = (type: string) => {
    setSelectedTaskTypes((prev) =>
      prev.includes(type) ? prev.filter((t) => t !== type) : [...prev, type]
    );
  };

  const handleSelectAllTaskTypes = () => {
    const fam = families.find((f) => f.id === selectedFamily);
    if (fam) setSelectedTaskTypes(fam.task_types);
  };

  const handleClearTaskTypes = () => {
    setSelectedTaskTypes([]);
  };

  const toggleDifficulty = (lvl: number) => {
    setSelectedDifficulties((prev) => {
      if (prev.includes(lvl)) {
        if (prev.length === 1) return prev;
        return prev.filter((d) => d !== lvl);
      } else {
        return [...prev, lvl].sort();
      }
    });
  };

  const handleRandomizeSeed = () => {
    setSeed(Math.floor(Math.random() * 90000) + 10000);
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedTaskTypes.length === 0) {
      setGenerationError("Select at least one cognitive task type.");
      return;
    }
    if (selectedDifficulties.length === 0) {
      setGenerationError("Select at least one cognitive difficulty level.");
      return;
    }

    setIsGenerating(true);
    setElapsedSeconds(0);
    setGeneratedRunId(null);
    setGenerationSummary(null);
    setGenerationError(null);
    setIsServiceUnavailable503(false);
    setProgressMsg("Generating images, questions and independent validation reports…");

    try {
      const spec: GenerationSpec = {
        family: selectedFamily,
        task_types: selectedTaskTypes,
        difficulty_levels: selectedDifficulties,
        count: count,
        seed: seed,
        output_format: outputFormat,
      };

      if (selectedFamily === "manufacturing_defects") {
        spec.defect_options = {
          surface: surfaceType,
          classes: [defectType],
          lighting: lightingCondition,
          ...(defectType === "none" ? { min_instances: 0, max_instances: 0 } : {}),
        };
      }

      const result = await createGenerationRun(spec);
      setGeneratedRunId(result.run_id);
      setGenerationSummary(result);
      setProgressMsg("Refreshing the dataset list…");
      await onRefreshRuns();
      onSuccess(result.run_id);
    } catch (err: any) {
      const msg = err.message || "Failed to generate dataset";
      if (msg.includes("503") || msg.toLowerCase().includes("unavailable")) {
        setIsServiceUnavailable503(true);
      } else {
        setGenerationError(msg);
      }
    } finally {
      setIsGenerating(false);
    }
  };

  const currentFamilyObj = families.find((f) => f.id === selectedFamily);

  return (
    <div className="w-full max-w-[1720px] mx-auto space-y-5 pb-16">
      {/* Top Soft Hero Strip (.bento-hero) */}
      <div className="bento-hero p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-md bg-white/70 dark:bg-black/30 backdrop-blur-xs border border-purple-200/50 dark:border-purple-500/20 text-[11px] font-semibold text-[#7C69EF] dark:text-[#9182FF]">
            <Sparkles className="w-3 h-3" />
            <span>Task Synthesis Studio</span>
          </div>
          <h2 className="text-xl sm:text-2xl font-extrabold text-[#16161A] dark:text-[#F4F4F8] tracking-tight">
            Configure Benchmark Synthesis
          </h2>
          <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">
            Generate multi-tier visual reasoning tasks with deterministic ground-truth verification.
          </p>
          <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Procedural synthetic tasks test controlled visual reasoning; they do not represent real factory defect distributions.</p>
        </div>

        {/* Live Summary Pills */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="px-2.5 py-1 rounded-md bg-white dark:bg-[#1C1C26] text-xs font-semibold text-[#16161A] dark:text-[#F4F4F8] shadow-xs border border-black/[0.04] dark:border-white/[0.08]">
            {currentFamilyObj?.name || "Analog Gauges"}
          </span>
          <span className="px-2.5 py-1 rounded-md bg-white dark:bg-[#1C1C26] text-xs font-semibold text-[#16161A] dark:text-[#F4F4F8] shadow-xs border border-black/[0.04] dark:border-white/[0.08]">
            {count} Tasks
          </span>
          <span className="px-2.5 py-1 rounded-md bg-white dark:bg-[#1C1C26] text-xs font-mono font-semibold text-[#7C69EF] dark:text-[#9182FF] shadow-xs border border-black/[0.04] dark:border-white/[0.08]">
            L{Math.min(...selectedDifficulties)}–L{Math.max(...selectedDifficulties)}
          </span>
        </div>
      </div>

      {/* 2-Column Bento Workspace */}
      <form onSubmit={handleGenerate} className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left 8 Columns */}
        <div className="lg:col-span-8 space-y-5">
          {/* 1. Benchmark Family Grid */}
          <div className="bento-card p-5 sm:p-6 space-y-4">
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">1. Benchmark Family</h3>
              <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Choose the visual problem domain for synthesis</p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {families.map((fam) => {
                const isSelected = selectedFamily === fam.id;
                const isPending = fam.status === "pending_cv";

                return (
                  <div
                    key={fam.id}
                    onClick={() => handleFamilyChange(fam.id)}
                    className={`bento-inner p-4 cursor-pointer hover-lift space-y-2.5 transition-all ${
                      isSelected
                        ? "border-[#7C69EF] dark:border-[#9182FF] bg-[#F5F3FF]/70 dark:bg-[#221E3A]/80 ring-2 ring-[#7C69EF]/20 dark:ring-[#9182FF]/25"
                        : "hover:border-zinc-300 dark:hover:border-zinc-700"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="w-9 h-9 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center">
                        {fam.id === "gauges" && <Gauge className="w-4 h-4" />}
                        {fam.id === "charts" && <BarChart3 className="w-4 h-4" />}
                        {fam.id === "synthetic_charts" && <FileSpreadsheet className="w-4 h-4" />}
                        {fam.id === "manufacturing_defects" && <AlertOctagon className="w-4 h-4" />}
                        {fam.id === "combined" && <Layers className="w-4 h-4" />}
                      </div>

                      {isPending ? (
                        <span className="px-2 py-0.5 rounded-md text-[10px] font-semibold bg-[#FEF3C7] dark:bg-amber-950/40 text-[#92400E] dark:text-amber-400">
                          Pending CV
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-md text-[10px] font-semibold bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#065F46] dark:text-emerald-400">
                          Ready
                        </span>
                      )}
                    </div>

                    <div>
                      <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">{fam.name}</div>
                      <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] line-clamp-2 mt-0.5 leading-relaxed">
                        {fam.description}
                      </p>
                    </div>

                    <div className="pt-1 flex items-center justify-between text-[10px] font-mono text-[#6E6E7A] dark:text-[#A1A1B3] border-t border-zinc-100 dark:border-white/10">
                      <span>{fam.task_types.length} Task Types</span>
                      <span>L{fam.difficulty_range[0]}–L{fam.difficulty_range[1]}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* 2. Cognitive Task Types Card */}
          <div className="bento-card p-5 sm:p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">2. Cognitive Task Types</h3>
                <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Questions and reasoning tasks to generate</p>
              </div>
              <div className="flex items-center gap-3 text-xs">
                <button
                  type="button"
                  onClick={handleSelectAllTaskTypes}
                  className="font-semibold text-[#7C69EF] dark:text-[#9182FF] hover:underline"
                >
                  Select all
                </button>
                <span className="text-zinc-300 dark:text-zinc-600">·</span>
                <button
                  type="button"
                  onClick={handleClearTaskTypes}
                  className="font-semibold text-zinc-500 dark:text-zinc-400 hover:text-black dark:hover:text-white"
                >
                  Clear
                </button>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              {currentFamilyObj?.task_types.map((type) => {
                const isSelected = selectedTaskTypes.includes(type);
                return (
                  <button
                    key={type}
                    type="button"
                    onClick={() => toggleTaskType(type)}
                    className={`px-3 py-1.5 rounded-md text-xs font-medium transition cursor-pointer flex items-center gap-1.5 ${
                      isSelected
                        ? "bg-[#16161A] dark:bg-white text-white dark:text-[#09090D] shadow-xs"
                        : "bg-white dark:bg-[#1C1C26] text-zinc-700 dark:text-zinc-300 border border-black/[0.06] dark:border-white/[0.08] hover:bg-zinc-50 dark:hover:bg-[#242434]"
                    }`}
                  >
                    {isSelected && <Check className="w-3 h-3 text-emerald-400 dark:text-emerald-600" />}
                    <span>{formatTaskTypeName(type)}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* 3. Difficulty Progression (L1–L5) Card */}
          <div className="bento-card p-5 sm:p-6 space-y-4">
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">3. Cognitive Difficulty Progression</h3>
              <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Multi-level cognitive complexity spectrum</p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5">
              {DIFFICULTY_CONFIG.map((lvl) => {
                const isSelected = selectedDifficulties.includes(lvl.level);
                return (
                  <button
                    key={lvl.level}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => toggleDifficulty(lvl.level)}
                    className={`bento-inner p-3 cursor-pointer hover-lift space-y-1.5 transition-all text-center w-full ${
                      isSelected
                        ? "border-[#7C69EF] dark:border-[#9182FF] bg-[#F5F3FF] dark:bg-[#221E3A] ring-2 ring-[#7C69EF]/25 dark:ring-[#9182FF]/30 shadow-sm"
                        : "hover:border-zinc-300 dark:hover:border-zinc-700"
                    }`}
                  >
                    <div className="flex items-center justify-center gap-1.5">
                      <span className={`w-2 h-2 rounded-full ${lvl.dotColor}`} />
                      <span className={`text-xs font-mono font-bold ${isSelected ? "text-[#5B47D6] dark:text-[#C4BAFF]" : "text-[#16161A] dark:text-[#F4F4F8]"}`}>
                        L{lvl.level}
                      </span>
                    </div>
                    <div className={`text-xs font-bold ${isSelected ? "text-[#16161A] dark:text-[#F4F4F8]" : "text-zinc-800 dark:text-zinc-200"}`}>
                      {lvl.name}
                    </div>
                    <p className={`text-[10px] leading-tight line-clamp-2 ${isSelected ? "text-[#5A5478] dark:text-[#C0BCD8]" : "text-zinc-500 dark:text-zinc-400"}`}>
                      {lvl.desc}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          {/* 4. Conditional Defect Options Card */}
          {(selectedFamily === "manufacturing_defects") && (
            <div className="bento-card p-5 sm:p-6 space-y-4">
              <div>
                <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Surface Defect Parameters</h3>
                <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Defect class, substrate and synthetic lighting</p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="space-y-1">
                  <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">Defect Class</label>
                  <select
                    value={defectType}
                    onChange={(e) => setDefectType(e.target.value)}
                    className="bento-input w-full px-3 py-2 text-xs"
                  >
                    <option value="scratch" className="bg-white dark:bg-[#1C1C26]">Surface Scratch</option>
                    <option value="crack" className="bg-white dark:bg-[#1C1C26]">Structural Crack</option>
                    <option value="dent" className="bg-white dark:bg-[#1C1C26]">Impact Dent</option>
                    <option value="pitting" className="bg-white dark:bg-[#1C1C26]">Corrosion Pitting</option>
                    <option value="stain" className="bg-white dark:bg-[#1C1C26]">Surface Stain</option>
                    <option value="none" className="bg-white dark:bg-[#1C1C26]">Clean control (no defects)</option>
                  </select>
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">Surface Material</label>
                  <select
                    value={surfaceType}
                    onChange={(e) => setSurfaceType(e.target.value)}
                    className="bento-input w-full px-3 py-2 text-xs"
                  >
                    <option value="brushed_steel" className="bg-white dark:bg-[#1C1C26]">Brushed Steel</option>
                    <option value="milled_aluminum" className="bg-white dark:bg-[#1C1C26]">Milled Aluminum</option>
                    <option value="ceramic_tile" className="bg-white dark:bg-[#1C1C26]">Ceramic Tile</option>
                    <option value="galvanized_steel" className="bg-white dark:bg-[#1C1C26]">Galvanized Steel</option>
                  </select>
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">Lighting Angle</label>
                  <select
                    value={lightingCondition}
                    onChange={(e) => setLightingCondition(e.target.value)}
                    className="bento-input w-full px-3 py-2 text-xs"
                  >
                    <option value="normal" className="bg-white dark:bg-[#1C1C26]">Normal Ambient</option>
                    <option value="specular" className="bg-white dark:bg-[#1C1C26]">Glancing Highlight</option>
                    <option value="dim" className="bg-white dark:bg-[#1C1C26]">Dim Ambient</option>
                    <option value="harsh" className="bg-white dark:bg-[#1C1C26]">Harsh Directional</option>
                  </select>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right 4 Columns: Sticky Launch Bento Card */}
        <div className="lg:col-span-4 sticky top-4 space-y-4">
          <div className="bento-card p-5 sm:p-6 space-y-5">
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Run Parameters</h3>
              <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Synthesis limits &amp; output serialization</p>
            </div>

            {/* Task Count Slider & Numeric Pill */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">Task Count</label>
                <span className="font-mono text-xs font-bold px-2 py-0.5 rounded-md bg-[#16161A] dark:bg-white text-white dark:text-[#09090D]">
                  {count} tasks
                </span>
              </div>
              <input
                type="range"
                min="1"
                max="100"
                value={count}
                onChange={(e) => setCount(Number(e.target.value))}
                className="w-full accent-[#7C69EF] dark:accent-[#9182FF] cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-zinc-400 font-mono">
                <span>1</span>
                <span>50</span>
                <span>100</span>
              </div>
            </div>

            {/* Random Seed Pill with Shuffle */}
            <div className="space-y-1.5">
              <label className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">PRNG Seed</label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  value={seed}
                  onChange={(e) => setSeed(Number(e.target.value))}
                  className="bento-input flex-1 px-3 py-2 text-xs font-mono"
                />
                <button
                  type="button"
                  onClick={handleRandomizeSeed}
                  className="w-9 h-9 rounded-md bg-white dark:bg-[#1C1C26] hover:bg-zinc-100 dark:hover:bg-[#252536] border border-black/[0.06] dark:border-white/[0.08] flex items-center justify-center text-zinc-600 dark:text-zinc-300 transition"
                  title="Randomize seed"
                >
                  <Dices className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Output Format Segmented Pill */}
            <div className="space-y-1.5">
              <label className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">Serialization Format</label>
              <div className="flex bg-[#EAEAF2] dark:bg-[#242432] rounded-md p-1 gap-1">
                <button
                  type="button"
                  onClick={() => setOutputFormat("jsonl")}
                  className={`flex-1 py-1 rounded-md text-xs font-semibold transition ${
                    outputFormat === "jsonl"
                      ? "bg-[#16161A] dark:bg-white text-white dark:text-[#09090D] shadow-xs"
                      : "text-zinc-600 dark:text-zinc-400 hover:text-black dark:hover:text-white"
                  }`}
                >
                  JSONL
                </button>
                <button
                  type="button"
                  onClick={() => setOutputFormat("parquet")}
                  className={`flex-1 py-1 rounded-md text-xs font-semibold transition ${
                    outputFormat === "parquet"
                      ? "bg-[#16161A] dark:bg-white text-white dark:text-[#09090D] shadow-xs"
                      : "text-zinc-600 dark:text-zinc-400 hover:text-black dark:hover:text-white"
                  }`}
                >
                  Parquet
                </button>
              </div>
            </div>

            {/* Launch Button with Full Width .btn-pill-dark */}
            <button
              type="submit"
              disabled={isGenerating || loadingFamilies || families.length === 0}
              className="w-full btn-pill-dark py-3 text-xs font-bold disabled:opacity-50"
            >
              {isGenerating ? (
                <>
                  <RotateCw className="w-4 h-4 animate-spin text-[#7C69EF] dark:text-[#9182FF]" />
                  <span>Generating · {elapsedSeconds}s elapsed</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  <span>Generate Benchmark Run</span>
                </>
              )}
            </button>
            {isGenerating && <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3]" role="status" aria-live="polite">{progressMsg} Progress is indeterminate until the server returns the completed run.</p>}

            {/* Success Notification */}
            {generatedRunId && generationSummary && !isGenerating && (
              <div className="bento-inner p-3.5 space-y-2 bg-[#ECFDF5] dark:bg-emerald-950/40 border border-[#A7F3D0] dark:border-emerald-600/30">
                <div className="flex items-center gap-2 text-emerald-800 dark:text-emerald-300 text-xs font-bold">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                  <span>Dataset Generated Successfully</span>
                </div>
                <p className="text-xs">{generationSummary.manifest.total_generated} generated · {generationSummary.manifest.total_accepted} accepted · {generationSummary.manifest.total_rejected} rejected</p>
                <p className="text-[11px] font-mono">Seed {generationSummary.manifest.config.seed} · Dataset {generationSummary.run_id} · Pipeline v{generationSummary.manifest.pipeline_version}</p>
                {generationSummary.manifest.total_rejected > 0 && <p className="text-[11px]">Rejected tasks are retained for authorized review. They are excluded from public exports and evaluation; they were not silently replaced.</p>}
                <button
                  type="button"
                  onClick={onNavigateToExplorer}
                  className="w-full btn-pill-dark text-xs py-2 bg-emerald-900 hover:bg-emerald-950 dark:bg-emerald-700 dark:text-white"
                >
                  <span>Inspect in Dataset Explorer</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}

            {/* Graceful HTTP 503 Banner */}
            {isServiceUnavailable503 && (
              <div className="rounded-md bg-amber-50 dark:bg-amber-950/40 border border-amber-200/70 dark:border-amber-500/30 p-4 space-y-3">
                <div className="flex items-start gap-2.5 text-amber-900 dark:text-amber-200 text-xs">
                  <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-bold block">Surface Defect CV Service Offline</span>
                    <span className="text-[11px] text-amber-800 dark:text-amber-300 mt-0.5 block leading-relaxed">
                      The OpenCV/Ray synthetic defect renderer is not loaded. Try Analog Gauges or Scientific Bar Charts.
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => handleFamilyChange("gauges")}
                    className="btn-pill-light text-xs py-1.5 px-3 bg-white dark:bg-[#1C1C26] text-amber-900 dark:text-amber-200"
                  >
                    Switch to Gauges
                  </button>
                  <button
                    type="button"
                    onClick={() => handleFamilyChange("charts")}
                    className="btn-pill-light text-xs py-1.5 px-3 bg-white dark:bg-[#1C1C26] text-amber-900 dark:text-amber-200"
                  >
                    Switch to Charts
                  </button>
                </div>
              </div>
            )}

            {/* General Generation Error */}
            {generationError && !isServiceUnavailable503 && (
              <div className="bento-inner p-3 text-xs bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-700/30 text-rose-800 dark:text-rose-300">
                {generationError}
              </div>
            )}
          </div>
        </div>
      </form>
    </div>
  );
}
