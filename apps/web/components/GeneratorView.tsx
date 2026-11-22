"use client";

import React, { useState } from "react";
import {
  ShieldCheck,
  Gauge,
  BarChart2,
  Table,
  Shuffle,
  Search,
  Layers,
  ArrowLeftRight,
  Shield,
  TrendingUp,
  Dice5,
  FileCode,
  Target,
  LayoutGrid,
  Settings,
  Check,
  CornerRightDown,
  Zap,
  AlertTriangle,
  CheckCircle,
  Sparkles,
  Sun,
  Activity,
} from "lucide-react";
import { createGenerationRun, GenerationSpec } from "../lib/api";

interface GeneratorViewProps {
  onRunCreated: (runId: string) => void;
}

const FAMILIES = [
  {
    id: "manufacturing_defects",
    name: "Manufacturing Quality Inspection",
    title: (
      <>
        Manufacturing Quality
        <br />
        Inspection
      </>
    ),
    license: "VisiProof Core",
    icon: ShieldCheck,
    description: "High-precision metallic defect reasoning: scratches, cracks, 3D dents, pitting, stains, and control.",
    activeBg: "clay-card-purple",
    activeBorder: "border-[#7666F6]",
    activeShadow: "shadow-[10px_16px_28px_rgba(103,88,243,0.24),-6px_-6px_14px_rgba(255,255,255,0.95),inset_-6px_-6px_12px_rgba(103,88,243,0.2),inset_6px_6px_12px_rgba(255,255,255,0.98)]",
    badgeBg: "bg-[#604EFA]/15",
    badgeText: "text-[#503EE0]",
    badgeBorder: "border-[#604EFA]/20",
    badgeCheck: "bg-[#7666F6]",
    iconBg: "bg-gradient-to-br from-[#8070FF] to-[#604EFA]",
    iconShadow: "shadow-[6px_8px_16px_rgba(103,88,243,0.35),-2px_-2px_6px_rgba(255,255,255,0.8),inset_-3px_-3px_6px_rgba(0,0,0,0.2),inset_3px_3px_6px_rgba(255,255,255,0.8)]",
    titleColor: "text-[#1A1A40]",
    descColor: "text-[#5A5B80]",
  },
  {
    id: "gauges",
    name: "Analog Gauges & Instruments",
    title: (
      <>
        Analog Gauges &amp;
        <br />
        Instruments
      </>
    ),
    license: "MIT",
    icon: Gauge,
    description: "High-precision speedometer, pressure gauge, and thermometer dials with 5-level cognition.",
    activeBg: "clay-card-green",
    activeBorder: "border-[#26C782]",
    activeShadow: "shadow-[10px_16px_28px_rgba(38,199,130,0.24),-6px_-6px_14px_rgba(255,255,255,0.95),inset_-6px_-6px_12px_rgba(38,199,130,0.2),inset_6px_6px_12px_rgba(255,255,255,0.98)]",
    badgeBg: "bg-[#26C782]/15",
    badgeText: "text-[#198C5A]",
    badgeBorder: "border-[#26C782]/20",
    badgeCheck: "bg-[#26C782]",
    iconBg: "bg-gradient-to-br from-[#4EE3A5] to-[#26C782]",
    iconShadow: "shadow-[6px_8px_16px_rgba(38,199,130,0.35),-2px_-2px_6px_rgba(255,255,255,0.8),inset_-3px_-3px_6px_rgba(0,0,0,0.2),inset_3px_3px_6px_rgba(255,255,255,0.8)]",
    titleColor: "text-[#113524]",
    descColor: "text-[#486B5A]",
  },
  {
    id: "charts",
    name: "Statistical Bar Charts",
    title: "Statistical Bar Charts",
    license: "Apache-2.0",
    icon: BarChart2,
    description: "Ordered single-series bar charts with exact order-statistic labels and pixel coordinate.",
    activeBg: "clay-card-amber",
    activeBorder: "border-[#FCA223]",
    activeShadow: "shadow-[10px_16px_28px_rgba(245,158,11,0.24),-6px_-6px_14px_rgba(255,255,255,0.95),inset_-6px_-6px_12px_rgba(245,158,11,0.2),inset_6px_6px_12px_rgba(255,255,255,0.98)]",
    badgeBg: "bg-[#FCA223]/15",
    badgeText: "text-[#AF6803]",
    badgeBorder: "border-[#FCA223]/20",
    badgeCheck: "bg-[#FCA223]",
    iconBg: "bg-gradient-to-br from-[#FFC253] to-[#FCA223]",
    iconShadow: "shadow-[6px_8px_16px_rgba(252,162,35,0.35),-2px_-2px_6px_rgba(255,255,255,0.8),inset_-3px_-3px_6px_rgba(0,0,0,0.2),inset_3px_3px_6px_rgba(255,255,255,0.8)]",
    titleColor: "text-[#382606]",
    descColor: "text-[#735A37]",
  },
  {
    id: "synthetic_charts",
    name: "Grounded Tabular Charts",
    title: (
      <>
        Grounded Tabular
        <br />
        Charts
      </>
    ),
    license: "MIT",
    icon: Table,
    description: "Controlled static Matplotlib visualizations with verifiable pandas queries (argmax, ...).",
    activeBg: "clay-card-pink",
    activeBorder: "border-[#F43F7A]",
    activeShadow: "shadow-[10px_16px_28px_rgba(244,63,122,0.24),-6px_-6px_14px_rgba(255,255,255,0.95),inset_-6px_-6px_12px_rgba(244,63,122,0.2),inset_6px_6px_12px_rgba(255,255,255,0.98)]",
    badgeBg: "bg-[#F43F7A]/15",
    badgeText: "text-[#B8194E]",
    badgeBorder: "border-[#F43F7A]/20",
    badgeCheck: "bg-[#F43F7A]",
    iconBg: "bg-gradient-to-br from-[#FF6B9B] to-[#F43F7A]",
    iconShadow: "shadow-[6px_8px_16px_rgba(244,63,122,0.35),-2px_-2px_6px_rgba(255,255,255,0.8),inset_-3px_-3px_6px_rgba(0,0,0,0.2),inset_3px_3px_6px_rgba(255,255,255,0.8)]",
    titleColor: "text-[#3A1423]",
    descColor: "text-[#754C5D]",
  },
];

