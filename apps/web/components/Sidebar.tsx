"use client";

import React from "react";

interface SidebarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
  onOpenSpecs: () => void;
  onOpenReviewer: () => void;
  reviewerKey?: string;
  isMobileOpen?: boolean;
  setIsMobileOpen?: (open: boolean) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  setActiveTab,
  onOpenSpecs,
  onOpenReviewer,
  reviewerKey,
  isMobileOpen,
  setIsMobileOpen,
}) => {
  const handleNavClick = (id: string) => {
    if (id === "review") {
      onOpenReviewer();
      return;
    }
    if (id === "settings") {
      onOpenReviewer();
      return;
    }
    setActiveTab(id);
    if (setIsMobileOpen) {
      setIsMobileOpen(false);
    }
  };

  const navLinks = [
    { id: "dashboard", label: "Dashboard", icon: "home" },
    { id: "generator", label: "Generate Dataset", icon: "database" },
    { id: "explorer", label: "Dataset Explorer", icon: "grid_view" },
    { id: "review", label: "Review & Verify", icon: "check_box", badge: reviewerKey ? "Auth" : undefined },
    { id: "evaluator", label: "Model Evaluation", icon: "bar_chart" },
    { id: "results", label: "Results & Analysis", icon: "analytics" },
    { id: "settings", label: "Settings", icon: "settings" },
  ];

  return (
    <aside
      id="sidebar-nav"
      className={`${
        isMobileOpen ? "flex" : "hidden"
      } lg:flex lg:w-[240px] lg:shrink-0 h-full flex-col justify-between bg-gradient-to-b from-sidebar-bg via-sidebar-bg to-sidebar-bg-deep px-gutter-md py-gutter-lg select-none fixed lg:static inset-y-0 left-0 z-50 transition-all overflow-hidden`}
    >
      <div className="flex flex-col gap-gutter-lg">
        {/* Brand Header */}
        <div
          onClick={() => handleNavClick("dashboard")}
          className="flex items-center gap-gutter-sm px-gutter-sm cursor-pointer group"
        >
          <svg width="30" height="30" viewBox="0 0 32 32" fill="none" aria-hidden="true" className="group-hover:scale-105 transition-transform">
            <path d="M16 3L28 9.5L16 16L4 9.5L16 3Z" fill="#A78BFA"></path>
            <path d="M4 15.5L16 22L28 15.5" stroke="#7C3AED" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"></path>
            <path d="M4 21.5L16 28L28 21.5" stroke="#6D3BF5" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"></path>
          </svg>
          <span className="font-headline text-headline-sm text-light-on-primary tracking-tight">
            VisiProof AI
          </span>
        </div>

        {/* Navigation Links */}
        <nav aria-label="Main navigation" className="flex flex-col gap-gutter-xs">
          {navLinks.map((link) => {
            const isActive = activeTab === link.id;

            return (
              <button
                key={link.id}
                type="button"
                onClick={() => handleNavClick(link.id)}
                className={`flex items-center justify-between px-gutter-md py-2.5 rounded-md transition-colors duration-state-change ease-state-change text-left ${
                  isActive
                    ? "bg-brand-violet text-light-on-primary shadow-sm"
                    : "text-sidebar-text hover:bg-sidebar-card/70"
                }`}
              >
                <div className="flex items-center gap-gutter-md">
                  <span
                    className={`material-symbols-outlined text-[20px] ${
                      isActive ? "text-light-on-primary" : "text-sidebar-muted"
                    }`}
                    aria-hidden="true"
                  >
                    {link.icon}
                  </span>
                  <span className={isActive ? "font-label text-label-lg" : "font-body text-body-md"}>
                    {link.label}
                  </span>
                </div>
                {link.badge && (
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                    {link.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom Sidebar Feature Card */}
      <div className="mt-gutter-lg bg-sidebar-card/90 border border-sidebar-border rounded-lg p-gutter-md flex flex-col gap-gutter-sm overflow-hidden">
        <p className="font-headline text-title-md text-light-on-primary text-balance leading-snug">
          Visual Task Factory for Manufacturing AI
        </p>
        <div className="flex justify-center pt-gutter-xs" aria-hidden="true">
          <svg width="160" height="72" viewBox="0 0 160 72" fill="none">
            {/* Smokestacks & plumes */}
            <path d="M112 10C114 4 120 2 124 6C127 2 133 4 133 9" stroke="#7C3AED" strokeWidth="2" strokeLinecap="round" opacity="0.55"></path>
            <path d="M90 14C92 9 97 8 100 11" stroke="#A78BFA" strokeWidth="2" strokeLinecap="round" opacity="0.45"></path>
            {/* Chimneys */}
            <rect x="86" y="18" width="9" height="22" rx="1.5" fill="#6D3BF5"></rect>
            <rect x="108" y="12" width="10" height="28" rx="1.5" fill="#7C3AED"></rect>
            <rect x="126" y="20" width="8" height="20" rx="1.5" fill="#5B2CE0"></rect>
            {/* Factory roof sawtooth & body */}
            <path d="M24 44L44 32V44L64 32V44L84 32V44H138V68H24V44Z" fill="#4C28A8"></path>
            <rect x="24" y="44" width="114" height="24" rx="2" fill="#5E35C6"></rect>
            {/* Lit factory windows */}
            <rect x="34" y="51" width="9" height="7" rx="1" fill="#C4B5FD"></rect>
            <rect x="49" y="51" width="9" height="7" rx="1" fill="#C4B5FD"></rect>
            <rect x="64" y="51" width="9" height="7" rx="1" fill="#A78BFA"></rect>
            <rect x="88" y="51" width="11" height="17" rx="1.5" fill="#382873"></rect>
            <rect x="106" y="51" width="9" height="7" rx="1" fill="#C4B5FD"></rect>
            <rect x="121" y="51" width="9" height="7" rx="1" fill="#A78BFA"></rect>
            {/* Ground line */}
            <line x1="10" y1="68" x2="150" y2="68" stroke="#7C3AED" strokeWidth="2" strokeLinecap="round" opacity="0.6"></line>
          </svg>
        </div>
      </div>
    </aside>
  );
};
