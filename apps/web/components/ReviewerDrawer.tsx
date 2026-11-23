"use client";

import React, { useEffect, useState, useRef } from "react";
import {
  X,
  ShieldCheck,
  ShieldAlert,
  KeyRound,
  Eye,
  Sliders,
  CheckCircle2,
  XCircle,
  Layers,
  Lock,
  Unlock,
  AlertTriangle,
  Copy,
  Check,
  Maximize2,
} from "lucide-react";
import {
  TaskRecord,
  TaskReviewData,
  fetchPublicTaskDetails,
  fetchTaskReview,
  getTaskImageUrl,
  getTaskMaskUrl,
} from "../lib/api";

interface ReviewerDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  runId: string;
  task: TaskRecord | null;
  reviewerKey: string;
  onUpdateReviewerKey: (key: string) => void;
}

interface DefectInstance {
  instance_id?: string;
  class?: string;
  bbox_xywh: [number, number, number, number];
  area_px?: number;
  quadrant?: string;
}

export default function ReviewerDrawer({
  isOpen,
  onClose,
  runId,
  task,
  reviewerKey,
  onUpdateReviewerKey,
}: ReviewerDrawerProps) {
  const [reviewData, setReviewData] = useState<TaskReviewData | null>(null);
  const [loading, setLoading] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const [localKeyInput, setLocalKeyInput] = useState("");
  const [showInlineKeyForm, setShowInlineKeyForm] = useState(false);

  const [showBBoxes, setShowBBoxes] = useState(true);
  const [showMask, setShowMask] = useState(false);
  const [maskOpacity, setMaskOpacity] = useState(0.5);
  const [maskBlobUrl, setMaskBlobUrl] = useState<string | null>(null);
  const [maskLoading, setMaskLoading] = useState(false);
  const [maskAvailable, setMaskAvailable] = useState<boolean | null>(null);

  const [imageDims, setImageDims] = useState<{ width: number; height: number }>({ width: 512, height: 512 });
  const [imageLoaded, setImageLoaded] = useState(false);
  const [imageError, setImageError] = useState(false);

  const [copiedAnswer, setCopiedAnswer] = useState(false);
  const authenticatedKey = useRef("");
  const isAuthorized = Boolean(reviewerKey && authenticatedKey.current === reviewerKey &&
    reviewData?.task.task_id === task?.task_id && reviewData?.task.run_id === runId && reviewData?.reviewer_answer_key);

  // Keyboard shortcut: Escape to close
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    if (isOpen) {
      document.body.style.overflow = "hidden";
      window.addEventListener("keydown", handleKeyDown);
    }
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen, onClose]);

  // Load task review data when task or reviewerKey changes
  useEffect(() => {
    if (!isOpen || !task || !runId) return;

    let isMounted = true;
    authenticatedKey.current = "";
    setReviewData(null);
    setLoading(true);
    setAuthError(null);
    setImageError(false);
    setImageLoaded(false);

    const load = async () => {
      if (reviewerKey) {
        try {
          const privateData = await fetchTaskReview(runId, task.task_id, reviewerKey);
          if (!isMounted) return;
          authenticatedKey.current = reviewerKey;
          setReviewData(privateData);
          return;
        } catch (err: any) {
          if (!isMounted) return;
          authenticatedKey.current = "";
          setAuthError(err.message || "Reviewer authorization failed.");
        }
      }
      try {
        const publicData = await fetchPublicTaskDetails(runId, task.task_id);
        if (isMounted) setReviewData(publicData);
      } catch {
        if (isMounted && !reviewerKey) setAuthError("Task information is unavailable. Private answers and masks require reviewer authorization.");
      }
    };
    load().finally(() => { if (isMounted) setLoading(false); });

    return () => {
      isMounted = false;
    };
  }, [isOpen, task, runId, reviewerKey]);

  // Load Mask binary blob
  useEffect(() => {
    setMaskBlobUrl(null);
    setMaskAvailable(null);
    if (!isOpen || !task || !runId || !isAuthorized || !showMask) {
      setMaskLoading(false);
      return;
    }

    let isMounted = true;
    let objectUrl: string | null = null;
    setMaskLoading(true);

    const maskUrl = getTaskMaskUrl(runId, task.task_id);
    fetch(maskUrl, {
      headers: { "X-Reviewer-Key": reviewerKey },
    })
      .then(async (res) => {
        if (!isMounted) return;
        if (!res.ok) {
          setMaskAvailable(false);
          setShowMask(false);
          return;
        }
        const blob = await res.blob();
        if (!isMounted) return;
        objectUrl = URL.createObjectURL(blob);
        setMaskBlobUrl(objectUrl);
        setMaskAvailable(true);
      })
      .catch(() => {
        if (isMounted) {
          setMaskAvailable(false);
          setShowMask(false);
        }
      })
      .finally(() => {
        if (isMounted) setMaskLoading(false);
      });

    return () => {
      isMounted = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [isOpen, task, runId, reviewerKey, isAuthorized, showMask]);

  const handleInlineKeySubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (localKeyInput.trim()) {
      onUpdateReviewerKey(localKeyInput.trim());
      setShowInlineKeyForm(false);
    }
  };

  const handleCopyAnswer = (answer: string) => {
    navigator.clipboard.writeText(answer);
    setCopiedAnswer(true);
    setTimeout(() => setCopiedAnswer(false), 1800);
  };

  if (!isOpen || !task) return null;

  const imageUrl = getTaskImageUrl(runId, task.task_id);
  const rawInstances: any[] = !isAuthorized ? [] :
    (reviewData?.scene_annotation?.instances as any[]) ||
    (reviewData?.reviewer_answer_key?.oracle_inputs?.instances as any[]) ||
    [];
  const instances: DefectInstance[] = rawInstances.filter((item: any) => item && Array.isArray(item.bbox_xywh));

  return (
    <div className="fixed inset-0 z-50 overflow-hidden flex justify-end">
      {/* Frosted Dark Backdrop */}
      <div
        className="fixed inset-0 bg-black/40 dark:bg-black/70 backdrop-blur-sm transition-opacity duration-200"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Smooth Slide-over Sheet (rounded-l-xl shadow-2xl) */}
      <div className="relative w-full max-w-2xl bg-white dark:bg-[#14141C] border-l border-black/[0.05] dark:border-white/[0.08] rounded-l-xl shadow-2xl flex flex-col h-full z-10 overflow-hidden animate-slideLeft">
        {/* Drawer Header */}
        <div className="h-16 px-6 bg-white dark:bg-[#14141C] border-b border-black/[0.05] dark:border-white/[0.08] flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-lg bg-[#F0EDFF] dark:bg-[#201D38] text-[#7C69EF] dark:text-[#9B8CFF] flex items-center justify-center shrink-0">
              <Eye className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-[#16161A] dark:text-zinc-100 truncate">
                  Visual Inspection Stage
                </h3>
                <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded-md bg-[#ECE9FF] dark:bg-[#252140] text-[#7C69EF] dark:text-[#9B8CFF]">
                  L{task.difficulty}
                </span>
              </div>
              <p className="font-mono text-[11px] text-[#6E6E7A] dark:text-[#A1A1B3] truncate">
                #{task.task_id}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span
              className={`font-mono text-[10px] font-bold px-2.5 py-1 rounded-md border ${
                isAuthorized
                  ? "bg-[#ECFDF5] dark:bg-emerald-950/60 text-[#065F46] dark:text-emerald-300 border-[#A7F3D0] dark:border-emerald-800"
                  : "bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300 border-zinc-200 dark:border-zinc-700"
              }`}
            >
              {isAuthorized ? "AUTHENTICATED" : "PUBLIC MODE"}
            </span>

            <button
              onClick={onClose}
              className="w-8 h-8 rounded-lg bg-[#F4F4F9] dark:bg-[#1E1E2A] text-zinc-500 hover:text-black dark:hover:text-white flex items-center justify-center transition"
              aria-label="Close reviewer drawer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Scrollable Inspection Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5 no-scrollbar">
          {/* Question Callout */}
          <div className="bento-inner p-4 space-y-1">
            <span className="text-[10px] font-mono font-bold tracking-wider uppercase text-[#7C69EF] dark:text-[#9B8CFF] block">
              Cognitive Inspection Prompt
            </span>
            <p className="text-sm font-semibold text-[#16161A] dark:text-zinc-100 leading-relaxed">
              {task.question}
            </p>
            {reviewData && <p className="text-xs mt-2">Validation: {reviewData.validation?.accepted ? "accepted" : "rejected"}
              {!reviewData.validation?.accepted && ` · ${reviewData.validation?.rejection_codes?.join(", ") || "Independent validation did not pass"}`}
            </p>}
          </div>

          {/* Top Sleek Dark-Framed Inspection Stage */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-[#16161A] dark:text-zinc-100">
                Challenge Viewport
              </span>

              {/* Viewport Overlay Controls */}
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowBBoxes(!showBBoxes)}
                  className={`px-3 py-1 rounded-md text-xs font-semibold transition ${
                    showBBoxes
                      ? "bg-[#16161A] dark:bg-white text-white dark:text-[#16161A]"
                      : "bg-[#F4F4F9] dark:bg-[#1C1C26] text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-700"
                  }`}
                >
                  B-Boxes ({instances.length})
                </button>

                {isAuthorized && (
                  <button
                    type="button"
                    onClick={() => setShowMask(!showMask)}
                    className={`px-3 py-1 rounded-md text-xs font-semibold transition ${
                      showMask
                        ? "bg-[#7C69EF] text-white"
                        : "bg-[#F4F4F9] dark:bg-[#1C1C26] text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-700"
                    }`}
                  >
                    Binary Mask
                  </button>
                )}
              </div>
            </div>

            {/* Viewport Frame */}
            <div className="bento-stage min-h-[300px] flex items-center justify-center p-4">
              {imageError ? (
                <div className="text-center text-zinc-400 font-mono text-xs space-y-2">
                  <AlertTriangle className="w-6 h-6 text-amber-400 mx-auto" />
                  <p>Image not found or rendering unavailable.</p>
                </div>
              ) : (
                <div className="inline-block max-w-full bg-white dark:bg-[#F8F9FC] p-2 rounded-xl shadow-md">
                <div data-testid="reviewer-specimen" className="relative inline-block align-top max-w-full">
                  <img
                    data-testid="reviewer-challenge-image"
                    src={imageUrl}
                    alt={task.task_id}
                    onLoad={(e) => {
                      const img = e.currentTarget;
                      setImageDims({
                        width: img.naturalWidth || 512,
                        height: img.naturalHeight || 512,
                      });
                      setImageLoaded(true);
                    }}
                    onError={() => setImageError(true)}
                    className="max-h-[360px] max-w-full h-auto w-auto object-contain block rounded-lg select-none"
                  />

                  {/* SVG Bounding Boxes Overlay */}
                  {imageLoaded && showBBoxes && instances.length > 0 && (
                    <svg
                      data-testid="reviewer-box-overlay"
                      viewBox={`0 0 ${imageDims.width} ${imageDims.height}`}
                      className="absolute inset-0 w-full h-full pointer-events-none"
                    >
                      {instances.map((inst, idx) => {
                        const [x, y, w, h] = inst.bbox_xywh;
                        return (
                          <g key={inst.instance_id || idx}>
                            <rect
                              x={x}
                              y={y}
                              width={w}
                              height={h}
                              fill="none"
                              stroke="#7C69EF"
                              strokeWidth={Math.max(2, imageDims.width / 220)}
                              strokeDasharray="4 2"
                            />
                            <rect
                              x={x}
                              y={Math.max(0, y - 18)}
                              width={Math.max(64, (inst.class || "defect").length * 8)}
                              height="18"
                              fill="#7C69EF"
                              rx="3"
                            />
                            <text
                              x={x + 4}
                              y={Math.max(12, y - 5)}
                              fill="#FFFFFF"
                              fontSize="11"
                              fontFamily="monospace"
                              fontWeight="bold"
                            >
                              {inst.class || `DEFECT_${idx + 1}`}
                            </text>
                          </g>
                        );
                      })}
                    </svg>
                  )}

                  {/* Mask Layer */}
                  {isAuthorized && imageLoaded && showMask && maskBlobUrl && (
                    <img
                      data-testid="reviewer-mask-overlay"
                      src={maskBlobUrl}
                      alt="Segmentation mask"
                      className="absolute inset-0 w-full h-full object-contain pointer-events-none mix-blend-screen"
                      style={{ opacity: maskOpacity }}
                    />
                  )}
                </div>
                </div>
              )}
            </div>

            {/* Opacity Slider for Mask */}
            {showMask && (
              <div className="flex items-center justify-between text-xs text-[#6E6E7A] px-2 pt-1">
                <span>Mask Opacity: {Math.round(maskOpacity * 100)}%</span>
                <input
                  type="range"
                  min="0.1"
                  max="1.0"
                  step="0.05"
                  value={maskOpacity}
                  onChange={(e) => setMaskOpacity(Number(e.target.value))}
                  className="w-32 accent-[#7C69EF]"
                />
              </div>
            )}
          </div>

          {/* Clean Soft-Lavender Reviewer Verification Card */}
          {!isAuthorized && (
            <div className="bento-card p-4 space-y-3 bg-[#F5F3FF] dark:bg-[#1A1829] border border-[#DDD6FE]/60 dark:border-[#7C69EF]/20">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Lock className="w-4 h-4 text-[#7C69EF] dark:text-[#9B8CFF]" />
                  <span className="text-xs font-bold text-[#16161A] dark:text-zinc-100">
                    Ground-Truth Reference Answer Locked
                  </span>
                </div>
                <span className="text-[10px] font-mono text-[#7C69EF] dark:text-[#9B8CFF] bg-[#ECE9FF] dark:bg-[#252140] px-2 py-0.5 rounded-md font-bold">
                  PROTECTED
                </span>
              </div>
              <p className="text-xs text-[#6E6E7A] dark:text-[#A1A1B3] leading-relaxed">
                Reference answers and oracle derivation inputs are restricted to human evaluators to prevent dataset contamination.
              </p>

              {showInlineKeyForm ? (
                <form onSubmit={handleInlineKeySubmit} className="flex gap-2 pt-1">
                  <input
                    type="password"
                    placeholder="Enter reviewer secret key..."
                    value={localKeyInput}
                    onChange={(e) => setLocalKeyInput(e.target.value)}
                    className="bento-input flex-1 px-3 py-1.5 text-xs font-mono"
                    autoFocus
                  />
                  <button
                    type="submit"
                    className="btn-pill-dark text-xs py-1.5 px-4"
                  >
                    Unlock
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowInlineKeyForm(false)}
                    className="btn-pill-light text-xs py-1.5 px-3"
                  >
                    Cancel
                  </button>
                </form>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowInlineKeyForm(true)}
                  className="btn-pill-light text-xs py-2 w-full flex items-center justify-center gap-1.5"
                >
                  <KeyRound className="w-3.5 h-3.5 text-[#7C69EF] dark:text-[#9B8CFF]" />
                  <span>Authenticate with Reviewer Key</span>
                </button>
              )}

              {authError && (
                <p className="text-[11px] text-rose-600 dark:text-rose-400 font-medium">
                  {authError}
                </p>
              )}
            </div>
          )}

          {/* Authenticated Oracle Answer Key Display (High-Contrast #16161A Rounded Card) */}
          {isAuthorized && reviewData?.reviewer_answer_key && (
            <div className="space-y-4">
              <div className="bg-[#16161A] dark:bg-[#0E0E14] text-white rounded-lg p-5 space-y-3 shadow-xl border border-white/10">
                <div className="flex items-center justify-between border-b border-white/10 pb-2.5">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-emerald-400" />
                    <span className="text-xs font-bold tracking-tight text-white">
                      Verified Oracle Ground Truth
                    </span>
                  </div>
                  <button
                    onClick={() => handleCopyAnswer(String(reviewData.reviewer_answer_key?.reference_answer))}
                    className="flex items-center gap-1 text-[11px] font-mono text-zinc-400 hover:text-white transition"
                  >
                    {copiedAnswer ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                    <span>{copiedAnswer ? "Copied" : "Copy"}</span>
                  </button>
                </div>

                <div>
                  <div className="text-[10px] font-mono text-zinc-400 uppercase tracking-wider">
                    Expected Canonical Value
                  </div>
                  <div className="text-2xl font-bold font-mono text-emerald-400 mt-1 select-all">
                    {String(reviewData.reviewer_answer_key.reference_answer)}
                  </div>
                </div>

                {(reviewData.reviewer_answer_key as any).acceptable_alternatives &&
                  (reviewData.reviewer_answer_key as any).acceptable_alternatives.length > 0 && (
                    <div className="pt-2 border-t border-white/10 text-xs">
                      <span className="text-zinc-400 text-[10px] block">Acceptable Alternatives:</span>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {((reviewData.reviewer_answer_key as any).acceptable_alternatives as string[]).map((alt, i) => (
                          <span key={i} className="px-2 py-0.5 rounded-md bg-white/10 font-mono text-[11px] text-zinc-200">
                            {alt}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
              </div>

              {/* Diagnostic Validation Checks Ledger */}
              {reviewData.validation?.checks && reviewData.validation.checks.length > 0 && (
                <div className="bento-inner p-4 space-y-3">
                  <div className="flex items-center justify-between text-xs font-bold text-[#16161A] dark:text-zinc-100">
                    <span>Contract Verification Checks</span>
                    <span className="text-emerald-600 dark:text-emerald-400 font-mono text-[10px]">{reviewData.validation.checks.filter(check => check.passed).length}/{reviewData.validation.checks.length} PASS</span>
                  </div>
                  <div className="space-y-1.5">
                    {reviewData.validation.checks.map((chk, i) => (
                      <div key={i} className="flex items-center justify-between text-xs py-1 border-b border-zinc-100 dark:border-zinc-800 last:border-0">
                        <div className="flex items-center gap-2">
                          <CheckCircle2 className={`w-3.5 h-3.5 ${chk.passed ? "text-emerald-500" : "text-rose-500"}`} />
                          <span className="text-zinc-700 dark:text-zinc-300 font-medium">{chk.name}</span>
                        </div>
                        <span className="font-mono text-[11px] text-zinc-500 dark:text-zinc-400">{chk.passed ? "PASS" : "FAIL"}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
