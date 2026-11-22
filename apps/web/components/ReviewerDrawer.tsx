"use client";

import React, { useState } from "react";
import { X, CheckCircle2, XCircle, ShieldAlert, Eye, Cpu, Key, Layers, Image as ImageIcon } from "lucide-react";
import { TaskReviewData, getTaskImageUrl, getTaskMaskUrl, getTaskInstancesUrl } from "../lib/api";

interface ReviewerDrawerProps {
  reviewData: TaskReviewData | null;
  runId: string;
  onClose: () => void;
}

export const ReviewerDrawer: React.FC<ReviewerDrawerProps> = ({ reviewData, runId, onClose }) => {
  const [activeView, setActiveView] = useState<"image" | "mask" | "instances">("image");

  if (!reviewData) return null;

  const { task, validation, reviewer_answer_key, scene_annotation, has_mask } = reviewData;
  const imageUrl = getTaskImageUrl(runId, task.task_id);
  const maskUrl = getTaskMaskUrl(runId, task.task_id);
  const instancesUrl = getTaskInstancesUrl(runId, task.task_id);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-end bg-slate-900/40 backdrop-blur-xs transition-opacity">
      <div className="w-full max-w-2xl h-full clay-card rounded-l-[36px] shadow-2xl flex flex-col border-l-4 border-white/95 overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4.5 border-b border-slate-100/80 flex items-center justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono font-black text-[#14203E] text-sm clay-badge-recessed px-3 py-0.5 rounded-full">{task.task_id}</span>
              <span className="text-[10px] font-black uppercase tracking-wider clay-pill text-[#6758F3] px-2.5 py-0.5">
                {task.family}
              </span>
              <span className="text-[10px] font-black uppercase tracking-wider clay-pill-l3 px-2.5 py-0.5 rounded-full">
                Level {task.difficulty}
              </span>
            </div>
            <p className="text-xs font-bold text-slate-500 mt-1">VisiProof AI Authorized Human Reviewer &amp; Audit Inspector</p>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-white shadow-[0_2px_6px_rgba(0,0,0,0.1),inset_0_1px_2px_#fff] border border-white flex items-center justify-center text-slate-500 hover:text-slate-800 cursor-pointer transition-transform hover:scale-110 active:scale-95"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto no-scrollbar p-6 space-y-6">
          {/* Visual Image Render with View Toggles */}
          <div>
            <div className="flex justify-between items-center mb-2.5">
              <div className="clay-badge-recessed p-1 rounded-full flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => setActiveView("image")}
                  className={`flex items-center gap-1 px-3 py-1 rounded-full text-xs font-black transition-all ${
                    activeView === "image"
                      ? "bg-white text-[#F96C4F] shadow-[0_2px_6px_rgba(249,108,79,0.25),inset_0_1.5px_2px_#fff]"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <ImageIcon className="w-3.5 h-3.5" />
                  <span>Challenge Image</span>
                </button>
                {has_mask && (
                  <>
                    <button
                      type="button"
                      onClick={() => setActiveView("mask")}
                      className={`flex items-center gap-1 px-3 py-1 rounded-full text-xs font-black transition-all ${
                        activeView === "mask"
                          ? "bg-white text-[#F96C4F] shadow-[0_2px_6px_rgba(249,108,79,0.25),inset_0_1.5px_2px_#fff]"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      <Layers className="w-3.5 h-3.5" />
                      <span>Binary Mask</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setActiveView("instances")}
                      className={`flex items-center gap-1 px-3 py-1 rounded-full text-xs font-black transition-all ${
                        activeView === "instances"
                          ? "bg-white text-[#F96C4F] shadow-[0_2px_6px_rgba(249,108,79,0.25),inset_0_1.5px_2px_#fff]"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      <Cpu className="w-3.5 h-3.5" />
                      <span>Instance Mask</span>
                    </button>
                  </>
                )}
              </div>
              <span className="text-[11px] font-mono font-bold text-slate-400">
                SHA-256: {task.image_sha256.slice(0, 14)}...
              </span>
            </div>

            <div className="rounded-2xl border-2 border-white/80 overflow-hidden bg-slate-950 flex items-center justify-center p-3.5 min-h-[260px] shadow-[inset_0_4px_8px_rgba(0,0,0,0.5),0_4px_12px_rgba(0,0,0,0.1)]">
              {activeView === "image" && (
                <img
                  src={imageUrl}
                  alt={task.question}
                  className="max-h-72 object-contain rounded-xl shadow-md"
                />
              )}
              {activeView === "mask" && (
                <img
                  src={maskUrl}
                  alt="Restricted Binary Mask"
                  className="max-h-72 object-contain rounded-xl shadow-md border border-slate-700"
                />
              )}
              {activeView === "instances" && (
                <img
                  src={instancesUrl}
                  alt="Restricted Instance Segmentation Mask"
                  className="max-h-72 object-contain rounded-xl shadow-md border border-slate-700"
                />
              )}
            </div>
          </div>

          {/* Question Prompt */}
          <div className="clay-card-tile p-5 rounded-[22px] border-2 border-white/95">
            <span className="text-[10px] font-black uppercase tracking-wider text-[#F96C4F] block mb-1">
              Task Question Prompt (Sent to Vision Models)
            </span>
            <p className="text-sm font-bold text-[#14203E] leading-relaxed">{task.question}</p>
            <div className="mt-2.5 flex items-center space-x-2 text-xs font-bold text-slate-500">
              <span>Expected Answer Type:</span>
              <span className="font-mono text-[#6758F3] clay-badge-recessed px-2 py-0.5 rounded-full">{task.answer_type}</span>
            </div>
          </div>

          {/* Scene Annotations Table if available */}
          {scene_annotation && (
            <div className="clay-card-tile p-5 rounded-[22px] border-2 border-white/95 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-black uppercase tracking-wider text-[#14203E]">
                  Ground-Truth Scene Annotations
                </span>
                <span className="text-xs clay-badge-recessed text-slate-700 px-2.5 py-0.5 rounded-full font-mono font-bold">
                  Substrate: {scene_annotation.surface}
                </span>
              </div>
              <div className="text-xs font-bold text-slate-600 flex items-center gap-2">
                <span>Defect Count: <strong className="text-[#14203E]">{scene_annotation.defect_count}</strong></span>
                <span>•</span>
                <span>Classes: {scene_annotation.defect_classes.join(", ")}</span>
              </div>

              {scene_annotation.instances && scene_annotation.instances.length > 0 && (
                <div className="overflow-x-auto rounded-xl border border-white/80 shadow-inner">
                  <table className="w-full text-[11px] text-left bg-white/70">
                    <thead className="bg-[#EDF3FA] text-slate-700 font-black border-b border-slate-200">
                      <tr>
                        <th className="p-2">ID</th>
                        <th className="p-2">Class</th>
                        <th className="p-2">Bbox [x,y,w,h]</th>
                        <th className="p-2">Area</th>
                        <th className="p-2">Quadrant</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 font-mono">
                      {scene_annotation.instances.map((inst, idx) => (
                        <tr key={idx} className="hover:bg-white">
                          <td className="p-2 font-black text-[#6758F3]">{inst.instance_id}</td>
                          <td className="p-2">
                            <span className="px-1.5 py-0.5 rounded-full bg-slate-100 text-slate-800 text-[10px] font-bold">
                              {inst.class}
                            </span>
                          </td>
                          <td className="p-2">[{inst.bbox_xywh.join(", ")}]</td>
                          <td className="p-2">{inst.area_px} px</td>
                          <td className="p-2">{inst.quadrant}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* PRIVILEGED ORACLE KEY BANNER */}
          {reviewer_answer_key ? (
            <div className="clay-card-amber p-5 rounded-[22px] border-2 border-[#FCA223] space-y-3">
              <div className="flex items-center space-x-2 text-amber-900">
                <ShieldAlert className="w-5 h-5 text-[#AF6803] flex-shrink-0" />
                <span className="text-xs font-black uppercase tracking-wider">
                  Privileged Reference Ground Truth (Anti-Contamination Protected)
                </span>
              </div>
              <p className="text-xs font-semibold text-amber-800">
                This oracle ground-truth is stored in restricted server storage (<code>answer_key.jsonl</code>) and is <strong>NEVER</strong> transmitted in prompts to evaluated frontier models.
              </p>

              <div className="bg-white/90 p-4 rounded-xl border border-amber-200/80 space-y-2 shadow-xs">
                <div className="flex items-baseline justify-between">
                  <span className="text-xs font-bold text-slate-500">Verified Reference Answer:</span>
                  <span className="clay-primary text-sm font-black font-mono px-3.5 py-1">
                    {reviewer_answer_key.reference_answer}
                  </span>
                </div>
                <div className="text-xs font-bold text-slate-600 flex justify-between pt-2 border-t border-slate-100">
                  <span>Derivation Method:</span>
                  <span className="font-mono text-slate-700">{reviewer_answer_key.reference_method}</span>
                </div>
                {Object.keys(reviewer_answer_key.oracle_inputs || {}).length > 0 && (
                  <div className="text-xs font-bold text-slate-600 pt-1">
                    <span className="text-slate-500 block mb-1">Scene Calculations:</span>
                    <pre className="text-[11px] bg-slate-50 p-2.5 rounded-lg border border-slate-200 font-mono overflow-x-auto text-slate-700">
                      {JSON.stringify(reviewer_answer_key.oracle_inputs, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="clay-badge-recessed p-5 rounded-[22px] border border-white/80 space-y-1">
              <div className="flex items-center space-x-2 text-[#14203E]">
                <ShieldAlert className="w-4 h-4 text-slate-500" />
                <span className="text-xs font-black uppercase tracking-wider">Public Dataset View</span>
              </div>
              <p className="text-xs font-semibold text-slate-500 mt-1">
                Privileged reference answer keys and derivation oracles are withheld to prevent contamination. Configure your Reviewer Auth Key in the top navigation to inspect ground-truth records.
              </p>
            </div>
          )}

          {/* Independent Validation Report */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-black uppercase tracking-wider text-slate-500">
                Independent Multi-Check Validation Suite
              </span>
              <span
                className={`text-xs font-black px-3 py-1 rounded-full ${
                  validation.accepted
                    ? "clay-pill-validated"
                    : "clay-pill-l5"
                }`}
              >
                {validation.accepted ? "VERIFIED ACCEPTED" : "REJECTED"}
              </span>
            </div>

            <div className="space-y-2">
              {validation.checks.map((check, idx) => (
                <div
                  key={idx}
                  className="p-3.5 clay-card-tile rounded-xl border border-white/95 flex items-start space-x-3 text-xs"
                >
                  {check.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-[#059669] flex-shrink-0 mt-0.5" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
                  )}
                  <div className="flex-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-[#14203E] font-mono">{check.name}</span>
                      <span className={check.passed ? "text-[#059669] font-black" : "text-rose-600 font-black"}>
                        {check.passed ? "PASSED" : "FAILED"}
                      </span>
                    </div>
                    <p className="text-slate-500 font-medium text-[11px] mt-0.5">{check.details}</p>
                  </div>
                </div>
              ))}
            </div>

            <div className="text-[11px] font-mono font-bold text-slate-400 text-right">
              Validator Engine: {validation.validator_version}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-100 flex justify-end">
          <button
            onClick={onClose}
            className="clay-primary px-5 py-2 text-xs font-black"
          >
            Close Inspector
          </button>
        </div>
      </div>
    </div>
  );
};
