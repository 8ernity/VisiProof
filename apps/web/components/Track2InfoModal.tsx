"use client";

import React from "react";
import { X, ShieldAlert, Award, FileText, CheckCircle2, Layers } from "lucide-react";

interface Track2InfoModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const Track2InfoModal: React.FC<Track2InfoModalProps> = ({ isOpen, onClose }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4 overflow-y-auto">
      <div className="w-full max-w-3xl clay-card rounded-[32px] border-2 border-white/95 shadow-2xl overflow-hidden my-8">
        {/* Header */}
        <div className="px-6 py-4.5 bg-gradient-to-r from-[#14203E] via-[#233560] to-[#14203E] text-white flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <Award className="w-6 h-6 text-[#F96C4F]" />
            <div>
              <h2 className="text-base font-black tracking-tight">Innodata Hackathon Track 2 Specification</h2>
              <p className="text-xs text-indigo-200">VisiProof AI — Manufacturing Surface Quality Inspection</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-white/10 hover:bg-white/20 text-white flex items-center justify-center cursor-pointer transition-all"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 md:p-8 space-y-6 text-xs text-slate-700 leading-relaxed max-h-[75vh] overflow-y-auto no-scrollbar">
          {/* Section 1: Problem Statement Alignment */}
          <div>
            <h3 className="text-sm font-black text-[#14203E] mb-2 flex items-center space-x-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#F96C4F]" />
              <span>1. Track 2 Problem Statement &amp; Mission</span>
            </h3>
            <p className="text-slate-600 font-medium leading-relaxed">
              Frontier multimodal AI vision models frequently suffer from spatial illusions, missed hairline fractures, and hallucinated defect boundaries while scoring near 100% on standard natural image benchmarks. <strong>VisiProof AI</strong> automates the programmatic synthesis of verifiable visual reasoning benchmarks for manufacturing quality inspection, combining physical procedural material synthesis, mathematical ground truth, and independent computer vision validation.
            </p>
          </div>

          {/* Section 2: Selected High-Stakes Domain */}
          <div className="clay-card-tile p-5 rounded-2xl border-2 border-white/95 space-y-2.5">
            <h4 className="font-black text-[#14203E] text-xs flex items-center space-x-2">
              <ShieldAlert className="w-4 h-4 text-[#F96C4F]" />
              <span>Selected Application Domain: Mission-Critical Manufacturing Quality Inspection</span>
            </h4>
            <p className="text-slate-600 font-medium">
              We focus on <strong>metallic and ceramic surface quality control</strong> across precision manufacturing (aerospace turbine blades, automotive stampings, ceramic thermal tiles, and galvanized sheet steel).
            </p>
            <div className="mt-2 pt-2 border-t border-slate-100">
              <strong className="text-[#14203E] font-black block mb-1">Catastrophic Cost of Visual AI Failures:</strong>
              <ul className="list-disc pl-4 space-y-1 text-slate-600 font-medium">
                <li>
                  <strong>Missed Fatigue Fractures:</strong> A hairline surface crack overlooked by an automated vision gate on an aircraft engine disc leads to uncontained catastrophic turbine failure at flight altitude.
                </li>
                <li>
                  <strong>False Defect Classification:</strong> Misclassifying harmless visual surface stains or coolant residue as structural 3D dents causes hundreds of thousands of dollars in unwarranted scrapping of good production batches.
                </li>
                <li>
                  <strong>Subtle Porosity Clusters:</strong> Inability to resolve high-density micro-pitting weakens mechanical load-bearing thresholds below safety compliance limits.
                </li>
              </ul>
            </div>
          </div>

          {/* Section 3: Three-Repository Integration Architecture */}
          <div>
            <h3 className="text-sm font-black text-[#14203E] mb-2 flex items-center space-x-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#6758F3]" />
              <span>2. Three Pinned Upstream Repositories Integrated</span>
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5 mt-2">
              <div className="p-4 clay-card-tile rounded-2xl border-2 border-white/95">
                <span className="font-black text-[#14203E] block font-mono text-[11px]">AutoDefect-CV (`98c5d6d`)</span>
                <span className="text-[10px] text-[#6758F3] font-bold block mb-1">MIT License</span>
                <p className="text-[11px] text-slate-500 font-medium">
                  Surface defect taxonomy: scratches, cracks, pitting/porosity, stains, and defect-free control substrates.
                </p>
              </div>

              <div className="p-4 clay-card-tile rounded-2xl border-2 border-white/95">
                <span className="font-black text-[#14203E] block font-mono text-[11px]">IndustrialDefectLib (`f2111a5`)</span>
                <span className="text-[10px] text-emerald-600 font-bold block mb-1">Academic Research</span>
                <p className="text-[11px] text-slate-500 font-medium">
                  Industrial texture blending, structural anomaly synthesis, controlled local contrast &amp; illumination variation.
                </p>
              </div>

              <div className="p-4 clay-card-tile rounded-2xl border-2 border-white/95">
                <span className="font-black text-[#14203E] block font-mono text-[11px]">MMAD (`49db95b`)</span>
                <span className="text-[10px] text-blue-600 font-bold block mb-1">MIT License</span>
                <p className="text-[11px] text-slate-500 font-medium">
                  Multi-modal anomaly evaluation, fine-grained inspection questions, strict failure mode diagnosis.
                </p>
              </div>
            </div>
          </div>

          {/* Section 4: Mandatory Security Safeguards */}
          <div>
            <h3 className="text-sm font-black text-[#14203E] mb-2 flex items-center space-x-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#059669]" />
              <span>3. Mandatory Security Safeguards Enforced</span>
            </h3>
            <ul className="grid grid-cols-1 md:grid-cols-2 gap-3 text-slate-600">
              <li className="p-3 clay-card-tile rounded-2xl border-2 border-white/95 flex items-start space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
                <span className="font-medium">
                  <strong className="text-[#14203E]">Anti-Contamination Separation:</strong> <code>tasks.jsonl</code> is physically decoupled from restricted <code>answer_key.jsonl</code>. Model request prompts NEVER see oracle data.
                </span>
              </li>
              <li className="p-3 clay-card-tile rounded-2xl border-2 border-white/95 flex items-start space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
                <span className="font-medium">
                  <strong className="text-[#14203E]">Code Execution Blocked:</strong> Host subprocess execution of untrusted LLM-generated Python is completely disabled. Only safe static templates run.
                </span>
              </li>
              <li className="p-3 clay-card-tile rounded-2xl border-2 border-white/95 flex items-start space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
                <span className="font-medium">
                  <strong className="text-[#14203E]">Server-Side Secret Isolation:</strong> Model API keys are held strictly in memory server-side; zero secrets in client bundles or logs.
                </span>
              </li>
              <li className="p-3 clay-card-tile rounded-2xl border-2 border-white/95 flex items-start space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
                <span className="font-medium">
                  <strong className="text-[#14203E]">Path-Traversal Hardening:</strong> Canonicalized path verification prevents directory traversal on image serving and dataset exports (Zip-Slip protected).
                </span>
              </li>
            </ul>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 bg-white/60 border-t border-slate-100 flex justify-end">
          <button
            onClick={onClose}
            className="clay-primary px-6 py-2.5 text-xs font-black cursor-pointer"
          >
            Acknowledge &amp; Close
          </button>
        </div>
      </div>
    </div>
  );
};