const DIFFICULTY_LEVELS = [
  {
    level: 1,
    label: "L1",
    name: (
      <>
        Simple
        <br />
        Perception
      </>
    ),
    desc: "Single defect identification & absence detection (e.g. scratch presence)",
    icon: Search,
    activeBg: "bg-gradient-to-b from-[#DCFAF6] to-[#C3F4EE] shadow-[8px_12px_22px_rgba(20,184,166,0.25),-4px_-4px_10px_#fff,inset_-6px_-6px_12px_rgba(20,184,166,0.22),inset_6px_6px_12px_#fff] border-2 border-[#5EEAD4]",
    badgeBg: "bg-[#2DD4BF]",
    checkBg: "bg-[#0D9488]",
    iconColor: "text-[#0D9488]",
    titleColor: "text-[#0F4C44]",
    descColor: "text-[#1E675D]",
  },
  {
    level: 2,
    label: "L2",
    name: (
      <>
        Discrete
        <br />
        Counting
      </>
    ),
    desc: "Exact multi-instance counting across surface (e.g. 1 to 4 distinct defects)",
    icon: Layers,
    activeBg: "bg-gradient-to-b from-[#E7FAD9] to-[#D2F6B8] shadow-[8px_12px_22px_rgba(132,204,22,0.25),-4px_-4px_10px_#fff,inset_-6px_-6px_12px_rgba(132,204,22,0.22),inset_6px_6px_12px_#fff] border-2 border-[#BEF264]",
    badgeBg: "bg-[#84CC16]",
    checkBg: "bg-[#65A30D]",
    iconColor: "text-[#65A30D]",
    titleColor: "text-[#2A4B06]",
    descColor: "text-[#416912]",
  },
  {
    level: 3,
    label: "L3",
    name: (
      <>
        Spatial
        <br />
        Localization
      </>
    ),
    desc: "Quadrant localization & bounding containment (e.g. top-left, bottom-right)",
    icon: ArrowLeftRight,
    activeBg: "bg-gradient-to-b from-[#FEF5D7] to-[#FDE8B0] shadow-[8px_12px_22px_rgba(245,158,11,0.25),-4px_-4px_10px_#fff,inset_-6px_-6px_12px_rgba(245,158,11,0.22),inset_6px_6px_12px_#fff] border-2 border-[#FDE047]",
    badgeBg: "bg-[#F59E0B]",
    checkBg: "bg-[#D97706]",
    iconColor: "text-[#D97706]",
    titleColor: "text-[#4F3304]",
    descColor: "text-[#785312]",
  },
  {
    level: 4,
    label: "L4",
    name: (
      <>
        Relational
        <br />
        Comparison
      </>
    ),
    desc: "Paired defect area comparison & relative size ranking (Defect A vs Defect B)",
    icon: Shield,
    activeBg: "bg-gradient-to-b from-[#FFEBDC] to-[#FED6BF] shadow-[8px_12px_22px_rgba(249,115,22,0.25),-4px_-4px_10px_#fff,inset_-6px_-6px_12px_rgba(249,115,22,0.22),inset_6px_6px_12px_#fff] border-2 border-[#FDBA74]",
    badgeBg: "bg-[#F97316]",
    checkBg: "bg-[#EA580C]",
    iconColor: "text-[#EA580C]",
    titleColor: "text-[#522105]",
    descColor: "text-[#7A360D]",
  },
  {
    level: 5,
    label: "L5",
    name: (
      <>
        Region
        <br />
        Comprehension
      </>
    ),
    desc: "Constrained region inspection with visual bounding markers (Zone 1 filter)",
    icon: TrendingUp,
    activeBg: "bg-gradient-to-b from-[#FFE4ED] to-[#FFC5D9] shadow-[8px_12px_22px_rgba(236,72,153,0.25),-4px_-4px_10px_#fff,inset_-6px_-6px_12px_rgba(236,72,153,0.22),inset_6px_6px_12px_#fff] border-2 border-[#F9A8D4]",
    badgeBg: "bg-[#EC4899]",
    checkBg: "bg-[#DB2777]",
    iconColor: "text-[#DB2777]",
    titleColor: "text-[#580B2B]",
    descColor: "text-[#7D1E45]",
  },
];

