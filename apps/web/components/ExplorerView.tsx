"use client";

import React, { useEffect, useState, useMemo } from "react";
import {
  Compass,
  Search,
  Filter,
  Download,
  Sparkles,
  ChevronLeft,
  ChevronRight,
  FileCode,
  Archive,
  Eye,
  CheckCircle2,
  AlertCircle,
  RotateCw,
  Layers,
  ArrowRight,
  ShieldCheck,
  ShieldAlert,
} from "lucide-react";
import {
  TaskRecord,
  fetchRunTasks,
  getTaskImageUrl,
  downloadDatasetExport,
} from "../lib/api";
import ReviewerDrawer from "./ReviewerDrawer";

interface ExplorerViewProps {
  selectedRunId: string | null;
  onOpenGenerator: () => void;
  reviewerKey: string;
  onUpdateReviewerKey: (key: string) => void;
}

const ITEMS_PER_PAGE = 12;

function formatTaskTypeName(name: string): string {
  return name
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export default function ExplorerView({
  selectedRunId,
  onOpenGenerator,
  reviewerKey,
  onUpdateReviewerKey,
}: ExplorerViewProps) {
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Filters & Search
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedDifficulty, setSelectedDifficulty] = useState<number | "all">("all");
  const [selectedType, setSelectedType] = useState<string>("all");
  const [acceptedOnly, setAcceptedOnly] = useState(false);

  // Pagination
  const [currentPage, setCurrentPage] = useState(1);

  // Active Reviewer Drawer state
  const [activeTaskForReview, setActiveTaskForReview] = useState<TaskRecord | null>(null);

  // Export State
  const [isExporting, setIsExporting] = useState<string | null>(null);

  // Load Tasks when selectedRunId changes
  useEffect(() => {
    if (!selectedRunId) {
      setTasks([]);
      return;
    }

    let isMounted = true;
    setLoading(true);
    setError(null);

    fetchRunTasks(selectedRunId, 100, 0, acceptedOnly)
      .then((data) => {
        if (!isMounted) return;
        setTasks(data);
        setCurrentPage(1);
      })
      .catch((err: any) => {
        if (!isMounted) return;
        setError(err.message || "Failed to load run tasks");
        setTasks([]);
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [selectedRunId, acceptedOnly]);

  const availableTypes = useMemo(() => {
    const set = new Set<string>();
    tasks.forEach((t) => {
      if (t.task_type) set.add(t.task_type);
    });
    return Array.from(set);
  }, [tasks]);

  const filteredTasks = useMemo(() => {
    return tasks.filter((t) => {
      if (selectedDifficulty !== "all" && t.difficulty !== selectedDifficulty) {
        return false;
      }
      if (selectedType !== "all" && t.task_type !== selectedType) {
        return false;
      }
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase();
        const matchesQ = t.question?.toLowerCase().includes(query);
        const matchesId = t.task_id?.toLowerCase().includes(query);
        if (!matchesQ && !matchesId) return false;
      }
      return true;
    });
  }, [tasks, selectedDifficulty, selectedType, searchQuery]);

  const totalPages = Math.max(1, Math.ceil(filteredTasks.length / ITEMS_PER_PAGE));
  const paginatedTasks = useMemo(() => {
    const start = (currentPage - 1) * ITEMS_PER_PAGE;
    return filteredTasks.slice(start, start + ITEMS_PER_PAGE);
  }, [filteredTasks, currentPage]);

  const handleExport = async (format: "jsonl" | "parquet" | "zip") => {
    if (!selectedRunId) return;
    setIsExporting(format);
    try {
      if (format === "zip") {
        await downloadDatasetExport(selectedRunId, Boolean(reviewerKey), "jsonl", reviewerKey);
      } else {
        await downloadDatasetExport(selectedRunId, Boolean(reviewerKey), format, reviewerKey);
      }
    } catch (err: any) {
      alert(`Export failed: ${err.message || "Unknown error"}`);
    } finally {
      setIsExporting(null);
    }
  };

  const getDifficultyBadge = (lvl: number) => {
    switch (lvl) {
      case 1:
        return "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border-emerald-200/80 dark:border-emerald-600/30";
      case 2:
        return "bg-teal-50 dark:bg-teal-950/40 text-teal-700 dark:text-teal-300 border-teal-200/80 dark:border-teal-600/30";
      case 3:
        return "bg-sky-50 dark:bg-sky-950/40 text-sky-700 dark:text-sky-300 border-sky-200/80 dark:border-sky-600/30";
      case 4:
        return "bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border-amber-200/80 dark:border-amber-600/30";
      case 5:
        return "bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border-rose-200/80 dark:border-rose-600/30";
      default:
        return "bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 border-zinc-200 dark:border-zinc-700";
    }
  };

  if (!selectedRunId) {
    return (
      <div className="max-w-2xl mx-auto py-16 text-center">
        <div className="bento-card p-10 space-y-4">
          <div className="w-12 h-12 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center mx-auto">
            <Compass className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-base font-bold text-[#16161A] dark:text-[#F4F4F8]">
              No Benchmark Run Selected
            </h3>
            <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] mt-1 max-w-md mx-auto leading-relaxed">
              Select an initialized benchmark run from the top switcher or generate a new synthetic dataset to inspect challenges and ground-truth contracts.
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

  return (
    <div className="w-full max-w-[1720px] mx-auto space-y-5 pb-16">
      {/* 2-Column Bento Split */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Left Main Grid (xl:col-span-9) */}
        <div className="xl:col-span-9 space-y-4">
          {/* Top Filter Bar */}
          <div className="bento-card p-3 sm:p-4 space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
              {/* Search Pill */}
              <div className="md:col-span-5 relative flex items-center">
                <Search className="w-4 h-4 text-zinc-400 absolute left-3.5 pointer-events-none" />
                <input
                  type="text"
                  placeholder="Search question text or task ID..."
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    setCurrentPage(1);
                  }}
                  className="bento-input w-full pl-9 pr-4 py-2 text-xs"
                />
              </div>

              {/* Horizontal Difficulty Filter Pills */}
              <div className="md:col-span-4 flex items-center bg-[#EAEAF2] dark:bg-[#242432] rounded-md p-1 gap-1">
                <button
                  onClick={() => {
                    setSelectedDifficulty("all");
                    setCurrentPage(1);
                  }}
                  className={`flex-1 py-1 rounded-md text-xs font-semibold transition ${
                    selectedDifficulty === "all"
                      ? "bg-[#16161A] dark:bg-white text-white dark:text-[#09090D] shadow-xs"
                      : "text-zinc-600 dark:text-zinc-400 hover:text-black dark:hover:text-white"
                  }`}
                >
                  All
                </button>
                {[1, 2, 3, 4, 5].map((lvl) => (
                  <button
                    key={lvl}
                    onClick={() => {
                      setSelectedDifficulty(lvl);
                      setCurrentPage(1);
                    }}
                    className={`flex-1 py-1 rounded-md text-xs font-semibold transition ${
                      selectedDifficulty === lvl
                        ? "bg-[#16161A] dark:bg-white text-white dark:text-[#09090D] shadow-xs"
                        : "text-zinc-600 dark:text-zinc-400 hover:text-black dark:hover:text-white"
                    }`}
                  >
                    L{lvl}
                  </button>
                ))}
              </div>

              {/* Task Type Filter Dropdown */}
              <div className="md:col-span-3">
                <select
                  value={selectedType}
                  onChange={(e) => {
                    setSelectedType(e.target.value);
                    setCurrentPage(1);
                  }}
                  className="bento-input w-full px-3 py-2 text-xs cursor-pointer appearance-none"
                >
                  <option value="all" className="bg-white dark:bg-[#1C1C26]">All Types ({availableTypes.length})</option>
                  {availableTypes.map((type) => (
                    <option key={type} value={type} className="bg-white dark:bg-[#1C1C26]">
                      {formatTaskTypeName(type)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Quick Status Sub-Strip */}
            <div className="flex items-center justify-between text-xs text-[#6E6E7A] dark:text-[#A1A1B3] px-1 pt-1">
              <span>
                Showing <strong className="text-[#16161A] dark:text-[#F4F4F8]">{filteredTasks.length}</strong> of {tasks.length} tasks
              </span>
              <span className="font-mono text-[11px]">Run #{selectedRunId.slice(-8)}</span>
            </div>
          </div>

          {/* Loading Indicator */}
          {loading && (
            <div className="bento-card p-12 text-center space-y-3">
              <div className="w-7 h-7 border-2 border-zinc-200 border-t-[#7C69EF] dark:border-t-[#9182FF] rounded-full animate-spin mx-auto" />
              <p className="text-xs font-medium text-[#6E6E7A] dark:text-[#A1A1B3]">Loading challenge tasks...</p>
            </div>
          )}

          {/* Error State with Retry Button */}
          {error && !loading && (
            <div className="bento-card p-6 bg-rose-50/80 dark:bg-rose-950/40 border-rose-200 dark:border-rose-700/30 text-rose-900 dark:text-rose-200 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <AlertCircle className="w-5 h-5 text-rose-600 dark:text-rose-400 shrink-0" />
                <div>
                  <p className="text-xs font-bold">Failed to load dataset tasks</p>
                  <p className="text-[11px] text-rose-700 dark:text-rose-300 mt-0.5">{error}</p>
                </div>
              </div>
              <button
                onClick={() => {
                  setLoading(true);
                  fetchRunTasks(selectedRunId, 100, 0, acceptedOnly)
                    .then((data) => setTasks(data))
                    .catch((e) => setError(e.message))
                    .finally(() => setLoading(false));
                }}
                className="btn-pill-light text-rose-800 dark:text-rose-200"
              >
                Retry Fetch
              </button>
            </div>
          )}

          {/* 3 to 4 Column Responsive Media Card Grid */}
          {!loading && !error && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4 gap-4">
              {paginatedTasks.map((t) => {
                const imgUrl = getTaskImageUrl(selectedRunId, t.task_id);
                const isDefect = t.family === "manufacturing_defects" || t.task_type.includes("defect");

                return (
                  <div
                    key={t.task_id}
                    onClick={() => setActiveTaskForReview(t)}
                    className="bento-card p-3.5 space-y-3 hover-lift cursor-pointer flex flex-col justify-between group"
                  >
                    {/* Top: Image Frame with Illuminated Specimen Slide in Dark Mode */}
                    <div
                      className={`w-full aspect-[4/3] rounded-md overflow-hidden flex items-center justify-center p-2 relative transition-all ${
                        isDefect
                          ? "bg-[#16161A] border border-white/10"
                          : "bg-white dark:bg-[#F8F9FC] border border-black/[0.04] dark:border-white/10 shadow-xs"
                      }`}
                    >
                      <img
                        src={imgUrl}
                        alt={`Task ${t.task_id}`}
                        className="max-h-full max-w-full object-contain rounded-md group-hover:scale-105 transition-transform duration-300 filter contrast-[1.02]"
                        loading="lazy"
                        onError={(e) => {
                          (e.target as HTMLElement).style.display = "none";
                        }}
                      />
                      <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity">
                        <span className="w-7 h-7 rounded-md bg-white/95 dark:bg-[#1C1C26]/90 text-black dark:text-white shadow-md flex items-center justify-center">
                          <Eye className="w-3.5 h-3.5" />
                        </span>
                      </div>
                    </div>

                    {/* Metadata & Labels */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        {/* Soft Lavender Pill Tag */}
                        <span className="px-2 py-0.5 rounded-md text-[10px] font-semibold bg-[#ECE9FF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] truncate">
                          {formatTaskTypeName(t.task_type)}
                        </span>

                        {/* Crisp L1–L5 Badge */}
                        <span
                          className={`px-2 py-0.5 rounded-md text-[10px] font-mono font-bold border ${getDifficultyBadge(
                            t.difficulty
                          )}`}
                        >
                          L{t.difficulty}
                        </span>
                      </div>

                      {/* Clean 2-Line Question Text */}
                      <p className="font-sans text-[13px] leading-[1.55] font-normal text-[#16161A] dark:text-[#F4F4F8] line-clamp-2">
                        {t.question}
                      </p>

                      {/* Task ID Footer (Zero Oracle Answer Leakage) */}
                      <div className="pt-2 border-t border-black/[0.04] dark:border-white/[0.06] flex items-center justify-between text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3] font-mono">
                        <span className="truncate max-w-[150px]">#{t.task_id}</span>
                        <span className="text-[#7C69EF] dark:text-[#9182FF] group-hover:underline font-sans font-semibold">Inspect &rarr;</span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Clean Pagination Pills */}
          {!loading && !error && filteredTasks.length > ITEMS_PER_PAGE && (
            <div className="flex items-center justify-between pt-3">
              <span className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3]">
                Page {currentPage} of {totalPages}
              </span>
              <div className="flex items-center gap-1.5">
                <button
                  disabled={currentPage <= 1}
                  onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                  className="btn-pill-light p-2 disabled:opacity-40"
                  aria-label="Previous page"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <div className="flex items-center gap-1">
                  {Array.from({ length: totalPages }, (_, i) => i + 1).map((pg) => {
                    if (pg === 1 || pg === totalPages || Math.abs(pg - currentPage) <= 1) {
                      return (
                        <button
                          key={pg}
                          onClick={() => setCurrentPage(pg)}
                          className={`w-7 h-7 rounded-md text-xs font-semibold transition ${
                            currentPage === pg
                              ? "bg-[#16161A] dark:bg-white text-white dark:text-[#09090D]"
                              : "bg-white dark:bg-[#1C1C26] text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800"
                          }`}
                        >
                          {pg}
                        </button>
                      );
                    }
                    if (pg === 2 || pg === totalPages - 1) {
                      return <span key={pg} className="px-1 text-zinc-400">...</span>;
                    }
                    return null;
                  })}
                </div>
                <button
                  disabled={currentPage >= totalPages}
                  onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                  className="btn-pill-light p-2 disabled:opacity-40"
                  aria-label="Next page"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Right Sticky Collections & Exports Card (xl:col-span-3) */}
        <div className="xl:col-span-3 sticky top-4 space-y-4">
          <div className="bento-card p-5 space-y-4">
            <div>
              <h3 className="text-sm font-bold text-[#16161A] dark:text-[#F4F4F8]">Exports &amp; Filters</h3>
              <p className="text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3]">Download dataset artifacts &amp; toggle verification</p>
            </div>

            <div className="space-y-2.5">
              <button
                type="button"
                disabled={isExporting !== null || tasks.length === 0}
                onClick={() => handleExport("jsonl")}
                className="w-full bento-inner p-3.5 flex items-center justify-between text-left hover-lift cursor-pointer disabled:opacity-40 group"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-md bg-[#F0EDFF] dark:bg-[#262046] text-[#7C69EF] dark:text-[#9182FF] flex items-center justify-center">
                    <FileCode className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">tasks.jsonl</div>
                    <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Sanitized JSONL</div>
                  </div>
                </div>
                <Download className="w-4 h-4 text-zinc-400 group-hover:text-black dark:group-hover:text-white transition-colors" />
              </button>

              <button
                type="button"
                disabled={isExporting !== null || tasks.length === 0}
                onClick={() => handleExport("parquet")}
                className="w-full bento-inner p-3.5 flex items-center justify-between text-left hover-lift cursor-pointer disabled:opacity-40 group"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-md bg-[#ECFDF5] dark:bg-emerald-950/40 text-[#10B981] dark:text-emerald-400 flex items-center justify-center">
                    <FileCode className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">tasks.parquet</div>
                    <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Columnar format</div>
                  </div>
                </div>
                <Download className="w-4 h-4 text-zinc-400 group-hover:text-black dark:group-hover:text-white transition-colors" />
              </button>

              <button
                type="button"
                disabled={isExporting !== null || tasks.length === 0}
                onClick={() => handleExport("zip")}
                className="w-full bento-inner p-3.5 flex items-center justify-between text-left hover-lift cursor-pointer disabled:opacity-40 group"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-md bg-[#FFFBEB] dark:bg-amber-950/40 text-[#D97706] dark:text-amber-400 flex items-center justify-center">
                    <Archive className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8]">Verified ZIP</div>
                    <div className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Images + manifests</div>
                  </div>
                </div>
                <Download className="w-4 h-4 text-zinc-400 group-hover:text-black dark:group-hover:text-white transition-colors" />
              </button>
            </div>

            {/* Accepted Tasks Only Toggle */}
            <div className="bento-inner p-3.5 flex items-center justify-between">
              <div>
                <span className="text-xs font-bold text-[#16161A] dark:text-[#F4F4F8] block">Accepted Only</span>
                <span className="text-[10px] text-[#6E6E7A] dark:text-[#A1A1B3]">Exclude rejected</span>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={acceptedOnly}
                  onChange={(e) => setAcceptedOnly(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-9 h-5 bg-zinc-200 dark:bg-zinc-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-zinc-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-[#16161A] dark:peer-checked:bg-[#9182FF]"></div>
              </label>
            </div>
          </div>
        </div>
      </div>

      <ReviewerDrawer
        isOpen={Boolean(activeTaskForReview)}
        onClose={() => setActiveTaskForReview(null)}
        runId={selectedRunId}
        task={activeTaskForReview}
        reviewerKey={reviewerKey}
        onUpdateReviewerKey={onUpdateReviewerKey}
      />
    </div>
  );
}
