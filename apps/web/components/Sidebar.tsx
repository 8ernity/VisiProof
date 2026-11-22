"use client";

import React, { useState, useEffect } from "react";
import { motion, LayoutGroup } from "framer-motion";
import {
  LayoutDashboard,
  Sparkles,
  Compass,
  Cpu,
  BarChart3,
  Settings,
  ShieldCheck,
  ShieldAlert,
  ChevronLeft,
  ChevronRight,
  Sun,
  Moon,
  X,
} from "lucide-react";

export type NavViewId = "dashboard" | "generator" | "explorer" | "evaluation" | "results" | "settings";

interface SidebarProps {
  activeView: NavViewId;
  onViewChange: (view: NavViewId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  health: "online" | "connecting" | "offline";
  runsCount: number;
  reviewerKey?: string;
  theme: "light" | "dark";
  onToggleTheme: (e?: React.MouseEvent) => void;
  onOpenKeyModal?: () => void;
}

interface NavItem {
  id: NavViewId;
  label: string;
  icon: React.ElementType;
}

// All 6 navigation destinations unified in a single continuous array
const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "generator", label: "Generate Dataset", icon: Sparkles },
  { id: "explorer", label: "Dataset Explorer", icon: Compass },
  { id: "evaluation", label: "Model Evaluation", icon: Cpu },
  { id: "results", label: "Results & Analysis", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function Sidebar({
  activeView,
  onViewChange,
  mobileOpen,
  onCloseMobile,
  health,
  runsCount,
  reviewerKey = "",
  theme,
  onToggleTheme,
  onOpenKeyModal,
}: SidebarProps) {
  // Always start collapsed by default as requested: user can slide open if they want to
  const [expanded, setExpanded] = useState<boolean>(false);
  const [hoveredItemId, setHoveredItemId] = useState<NavViewId | null>(null);

  const handleToggleExpand = () => {
    setExpanded((prev) => !prev);
    setHoveredItemId(null); // Clear any open tooltip immediately
  };

  return (
    <>
      {/* Mobile Drawer Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm lg:hidden transition-opacity"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      {/* Mobile Floating Drawer */}
      <aside
        className={`fixed top-4 bottom-4 left-4 z-50 w-64 bg-[#16161A] text-white rounded-[28px] p-5 flex flex-col justify-between shadow-2xl transition-transform duration-300 lg:hidden ${
          mobileOpen ? "translate-x-0" : "-translate-x-[120%]"
        }`}
      >
        <div>
          <div className="flex items-center justify-between pb-5 border-b border-white/10">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-2xl bg-white/10 border border-white/15 flex items-center justify-center text-white">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" className="w-5 h-5 text-white">
                  <circle cx="12" cy="12" r="7" stroke="#7C69EF" />
                  <line x1="12" y1="2" x2="12" y2="6" stroke="currentColor" />
                  <line x1="12" y1="18" x2="12" y2="22" stroke="currentColor" />
                  <line x1="2" y1="12" x2="6" y2="12" stroke="currentColor" />
                  <line x1="18" y1="12" x2="22" y2="12" stroke="currentColor" />
                  <circle cx="12" cy="12" r="2" fill="#7C69EF" />
                </svg>
              </div>
              <div>
                <div className="font-bold text-sm tracking-tight text-white flex items-center gap-1.5">
                  <span>VISIPROOF</span>
                  <span className="px-1.5 py-0.2 rounded bg-[#7C69EF] text-white text-[9px] font-mono font-bold">AI</span>
                </div>
                <div className="text-[9px] text-zinc-400 font-mono tracking-wider">METROLOGY SUITE</div>
              </div>
            </div>
            <button
              onClick={onCloseMobile}
              className="p-2 rounded-xl text-zinc-400 hover:text-white hover:bg-white/10"
              aria-label="Close menu"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <nav className="mt-5 space-y-1.5">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeView === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    onViewChange(item.id);
                    onCloseMobile();
                  }}
                  className={`w-full flex items-center gap-3 px-3.5 py-3 rounded-2xl text-xs font-semibold transition-all ${
                    isActive
                      ? "bg-white text-[#16161A] shadow-xs"
                      : "text-zinc-400 hover:text-white hover:bg-white/10"
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? "text-[#16161A]" : "text-zinc-400"}`} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Mobile Health & Theme */}
        <div className="pt-4 border-t border-white/10 flex items-center justify-between text-xs text-zinc-400">
          <div className="flex items-center gap-2">
            <span
              className={`w-2 h-2 rounded-full ${
                health === "online" ? "bg-emerald-400 animate-pulse" : health === "connecting" ? "bg-amber-400" : "bg-rose-400"
              }`}
            />
            <span>{health === "online" ? "API Live" : health}</span>
          </div>

          <button
            onClick={onToggleTheme}
            className="p-2 rounded-xl text-zinc-400 hover:text-white hover:bg-white/10 flex items-center gap-1.5"
          >
            {theme === "dark" ? <Sun className="w-4 h-4 text-amber-300" /> : <Moon className="w-4 h-4" />}
            <span className="capitalize">{theme}</span>
          </button>
        </div>
      </aside>

      {/* Desktop Detached Floating Dark Pill Rail with Smooth Edges & Sliding Expand / Collapse */}
      <aside
        className={`hidden lg:flex select-none relative z-40 shrink-0 flex-col justify-between py-5
          bg-[#16161A] dark:bg-[#13131B] text-white rounded-[26px]
          border border-white/10 dark:border-white/[0.12]
          shadow-[0_12px_32px_rgba(22,22,26,0.14)] dark:shadow-[0_16px_40px_rgba(0,0,0,0.5)]
          transition-[width] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] overflow-visible
          ${expanded ? "w-[236px] px-3.5" : "w-[72px] items-center px-0"}`}
        aria-label="Floating Navigation Rail"
      >
        {/* Sleek Floating Expand/Collapse Rail Toggle Button Anchored on the Right Edge */}
        <button
          type="button"
          onClick={handleToggleExpand}
          className="absolute -right-3.5 top-7 z-50 w-7 h-7 rounded-full
            bg-[#16161A] dark:bg-[#1C1C26] text-white
            border border-white/20 dark:border-white/25
            shadow-[0_4px_12px_rgba(0,0,0,0.3)]
            flex items-center justify-center hover:scale-110 active:scale-95
            transition-all duration-200 cursor-pointer group"
          title={expanded ? "Collapse sidebar rail (w-72px)" : "Expand sidebar rail (w-236px)"}
          aria-label={expanded ? "Collapse sidebar rail" : "Expand sidebar rail"}
        >
          <ChevronLeft
            className={`w-3.5 h-3.5 text-zinc-300 group-hover:text-white transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
              expanded ? "rotate-0" : "rotate-180"
            }`}
          />
        </button>

        {/* Top: Geometric VisiProof Lens/Prism Logo & Bold Branding */}
        <div className={`flex items-center gap-3 shrink-0 ${expanded ? "px-2 pb-2" : "justify-center"}`}>
          <button
            onClick={() => onViewChange("dashboard")}
            className="w-10 h-10 rounded-2xl bg-white/10 hover:bg-white/15 border border-white/10 flex items-center justify-center text-white transition-transform hover:scale-105 active:scale-95 shrink-0"
            title="VisiProof AI Dashboard"
            aria-label="Go to Dashboard"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" className="w-5 h-5 text-white">
              <circle cx="12" cy="12" r="7" stroke="#7C69EF" strokeWidth="2.5" />
              <line x1="12" y1="2" x2="12" y2="6" stroke="#FFFFFF" />
              <line x1="12" y1="18" x2="12" y2="22" stroke="#FFFFFF" />
              <line x1="2" y1="12" x2="6" y2="12" stroke="#FFFFFF" />
              <line x1="18" y1="12" x2="22" y2="12" stroke="#FFFFFF" />
              <circle cx="12" cy="12" r="2.5" fill="#7C69EF" />
            </svg>
          </button>

          {/* Bold, Commanding Brand Identity when Expanded */}
          <div
            className={`transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] overflow-hidden whitespace-nowrap ${
              expanded ? "opacity-100 max-w-[170px] translate-x-0" : "opacity-0 max-w-0 -translate-x-2 pointer-events-none"
            }`}
          >
            <div className="font-display font-black text-[17px] tracking-tight text-white leading-none flex items-center gap-1.5">
              <span className="tracking-wide">VISIPROOF</span>
              <span className="px-1.5 py-0.5 rounded bg-[#7C69EF] text-white text-[10px] font-mono font-black tracking-widest shadow-sm">
                AI
              </span>
            </div>
            <div className="text-[9px] font-mono font-extrabold tracking-[0.2em] text-[#9182FF] uppercase mt-1.5">
              OPTICAL METROLOGY
            </div>
            <div className="text-[8px] font-mono font-semibold tracking-wider text-zinc-400 uppercase mt-0.5">
              BENCHMARK SUITE
            </div>
          </div>
        </div>

        {/* Center: ALL 6 Views with Framer Motion Spring-Sliding Pill wrapped in LayoutGroup */}
        <LayoutGroup id="visiproof-sidebar-nav">
          <nav className="relative flex flex-col gap-1.5 my-auto w-full py-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeView === item.id;

              return (
                <div
                  key={item.id}
                  className="relative flex items-center justify-center w-full"
                  onMouseEnter={() => {
                    if (!expanded) setHoveredItemId(item.id);
                  }}
                  onMouseLeave={() => {
                    if (hoveredItemId === item.id) setHoveredItemId(null);
                  }}
                >
                  <button
                    type="button"
                    onClick={() => {
                      onViewChange(item.id);
                      setHoveredItemId(null);
                    }}
                    aria-label={item.label}
                    className={`relative isolate overflow-visible rounded-2xl flex items-center transition-colors duration-200 cursor-pointer ${
                      expanded ? "w-full h-10 px-3" : "w-10 h-10 mx-auto justify-center"
                    } ${
                      isActive ? "text-[#111116]" : "text-zinc-400 hover:text-white"
                    }`}
                  >
                    {/* Active Sliding Pill with Framer Motion Spring Layout */}
                    {isActive && (
                      <motion.div
                        layoutId="activeSidebarPill"
                        transition={{ type: "spring", stiffness: 450, damping: 35, mass: 0.8 }}
                        className="absolute inset-0 z-0 rounded-2xl bg-white shadow-xs pointer-events-none"
                      />
                    )}

                    <span
                      className={`relative z-10 flex items-center ${
                        expanded ? "gap-3" : "justify-center"
                      } ${isActive ? "text-[#111116]" : "text-zinc-400"}`}
                    >
                      <Icon
                        className={`w-4 h-4 shrink-0 transition-colors duration-200 ${
                          isActive ? "text-[#111116]" : "text-zinc-400"
                        }`}
                        stroke="currentColor"
                      />

                      {/* Smooth Text Label when Expanded */}
                      {expanded && (
                        <span
                          className={`text-xs font-semibold whitespace-nowrap overflow-hidden transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                            isActive ? "text-[#111116]" : "text-zinc-400"
                          }`}
                        >
                          {item.label}
                        </span>
                      )}
                    </span>
                  </button>

                  {/* Single Non-Stacking Hover Tooltip (rendered ONLY when collapsed) */}
                  {!expanded && hoveredItemId === item.id && (
                    <div
                      className="absolute left-[66px] px-3 py-1.5 bg-[#16161A] dark:bg-[#1E1E2A] text-white text-xs font-semibold rounded-xl whitespace-nowrap shadow-xl border border-white/10 pointer-events-none z-50 animate-fadeIn"
                      style={{ animationDuration: "120ms" }}
                    >
                      <span>{item.label}</span>
                    </div>
                  )}
                </div>
              );
            })}
          </nav>
        </LayoutGroup>

        {/* Bottom Dock: Theme Toggle + Health Dot + Reviewer Key */}
        <div className={`flex flex-col gap-2 shrink-0 ${expanded ? "w-full pt-2 border-t border-white/10" : "items-center"}`}>
          {/* Synchronized Theme Toggle Button */}
          <div className="relative flex items-center justify-center w-full">
            {expanded ? (
              <button
                type="button"
                onClick={onToggleTheme}
                className="w-full h-9 px-3 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 flex items-center justify-between text-xs font-medium text-zinc-300 hover:text-white transition cursor-pointer"
                title={`Switch to ${theme === "dark" ? "Light" : "Dark"} mode`}
              >
                <div className="flex items-center gap-2.5">
                  {theme === "dark" ? (
                    <Sun className="w-4 h-4 text-amber-300 shrink-0" />
                  ) : (
                    <Moon className="w-4 h-4 text-indigo-300 shrink-0" />
                  )}
                  <span className="capitalize">{theme === "dark" ? "Dark Theme" : "Light Theme"}</span>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white/10 text-zinc-300">
                  {theme.toUpperCase()}
                </span>
              </button>
            ) : (
              <div
                className="relative flex items-center justify-center"
                onMouseEnter={() => setHoveredItemId("theme" as any)}
                onMouseLeave={() => {
                  if (hoveredItemId === ("theme" as any)) setHoveredItemId(null);
                }}
              >
                <button
                  type="button"
                  onClick={onToggleTheme}
                  className="w-10 h-10 rounded-2xl text-zinc-400 hover:text-white hover:bg-white/10 flex items-center justify-center transition cursor-pointer"
                  title={`Switch to ${theme === "dark" ? "Light" : "Dark"} mode`}
                  aria-label="Toggle workspace theme"
                >
                  {theme === "dark" ? (
                    <Sun className="w-4 h-4 text-amber-300" />
                  ) : (
                    <Moon className="w-4 h-4 text-indigo-300" />
                  )}
                </button>

                {!expanded && hoveredItemId === ("theme" as any) && (
                  <div className="absolute left-[66px] px-3 py-1.5 bg-[#16161A] dark:bg-[#1E1E2A] text-white text-xs font-semibold rounded-xl whitespace-nowrap shadow-xl border border-white/10 pointer-events-none z-50">
                    <span>Theme: {theme === "dark" ? "Switch to Light" : "Switch to Dark"}</span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Reviewer Key Lock / Unlock Status */}
          {onOpenKeyModal && (
            <div className="relative flex items-center justify-center w-full">
              {expanded ? (
                <button
                  type="button"
                  onClick={onOpenKeyModal}
                  className="w-full h-9 px-3 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 flex items-center justify-between text-xs font-medium text-zinc-300 hover:text-white transition cursor-pointer"
                >
                  <div className="flex items-center gap-2.5">
                    {reviewerKey ? (
                      <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
                    ) : (
                      <ShieldAlert className="w-4 h-4 text-zinc-400 shrink-0" />
                    )}
                    <span>Reviewer Key</span>
                  </div>
                  <span
                    className={`text-[9px] font-mono px-2 py-0.5 rounded font-bold ${
                      reviewerKey ? "bg-emerald-500/20 text-emerald-300" : "bg-white/10 text-zinc-400"
                    }`}
                  >
                    {reviewerKey ? "ACTIVE" : "LOCKED"}
                  </span>
                </button>
              ) : (
                <div
                  className="relative flex items-center justify-center"
                  onMouseEnter={() => setHoveredItemId("reviewer_key" as any)}
                  onMouseLeave={() => {
                    if (hoveredItemId === ("reviewer_key" as any)) setHoveredItemId(null);
                  }}
                >
                  <button
                    type="button"
                    onClick={onOpenKeyModal}
                    className={`w-10 h-10 rounded-2xl flex items-center justify-center transition cursor-pointer ${
                      reviewerKey
                        ? "text-emerald-400 bg-emerald-500/10 hover:bg-emerald-500/20"
                        : "text-zinc-400 hover:text-white hover:bg-white/10"
                    }`}
                    aria-label="Reviewer Key Lock"
                  >
                    {reviewerKey ? (
                      <ShieldCheck className="w-4 h-4 text-emerald-400" />
                    ) : (
                      <ShieldAlert className="w-4 h-4 text-zinc-400" />
                    )}
                  </button>

                  {!expanded && hoveredItemId === ("reviewer_key" as any) && (
                    <div className="absolute left-[66px] px-3 py-1.5 bg-[#16161A] dark:bg-[#1E1E2A] text-white text-xs font-semibold rounded-xl whitespace-nowrap shadow-xl border border-white/10 pointer-events-none z-50">
                      <span>{reviewerKey ? "Reviewer Key: Unlocked" : "Reviewer Key: Locked"}</span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Backend Status Indicator */}
          <div className="relative flex items-center justify-center w-full">
            {expanded ? (
              <div className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/10 flex items-center justify-between text-xs text-zinc-300">
                <div className="flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      health === "online"
                        ? "bg-emerald-400 animate-pulse"
                        : health === "connecting"
                        ? "bg-amber-400"
                        : "bg-rose-400"
                    }`}
                  />
                  <span>API :8000</span>
                </div>
                <span className="font-mono text-[10px] text-zinc-400">{runsCount} runs</span>
              </div>
            ) : (
              <div
                className="relative flex items-center justify-center"
                onMouseEnter={() => setHoveredItemId("api_health" as any)}
                onMouseLeave={() => {
                  if (hoveredItemId === ("api_health" as any)) setHoveredItemId(null);
                }}
              >
                <div className="w-10 h-10 rounded-2xl flex items-center justify-center bg-white/5 hover:bg-white/10 cursor-pointer">
                  <span
                    className={`w-2.5 h-2.5 rounded-full ${
                      health === "online"
                        ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)] animate-pulse"
                        : health === "connecting"
                        ? "bg-amber-400"
                        : "bg-rose-400"
                    }`}
                  />
                </div>

                {!expanded && hoveredItemId === ("api_health" as any) && (
                  <div className="absolute left-[66px] px-3 py-1.5 bg-[#16161A] dark:bg-[#1E1E2A] text-white text-xs font-semibold rounded-xl whitespace-nowrap shadow-xl border border-white/10 pointer-events-none z-50 flex items-center gap-2">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        health === "online" ? "bg-emerald-400" : health === "connecting" ? "bg-amber-400" : "bg-rose-400"
                      }`}
                    />
                    <span>API {health === "online" ? "Online (:8000)" : health} ({runsCount} runs)</span>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