const FAMILY_TASK_TYPES: Record<string, Array<{ id: string; name: string }>> = {
  manufacturing_defects: [
    { id: "identification", name: "Defect Class Identification (L1)" },
    { id: "counting", name: "Discrete Instance Counting (L2)" },
    { id: "spatial", name: "Quadrant Localization (L3)" },
    { id: "comparison", name: "Relational Area Comparison (L4)" },
    { id: "region", name: "Constrained Region Comprehension (L5)" },
  ],
  gauges: [
    { id: "minimum_scale_value", name: "Minimum Scale Value (L1)" },
    { id: "lower_or_upper_half", name: "Dial Bisection (L2)" },
    { id: "needle_value_nearest_tick", name: "Nearest Minor Tick Reading (L3)" },
    { id: "danger_zone_status", name: "Danger Zone Threshold (L4)" },
    { id: "quarter_range_increase", name: "Quarter Range Extrapolation (L5)" },
  ],
  charts: [
    { id: "order_statistic_label", name: "Order Statistic Label (Rank Nth)" },
    { id: "maximum_label", name: "Maximum Category Label" },
    { id: "minimum_label", name: "Minimum Category Label" },
    { id: "order_statistic_value", name: "Order Statistic Scalar Value" },
  ],
  synthetic_charts: [
    { id: "maximum_category", name: "Maximum Category Query" },
    { id: "minimum_category", name: "Minimum Category Query" },
  ],
};

const SURFACES = [
  { id: "brushed_steel", name: "Brushed Steel", desc: "Linear micro-grooves & anisotropic reflections" },
  { id: "milled_aluminum", name: "Milled Aluminum", desc: "Concentric CNC toolpath arcs" },
  { id: "ceramic_tile", name: "Ceramic Tile", desc: "Fine granular pores & smooth planar finish" },
  { id: "galvanized_steel", name: "Galvanized Steel", desc: "Crystalline zinc spangle facets" },
];

const DEFECT_CLASSES = [
  { id: "scratch", name: "Scratch", badge: "Linear" },
  { id: "crack", name: "Crack", badge: "Fracture" },
  { id: "dent", name: "3D Dent", badge: "Heightfield" },
  { id: "pitting", name: "Pitting", badge: "Porosity" },
  { id: "stain", name: "Stain", badge: "Discoloration" },
  { id: "none", name: "Defect-Free", badge: "Control" },
];

