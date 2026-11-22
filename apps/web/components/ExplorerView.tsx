"use client";

import React, { useEffect, useState } from "react";
import { Download, Filter, Search, ShieldCheck, AlertCircle, Eye, FileText, CheckCircle2 } from "lucide-react";
import {
  downloadDatasetExport,
  fetchPublicTaskDetails,
  fetchRunDetails,
  fetchRunTasks,
  fetchTaskReview,
  getTaskImageUrl,
  RunSummary,
  TaskRecord,
  TaskReviewData,
} from "../lib/api";
import { ReviewerDrawer } from "./ReviewerDrawer";

interface ExplorerViewProps {
  runId: string;
  reviewerKey?: string;
}

export const ExplorerView: React.FC<ExplorerViewProps> = ({ runId, reviewerKey }) => {
  const [runDetails, setRunDetails] = useState<RunSummary | null>(null);
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedDifficulty, setSelectedDifficulty] = useState<number | "all">("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [selectedTaskReview, setSelectedTaskReview] = useState<TaskReviewData | null>(null);
  const [includeAnswerKeyExport, setIncludeAnswerKeyExport] = useState<boolean>(false);
  const [exportFormat, setExportFormat] = useState<"jsonl" | "parquet">("jsonl");
  const [isDownloading, setIsDownloading] = useState<boolean>(false);

  const handleDownload = async () => {
    try {
      setIsDownloading(true);
      setError(null);
      await downloadDatasetExport(runId, includeAnswerKeyExport, exportFormat, reviewerKey);
    } catch (err: any) {
      setError(err.message || "Failed to download export");
    } finally {
      setIsDownloading(false);
    }
  };

  useEffect(() => {
    if (!runId) return;
    loadData();
  }, [runId]);

  const loadData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [details, taskList] = await Promise.all([
        fetchRunDetails(runId),
        fetchRunTasks(runId, 100, 0, false),
      ]);
      setRunDetails(details);
      setTasks(taskList);
    } catch (err: any) {
      setError(err.message || "Failed to load tasks for this run.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleInspectTask = async (taskId: string) => {
    try {
      if (reviewerKey) {
        try {
          const reviewData = await fetchTaskReview(runId, taskId, reviewerKey);
          setSelectedTaskReview(reviewData);
          return;
        } catch (authErr) {
          console.warn("Reviewer endpoint returned error, falling back to public task view:", authErr);
        }
      }
      const publicData = await fetchPublicTaskDetails(runId, taskId);
      setSelectedTaskReview(publicData);
    } catch (err: any) {
      alert(`Failed to load task review: ${err.message}`);
    }
  };

  const filteredTasks = tasks.filter((t) => {
    if (selectedDifficulty !== "all" && t.difficulty !== selectedDifficulty) return false;
    if (searchQuery.trim() !== "") {
      const q = searchQuery.toLowerCase();
      return t.task_id.toLowerCase().includes(q) || t.question.toLowerCase().includes(q) || t.task_type.toLowerCase().includes(q);
    }
    return true;
  });

  const getDifficultyColor = (level: number) => {
    switch (level) {
      case 1:
        return "bg-emerald-100 text-emerald-800 border-emerald-200";
      case 2:
        return "bg-blue-100 text-blue-800 border-blue-200";
      case 3:
        return "bg-amber-100 text-amber-800 border-amber-200";
      case 4:
        return "bg-orange-100 text-orange-800 border-orange-200";
      case 5:
        return "bg-rose-100 text-rose-800 border-rose-200";
      default:
        return "bg-slate-100 text-slate-800 border-slate-200";
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Bar with Run Stats & Export Controls */}
      <div className="clay-card p-6 md:p-7 rounded-[30px] border-2 border-white/95 flex flex-col md:flex-row md:items-center justify-between gap-5">
        <div className="flex items-start gap-3.5">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-[#FFE7D3] to-[#FED2B3] p-1 shadow-[0_4px_10px_rgba(249,108,79,0.25),inset_0_2px_3px_#fff,inset_0_-2px_4px_rgba(200,80,30,0.2)] border border-white flex items-center justify-center flex-shrink-0 mt-0.5">
            <FileText className="w-5 h-5 text-[#F96C4F]" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl font-black text-[#14203E] tracking-tight">Dataset Explorer</h1>
              <span className="font-mono text-xs clay-badge-recessed text-slate-700 px-3 py-0.5 rounded-full font-bold">
                {runId}
              </span>
            </div>
            {runDetails && (
              <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-slate-500 mt-2">
                <span className="clay-badge-recessed px-2.5 py-0.5 rounded-full text-[11px] font-black uppercase text-[#6758F3]">
                  {runDetails.family}
                </span>
                <span className="text-slate-300">•</span>
                <span>Generated: <strong className="text-[#14203E] font-black">{runDetails.total_generated}</strong></span>
                <span className="text-slate-300">•</span>
                <span className="clay-pill-validated px-2.5 py-0.5 rounded-full text-[11px] font-black">
                  Accepted: {runDetails.total_accepted}
                </span>
                {runDetails.total_rejected > 0 && (
                  <>
                    <span className="text-slate-300">•</span>
                    <span className="clay-pill-l5 px-2.5 py-0.5 rounded-full text-[11px] font-black">
                      Rejected: {runDetails.total_rejected}
                    </span>
                  </>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Export Controls */}
        <div className="flex flex-wrap items-center gap-3.5">
          {/* Format Switcher Capsule */}
          <div className="clay-badge-recessed p-1 rounded-full flex items-center gap-1">
            <button
              type="button"
              onClick={() => setExportFormat("jsonl")}
              className={`px-3.5 py-1.5 rounded-full text-xs font-black transition-all ${
                exportFormat === "jsonl"
                  ? "bg-white text-[#F96C4F] shadow-[0_3px_8px_rgba(249,108,79,0.25),inset_0_1.5px_2px_#fff]"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              JSONL
            </button>
            <button
              type="button"
              onClick={() => setExportFormat("parquet")}
              className={`px-3.5 py-1.5 rounded-full text-xs font-black transition-all ${
                exportFormat === "parquet"
                  ? "bg-white text-[#F96C4F] shadow-[0_3px_8px_rgba(249,108,79,0.25),inset_0_1.5px_2px_#fff]"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Parquet
            </button>
          </div>

          <label className="flex items-center gap-2 text-xs font-bold text-[#14203E] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeAnswerKeyExport}
              onChange={(e) => setIncludeAnswerKeyExport(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-[#F96C4F] focus:ring-[#F96C4F] cursor-pointer"
            />
            <span title={reviewerKey ? "Reviewer credentials active" : "Requires Reviewer Key"}>
              Include Answers {includeAnswerKeyExport && !reviewerKey && "(Requires Key)"}
            </span>
          </label>

          <button
            type="button"
            onClick={handleDownload}
            disabled={isDownloading}
            className="clay-primary flex items-center gap-2 px-5 py-2.5 text-xs font-black disabled:opacity-50 cursor-pointer"
          >
            <Download className={`w-4 h-4 ${isDownloading ? "animate-bounce" : ""}`} />
            <span>{isDownloading ? "Downloading..." : `Download ${exportFormat.toUpperCase()} ZIP`}</span>
          </button>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        {/* Difficulty Filter Chips */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0 no-scrollbar">
          <button
            onClick={() => setSelectedDifficulty("all")}
            className={`px-4 py-2 rounded-2xl text-xs font-black transition-all ${
              selectedDifficulty === "all"
                ? "clay-pill-active-dark"
                : "clay-pill text-slate-700"
            }`}
          >
            All Levels ({tasks.length})
          </button>
          {[1, 2, 3, 4, 5].map((lvl) => {
            const count = tasks.filter((t) => t.difficulty === lvl).length;
            const isSelected = selectedDifficulty === lvl;
            const activeClass =
              lvl === 1 ? "clay-pill-l1" :
              lvl === 2 ? "clay-pill-l2" :
              lvl === 3 ? "clay-pill-l3" :
              lvl === 4 ? "clay-pill-l4" : "clay-pill-l5";

            return (
              <button
                key={lvl}
                onClick={() => setSelectedDifficulty(lvl)}
                className={`px-3.5 py-2 rounded-2xl text-xs font-black transition-all ${
                  isSelected ? activeClass : "clay-pill text-slate-600 hover:text-slate-900"
                }`}
              >
                L{lvl} ({count})
              </button>
            );
          })}
        </div>

        {/* Search Input */}
        <div className="relative min-w-[240px] flex-1 sm:flex-initial">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search questions or IDs..."
            className="w-full clay-input pl-10 pr-4 py-2 text-xs font-bold text-[#14203E] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#F96C4F]"
          />
        </div>
      </div>

      {/* Tasks Gallery */}
      {isLoading ? (
        <div className="p-12 text-center clay-card rounded-[28px] border-2 border-white/95">
          <div className="w-8 h-8 border-3 border-[#F96C4F] border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-sm font-extrabold text-[#14203E]">Loading benchmark visual tasks...</p>
        </div>
      ) : error ? (
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-2xl text-rose-800 text-sm font-bold shadow-sm">
          {error}
        </div>
      ) : filteredTasks.length === 0 ? (
        <div className="p-12 text-center clay-card rounded-[28px] border-2 border-white/95 text-slate-500 font-bold">
          No tasks match the selected filter criteria.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredTasks.map((task) => {
            const imgUrl = getTaskImageUrl(runId, task.task_id);
            const levelPillClass =
              task.difficulty === 1 ? "clay-pill-l1" :
              task.difficulty === 2 ? "clay-pill-l2" :
              task.difficulty === 3 ? "clay-pill-l3" :
              task.difficulty === 4 ? "clay-pill-l4" : "clay-pill-l5";

            return (
              <div
                key={task.task_id}
                className="clay-card-tile p-4.5 rounded-[28px] border-2 border-white/95 flex flex-col justify-between gap-3 group"
              >
                {/* Visual Image Recessed Well */}
                <div className="clay-image-well p-3 relative flex items-center justify-center min-h-[195px] overflow-hidden">
                  <img
                    src={imgUrl}
                    alt={task.question}
                    className="max-h-44 w-auto object-contain rounded-xl shadow-[0_4px_12px_rgba(20,40,70,0.12)] border border-white group-hover:scale-105 transition-transform duration-200"
                  />
                  <span
                    className={`absolute top-2.5 left-2.5 text-[10px] font-black uppercase tracking-wider px-2.5 py-0.5 rounded-full ${levelPillClass}`}
                  >
                    Level {task.difficulty}
                  </span>
                  <span className="absolute top-2.5 right-2.5 text-[10px] font-mono font-bold bg-white/90 backdrop-blur-xs text-slate-700 px-2 py-0.5 rounded-full shadow-[0_2px_4px_rgba(0,0,0,0.08),inset_0_1px_1.5px_#fff] border border-white">
                    Seed {task.seed}
                  </span>
                </div>

                {/* Content */}
                <div className="flex-1 flex flex-col justify-between space-y-3 pt-1">
                  <div>
                    <div className="flex items-center justify-between text-[11px] mb-1.5">
                      <span className="clay-badge-recessed px-2 py-0.5 rounded-md font-mono text-[10px] font-bold text-slate-600">
                        {task.task_id}
                      </span>
                      <span className="clay-pill px-2.5 py-0.5 text-[10px] font-black text-[#F96C4F]">
                        {task.task_type}
                      </span>
                    </div>
                    <p className="text-xs font-bold text-[#14203E] line-clamp-3 leading-relaxed min-h-[42px]">
                      {task.question}
                    </p>
                  </div>

                  <div className="pt-3 border-t border-slate-100/80 flex items-center justify-between gap-2">
                    <span className="clay-pill-validated flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-black">
                      <CheckCircle2 className="w-3.5 h-3.5 text-[#059669]" />
                      <span>Validated</span>
                    </span>

                    <button
                      onClick={() => handleInspectTask(task.task_id)}
                      className="clay-btn px-3 py-1.5 rounded-full text-xs font-black text-[#6758F3] hover:text-[#503EE0] flex items-center gap-1.5 border border-white"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      <span>Review Details</span>
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Reviewer Modal Drawer */}
      <ReviewerDrawer
        reviewData={selectedTaskReview}
        runId={runId}
        onClose={() => setSelectedTaskReview(null)}
      />
    </div>
  );
};