export const GeneratorView: React.FC<GeneratorViewProps> = ({ onRunCreated }) => {
  const [selectedFamily, setSelectedFamily] = useState<string>("manufacturing_defects");
  const [selectedLevels, setSelectedLevels] = useState<number[]>([1, 2, 3, 4, 5]);
  const [selectedTaskTypes, setSelectedTaskTypes] = useState<string[]>([]);
  const [selectedSurface, setSelectedSurface] = useState<string>("brushed_steel");
  const [selectedClasses, setSelectedClasses] = useState<string[]>([
    "scratch",
    "crack",
    "dent",
    "pitting",
    "stain",
  ]);
  const [selectedLighting, setSelectedLighting] = useState<string>("normal");
  const [selectedNoise, setSelectedNoise] = useState<string>("low");
  const [outputFormat, setOutputFormat] = useState<"jsonl" | "parquet">("jsonl");
  const [taskCount, setTaskCount] = useState<number>(25);
  const [seed, setSeed] = useState<number>(42);
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [lastManifest, setLastManifest] = useState<any | null>(null);

  const toggleLevel = (lvl: number) => {
    if (selectedLevels.includes(lvl)) {
      if (selectedLevels.length > 1) {
        setSelectedLevels(selectedLevels.filter((l) => l !== lvl));
      }
    } else {
      setSelectedLevels([...selectedLevels, lvl].sort());
    }
  };

  const toggleTaskType = (typeId: string) => {
    if (selectedTaskTypes.includes(typeId)) {
      setSelectedTaskTypes(selectedTaskTypes.filter((t) => t !== typeId));
    } else {
      setSelectedTaskTypes([...selectedTaskTypes, typeId]);
    }
  };

  const toggleDefectClass = (clsId: string) => {
    if (selectedClasses.includes(clsId)) {
      if (selectedClasses.length > 1) {
        setSelectedClasses(selectedClasses.filter((c) => c !== clsId));
      }
    } else {
      setSelectedClasses([...selectedClasses, clsId]);
    }
  };

  const handleFamilyChange = (famId: string) => {
    setSelectedFamily(famId);
    setSelectedTaskTypes([]);
  };

  const handleGenerate = async () => {
    setIsGenerating(true);
    setError(null);
    setLastManifest(null);

    const spec: GenerationSpec = {
      family: selectedFamily,
      task_types: selectedTaskTypes,
      difficulty_levels: selectedLevels,
      count: taskCount,
      seed: seed,
      output_format: outputFormat,
      defect_options:
        selectedFamily === "manufacturing_defects"
          ? {
              surface: selectedSurface,
              classes: selectedClasses,
              lighting: selectedLighting,
              noise: selectedNoise,
            }
          : undefined,
    };

    try {
      const resp = await createGenerationRun(spec);
      setLastManifest(resp.manifest);
      onRunCreated(resp.run_id);
    } catch (err: any) {
      setError(err.message || "Failed to generate benchmark dataset.");
    } finally {
      setIsGenerating(false);
    }
  };

  const availableTaskTypes = FAMILY_TASK_TYPES[selectedFamily] || [];
  const activeTaskTypesCount =
    selectedTaskTypes.length > 0 ? selectedTaskTypes.length : availableTaskTypes.length;

  return (
    <div className="flex flex-col gap-5">
      {/* Page Title Area */}
      <section className="mt-1 mb-2 flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="flex items-center text-amber-400">
              <Sparkles className="w-6 h-6 filter drop-shadow" />
            </div>
            <h2 className="text-3xl font-black text-[#131F3B] tracking-tight">
              Synthetic Benchmark Generator
            </h2>
          </div>
          <p className="text-sm font-semibold text-[#485B7E] mt-1">
            Generate programmatic manufacturing inspection tasks with deterministic ground-truth reference answers and independent multi-check validation.
          </p>
        </div>

        {/* 3D Stacked Card Visual Art */}
        <div className="relative hidden lg:block mr-6 pointer-events-none select-none">
          <div className="w-28 h-20 rounded-2xl bg-gradient-to-tr from-sky-400 to-indigo-500 shadow-[0_12px_24px_rgba(20,50,90,0.18),inset_0_2px_4px_#fff] flex flex-col justify-center items-center border border-white text-white p-2">
            <ShieldCheck className="w-8 h-8 text-amber-300 mb-1" />
            <span className="text-[10px] font-black uppercase tracking-wider">VisiProof AI</span>
          </div>
        </div>
      </section>

      {/* Main Grid Layout */}
      <main className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* LEFT COLUMN: Task Configurator (8 Cols) */}
        <div className="lg:col-span-8 flex flex-col gap-4">
          {/* SECTION 1: Select Visual Task Family */}
          <div className="clay-card p-5 border-2 border-white/95">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-[#F96C4F] text-white font-extrabold text-xs flex items-center justify-center shadow-[0_2px_6px_rgba(249,108,79,0.5)]">
                  1
                </span>
                <h3 className="text-base font-extrabold text-[#111A34]">Select Task Family</h3>
              </div>
              <div className="flex items-center gap-1 text-[11px] font-bold text-[#64748B]">
                <span>Choose primary benchmark domain</span>
                <CornerRightDown className="w-3.5 h-3.5" />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {FAMILIES.map((fam) => {
                const Icon = fam.icon;
                const isSelected = selectedFamily === fam.id;
                return (
                  <div
                    key={fam.id}
                    onClick={() => handleFamilyChange(fam.id)}
                    className={`relative rounded-2xl p-3.5 cursor-pointer transition-all ${
                      isSelected
                        ? `${fam.activeBg} border-2 ${fam.activeBorder} ${fam.activeShadow} hover:-translate-y-0.5`
                        : "bg-white/85 border border-white/90 shadow-[6px_10px_18px_rgba(30,60,90,0.1),-4px_-4px_10px_rgba(255,255,255,0.95),inset_2px_2px_4px_rgba(255,255,255,0.9)] hover:bg-white hover:-translate-y-1"
                    }`}
                  >
                    {isSelected && (
                      <div
                        className={`absolute -top-2.5 -right-2.5 w-6 h-6 rounded-full ${fam.badgeCheck} text-white flex items-center justify-center shadow-md border-2 border-white`}
                      >
                        <Check className="w-3.5 h-3.5 stroke-[3]" />
                      </div>
                    )}
                    <div className="flex items-start gap-3">
                      <div
                        className={`w-13 h-13 rounded-2xl ${fam.iconBg} flex items-center justify-center text-white ${fam.iconShadow} flex-shrink-0`}
                      >
                        <Icon className="w-6 h-6" />
                      </div>
                      <div className="flex-grow">
                        <div className="flex items-center justify-between mb-1">
                          <h4 className={`font-extrabold text-sm leading-tight ${fam.titleColor}`}>{fam.title}</h4>
                          <span
                            className={`text-[9px] font-extrabold ${fam.badgeBg} ${fam.badgeText} px-2 py-0.5 rounded-full border ${fam.badgeBorder}`}
                          >
                            {fam.license}
                          </span>
                        </div>
                        <p className={`text-[11px] font-semibold leading-snug mt-1 ${fam.descColor}`}>
                          {fam.description}
                        </p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* SECTION 1B: Manufacturing Domain Specific Options */}
          {selectedFamily === "manufacturing_defects" && (
            <div className="clay-card p-5 border-2 border-white/95 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <span className="w-6 h-6 rounded-full bg-[#6758F3] text-white font-extrabold text-xs flex items-center justify-center shadow-[0_2px_6px_rgba(103,88,243,0.5)]">
                    ★
                  </span>
                  <h3 className="text-base font-extrabold text-[#111A34]">
                    Substrate &amp; Defect Taxonomy Settings
                  </h3>
                </div>
                <span className="text-[11px] font-bold text-indigo-700 bg-indigo-50 px-2.5 py-0.5 rounded-full border border-indigo-200">
                  AutoDefect-CV + MMAD
                </span>
              </div>

              {/* Substrate Material Choice */}
              <div>
                <label className="text-xs font-bold text-slate-700 block mb-2">
                  Target Material Substrate:
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                  {SURFACES.map((s) => {
                    const isSelected = selectedSurface === s.id;
                    return (
                      <div
                        key={s.id}
                        onClick={() => setSelectedSurface(s.id)}
                        className={`p-2.5 rounded-xl border cursor-pointer transition-all select-none ${
                          isSelected
                            ? "bg-indigo-50 border-indigo-400 text-indigo-900 shadow-sm"
                            : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"
                        }`}
                      >
                        <div className="flex items-center justify-between mb-1">
                          <span className="text-xs font-bold">{s.name}</span>
                          {isSelected && <Check className="w-3.5 h-3.5 text-indigo-600" />}
                        </div>
                        <p className="text-[10px] text-slate-500 leading-tight">{s.desc}</p>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Defect Classes Selection */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-xs font-bold text-slate-700">
                    Defect Classes to Synthesize ({selectedClasses.length} Selected):
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedClasses(["scratch", "crack", "dent", "pitting", "stain", "none"])
                    }
                    className="text-[10px] font-bold text-indigo-600 hover:underline"
                  >
                    Select All
                  </button>
                </div>
                <div className="flex flex-wrap gap-2">
                  {DEFECT_CLASSES.map((cls) => {
                    const isSelected = selectedClasses.includes(cls.id);
                    return (
                      <button
                        key={cls.id}
                        type="button"
                        onClick={() => toggleDefectClass(cls.id)}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
                          isSelected
                            ? "bg-slate-900 text-white border-slate-900 shadow-xs"
                            : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        {isSelected ? (
                          <Check className="w-3 h-3 text-emerald-400" />
                        ) : (
                          <span className="w-3 h-3 rounded-full border border-slate-300" />
                        )}
                        <span>{cls.name}</span>
                        <span className="text-[9px] opacity-75 font-normal ml-0.5">({cls.badge})</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Robustness Variations (Lighting Profile & Noise) */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
                <div>
                  <label className="text-[11px] font-bold text-slate-600 block mb-1">
                    Lighting Illumination Profile:
                  </label>
                  <select
                    value={selectedLighting}
                    onChange={(e) => setSelectedLighting(e.target.value)}
                    className="w-full text-xs font-semibold bg-white border border-slate-200 rounded-xl px-3 py-1.5 text-slate-800 shadow-2xs focus:outline-none"
                  >
                    <option value="normal">Uniform Diffuse (Ideal Studio Light)</option>
                    <option value="directional">Directional Glare (Specular Ridges)</option>
                    <option value="grazing">Low-Angle Grazing (High Relief Shadow)</option>
                  </select>
                </div>
                <div>
                  <label className="text-[11px] font-bold text-slate-600 block mb-1">
                    Additive Sensor Noise:
                  </label>
                  <select
                    value={selectedNoise}
                    onChange={(e) => setSelectedNoise(e.target.value)}
                    className="w-full text-xs font-semibold bg-white border border-slate-200 rounded-xl px-3 py-1.5 text-slate-800 shadow-2xs focus:outline-none"
                  >
                    <option value="low">Low Noise (σ = 0.02 - Standard Factory Camera)</option>
                    <option value="medium">Medium Noise (σ = 0.05 - Fast Shutter)</option>
                    <option value="none">Zero Noise (Pure Synthetic Render)</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {/* SECTION 2: Reasoning Difficulty Levels (1 to 5) */}
          <div className="clay-card p-5 border-2 border-white/95">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-[#F96C4F] text-white font-extrabold text-xs flex items-center justify-center shadow-[0_2px_6px_rgba(249,108,79,0.5)]">
                  2
                </span>
                <h3 className="text-base font-extrabold text-[#111A34]">
                  Cognitive Reasoning Progression (L1 to L5)
                </h3>
              </div>
              <p className="text-[10px] font-semibold text-[#64748B]">
                5-level cognitive difficulty hierarchy from direct visual perception to multi-step reasoning.
              </p>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-2.5">
              {DIFFICULTY_LEVELS.map((dl) => {
                const Icon = dl.icon;
                const isSelected = selectedLevels.includes(dl.level);
                return (
                  <div
                    key={dl.level}
                    onClick={() => toggleLevel(dl.level)}
                    className={`rounded-2xl p-3 border border-white shadow-[6px_10px_18px_rgba(30,60,90,0.1),-3px_-3px_8px_#fff,inset_2px_2px_4px_#fff] flex flex-col justify-between h-48 relative cursor-pointer select-none transition-all ${
                      isSelected
                        ? `${dl.activeBg} hover:-translate-y-1`
                        : "bg-slate-100/70 opacity-60 grayscale-[30%] hover:opacity-85 hover:-translate-y-0.5"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className={`px-2 py-0.5 rounded-lg ${dl.badgeBg} text-white text-[11px] font-black shadow-sm`}>
                        {dl.label}
                      </span>
                      {isSelected ? (
                        <span className={`w-4 h-4 rounded-full ${dl.checkBg} text-white flex items-center justify-center text-[10px]`}>
                          <Check className="w-3 h-3 stroke-[3]" />
                        </span>
                      ) : (
                        <span className="w-4 h-4 rounded-full border border-slate-300 bg-white" />
                      )}
                    </div>
                    <div className={`w-10 h-10 rounded-xl bg-white/90 mx-auto flex items-center justify-center shadow-[inset_2px_2px_4px_rgba(0,0,0,0.06),inset_-2px_-2px_4px_#fff,0_2px_4px_rgba(0,0,0,0.04)] border border-white ${dl.iconColor} my-1`}>
                      <Icon className="w-5 h-5" />
                    </div>
                    <div className="text-center mt-auto">
                      <h5 className={`font-extrabold text-xs leading-tight ${dl.titleColor}`}>{dl.name}</h5>
                      <p className={`text-[10px] font-medium leading-tight mt-1 ${dl.descColor}`}>{dl.desc}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* SECTION 3: Target Task Types */}
          <div className="clay-card p-5 border-2 border-white/95">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-[#F96C4F] text-white font-extrabold text-xs flex items-center justify-center shadow-[0_2px_6px_rgba(249,108,79,0.5)]">
                  3
                </span>
                <h3 className="text-base font-extrabold text-[#111A34]">Question Categories</h3>
                <span className="text-xs font-semibold text-[#64748B]">
                  {selectedTaskTypes.length === 0
                    ? "(Default: All 5 Categories)"
                    : `(${selectedTaskTypes.length} Selected)`}
                </span>
              </div>
              {selectedTaskTypes.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSelectedTaskTypes([])}
                  className="text-xs font-bold text-[#F96C4F] hover:underline"
                >
                  Reset to All
                </button>
              )}
            </div>

            <div className="flex flex-wrap gap-2.5">
              {availableTaskTypes.map((tt) => {
                const isChecked =
                  selectedTaskTypes.length === 0 || selectedTaskTypes.includes(tt.id);
                return (
                  <div
                    key={tt.id}
                    onClick={() => toggleTaskType(tt.id)}
                    className="flex items-center gap-2 px-3.5 py-2 rounded-2xl bg-white border border-slate-200/80 shadow-[4px_6px_12px_rgba(0,0,0,0.05),-2px_-2px_6px_#fff,inset_2px_2px_4px_#fff] cursor-pointer hover:border-teal-400 hover:-translate-y-0.5 select-none transition-all"
                  >
                    <div
                      className={`w-4 h-4 rounded-md flex items-center justify-center transition-colors ${
                        isChecked ? "bg-[#0D9488] text-white" : "border border-slate-300 bg-white"
                      }`}
                    >
                      {isChecked && <Check className="w-3 h-3 stroke-[3]" />}
                    </div>
                    <span className="text-xs font-bold text-[#1E293B]">{tt.name}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN: Generation Control Panel (4 Cols) */}
        <div className="lg:col-span-4">
          <div className="clay-card overflow-hidden border-2 border-white/95">
            <div className="relative bg-gradient-to-r from-[#FF7B54] via-[#F96C4F] to-[#F15538] px-6 py-5 text-white flex items-center justify-between shadow-[inset_0_-3px_5px_rgba(0,0,0,0.1)]">
              <div className="max-w-[70%]">
                <div className="flex items-center gap-2">
                  <Zap className="w-6 h-6 fill-white" />
                  <h3 className="text-xl font-black tracking-tight">Generate Tasks</h3>
                </div>
                <p className="text-xs font-semibold text-orange-100 mt-1">
                  Configure batch settings and generate verified benchmark tasks.
                </p>
              </div>

              <div className="relative w-14 h-14 rounded-2xl bg-white/20 backdrop-blur-xs flex items-center justify-center border border-white/40 shadow-inner">
                <Settings className="w-7 h-7 text-white animate-spin-slow" />
              </div>
            </div>

            <div className="p-5 flex flex-col gap-4">
              {/* Batch Task Count Slider */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-md bg-amber-100 text-amber-600 flex items-center justify-center">
                      <Layers className="w-3.5 h-3.5" />
                    </div>
                    <label className="text-xs font-extrabold text-[#111A34]">Batch Task Count</label>
                  </div>
                  <span className="px-3 py-0.5 rounded-full bg-[#FFF0EA] text-[#F96C4F] text-xs font-black border border-[#FFD9CA]">
                    {taskCount} tasks
                  </span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="100"
                  value={taskCount}
                  onChange={(e) => setTaskCount(parseInt(e.target.value) || 1)}
                  style={{
                    background: `linear-gradient(to right, #F96C4F 0%, #F96C4F ${taskCount}%, #E2E8F0 ${taskCount}%, #E2E8F0 100%)`,
                  }}
                  className="w-full cursor-pointer"
                />
                <div className="flex justify-between text-[10px] font-bold text-slate-400 mt-1.5 px-0.5">
                  <span>1</span>
                  <span className="text-slate-600 font-extrabold">25 (P0 Benchmark)</span>
                  <span>100 (Max Limit)</span>
                </div>
              </div>

              {/* Deterministic Seed */}
              <div>
                <div className="flex items-center gap-2 mb-1.5">
                  <div className="w-5 h-5 rounded-md bg-orange-100 text-[#F96C4F] flex items-center justify-center">
                    <Dice5 className="w-3.5 h-3.5" />
                  </div>
                  <label className="text-xs font-extrabold text-[#111A34]">Deterministic Seed</label>
                </div>
                <input
                  type="number"
                  value={seed}
                  onChange={(e) => setSeed(parseInt(e.target.value) || 0)}
                  className="w-full bg-[#EAF8F4] border border-[#BDE7D9] rounded-xl px-4 py-2 font-black text-sm text-[#0F3529] shadow-[inset_3px_3px_6px_rgba(130,180,165,0.28),inset_-2px_-2px_4px_#fff] focus:outline-none focus:ring-2 focus:ring-[#26C782]"
                />
                <p className="text-[10px] font-medium text-slate-500 mt-1 leading-normal">
                  Guarantees 100% bitwise reproducibility of generated images, questions, and answers.
                </p>
              </div>

              {/* Export Serialization Format */}
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <div className="w-5 h-5 rounded-md bg-amber-100 text-amber-600 flex items-center justify-center">
                    <FileCode className="w-3.5 h-3.5" />
                  </div>
                  <label className="text-xs font-extrabold text-[#111A34]">Export Serialization Format</label>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setOutputFormat("jsonl")}
                    className={`flex items-center justify-center gap-2 py-2 px-3 rounded-2xl text-xs font-black transition-all ${
                      outputFormat === "jsonl"
                        ? "clay-primary"
                        : "bg-white/80 text-slate-600 shadow-[inset_2px_2px_4px_#fff,inset_-2px_-2px_4px_rgba(0,0,0,0.05),0_2px_6px_rgba(0,0,0,0.04)] border border-slate-200/80 hover:bg-white"
                    }`}
                  >
                    {outputFormat === "jsonl" && <Check className="w-3.5 h-3.5 stroke-[3]" />}
                    <span>Split JSONL</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setOutputFormat("parquet")}
                    className={`flex items-center justify-center gap-2 py-2 px-3 rounded-2xl text-xs font-bold transition-all ${
                      outputFormat === "parquet"
                        ? "clay-primary"
                        : "bg-white/80 text-slate-600 shadow-[inset_2px_2px_4px_#fff,inset_-2px_-2px_4px_rgba(0,0,0,0.05),0_2px_6px_rgba(0,0,0,0.04)] border border-slate-200/80 hover:bg-white"
                    }`}
                  >
                    {outputFormat === "parquet" && <Check className="w-3.5 h-3.5 stroke-[3]" />}
                    <span>Apache Parquet</span>
                  </button>
                </div>
              </div>

              {/* Generation Summary Metrics */}
              <div className="pt-2 border-t border-slate-100">
                <div className="flex items-center gap-1.5 mb-2.5">
                  <BarChart2 className="w-4 h-4 text-orange-500" />
                  <h4 className="text-xs font-black text-[#111A34]">Generation Summary</h4>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div className="bg-gradient-to-br from-[#E7FAF4] to-[#D5F5E7] rounded-2xl p-2.5 flex items-center gap-2 border border-[#C9F3E4] shadow-[4px_6px_14px_rgba(38,199,130,0.2),-2px_-2px_6px_#fff,inset_2px_2px_4px_#fff]">
                    <div className="w-7 h-7 rounded-xl bg-[#26C782] text-white flex items-center justify-center flex-shrink-0 shadow-sm">
                      <Layers className="w-3.5 h-3.5" />
                    </div>
                    <div>
                      <span className="block text-sm font-black text-[#12422C] leading-none">{taskCount}</span>
                      <span className="text-[9px] font-bold text-[#2A7553]">Tasks</span>
                    </div>
                  </div>

                  <div className="bg-gradient-to-br from-[#F0EEFF] to-[#E3DFFF] rounded-2xl p-2.5 flex items-center gap-2 border border-[#DBD7FF] shadow-[4px_6px_14px_rgba(103,88,243,0.2),-2px_-2px_6px_#fff,inset_2px_2px_4px_#fff]">
                    <div className="w-7 h-7 rounded-xl bg-[#6758F3] text-white flex items-center justify-center flex-shrink-0 shadow-sm">
                      <LayoutGrid className="w-3.5 h-3.5" />
                    </div>
                    <div>
                      <span className="block text-sm font-black text-[#1A154B] leading-none">{selectedLevels.length}</span>
                      <span className="text-[9px] font-bold text-[#4B3EC0] leading-tight block">
                        Levels <span className="text-[8px] block opacity-75">(L1 - L5)</span>
                      </span>
                    </div>
                  </div>

                  <div className="bg-gradient-to-br from-[#EBFDF3] to-[#D7FAE3] rounded-2xl p-2.5 flex items-center gap-2 border border-[#C5F7DB] shadow-[4px_6px_14px_rgba(16,185,129,0.2),-2px_-2px_6px_#fff,inset_2px_2px_4px_#fff]">
                    <div className="w-7 h-7 rounded-xl bg-[#10B981] text-white flex items-center justify-center flex-shrink-0 shadow-sm">
                      <Target className="w-3.5 h-3.5" />
                    </div>
                    <div>
                      <span className="block text-sm font-black text-[#0B3D2B] leading-none">{activeTaskTypesCount}</span>
                      <span className="text-[9px] font-bold text-[#1C7353]">Categories</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Primary Generate Button */}
              <button
                type="button"
                onClick={handleGenerate}
                disabled={isGenerating}
                className={`clay-primary mt-1 w-full py-3.5 rounded-2xl font-black text-base flex items-center justify-center gap-2.5 transition-all ${
                  isGenerating ? "opacity-75 cursor-not-allowed" : "cursor-pointer"
                }`}
              >
                {isGenerating ? (
                  <>
                    <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    <span>Synthesizing &amp; Validating...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-5 h-5 text-yellow-300 filter drop-shadow" />
                    <span>Generate {taskCount} Tasks</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </main>

      {/* Error Alert Banner */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl flex items-start space-x-3 text-rose-800 text-sm shadow-md">
          <AlertTriangle className="w-5 h-5 flex-shrink-0 mt-0.5 text-rose-600" />
          <div className="flex-1">
            <h4 className="font-bold">Generation Failed</h4>
            <p className="mt-0.5 text-xs text-rose-700">{error}</p>
          </div>
          <button
            onClick={() => setError(null)}
            className="text-xs font-bold text-rose-600 hover:text-rose-800"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Success Summary Banner */}
      {lastManifest && (
        <div className="p-5 bg-[#E7FAF4] border border-[#C9F3E4] rounded-2xl space-y-3 shadow-md">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <CheckCircle className="w-5 h-5 text-[#26C782]" />
              <h3 className="font-extrabold text-[#113524] text-sm">
                Dataset Generated Successfully — Run {lastManifest.run_id}
              </h3>
            </div>
            <span className="text-xs font-mono bg-white text-emerald-800 px-2 py-1 rounded-full border border-emerald-200 font-bold">
              Pipeline v{lastManifest.pipeline_version}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            <div className="bg-white p-3 rounded-xl border border-emerald-100 shadow-2xs">
              <span className="text-xs text-slate-500 font-semibold block">Total Generated</span>
              <span className="text-lg font-black text-slate-900 font-mono">{lastManifest.total_generated}</span>
            </div>
            <div className="bg-white p-3 rounded-xl border border-emerald-100 shadow-2xs">
              <span className="text-xs text-slate-500 font-semibold block">Independently Accepted</span>
              <span className="text-lg font-black text-emerald-600 font-mono">{lastManifest.total_accepted}</span>
            </div>
            <div className="bg-white p-3 rounded-xl border border-emerald-100 shadow-2xs">
              <span className="text-xs text-slate-500 font-semibold block">Rejected Anomalies</span>
              <span className="text-lg font-black text-rose-600 font-mono">{lastManifest.total_rejected}</span>
            </div>
            <div className="bg-white p-3 rounded-xl border border-emerald-100 shadow-2xs">
              <span className="text-xs text-slate-500 font-semibold block">Output Format</span>
              <span className="text-lg font-black text-slate-700 font-mono">
                {lastManifest.artifacts?.tasks_parquet ? "Parquet + JSONL" : "Split JSONL"}
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
