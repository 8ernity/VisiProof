"use client";

import React, { useState } from "react";
import { RunSummary } from "../lib/api";

interface DashboardViewProps {
  onNavigate: (tab: string) => void;
  runs: RunSummary[];
  onOpenReviewer: () => void;
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  onNavigate,
  runs,
  onOpenReviewer,
}) => {
  const [notificationOpen, setNotificationOpen] = useState(false);

  // Compute dynamic stats if runs exist, otherwise fall back to prompt figures
  const totalDatasets = runs.length > 0 ? runs.length : 12;
  const totalTasks =
    runs.length > 0
      ? runs.reduce((acc, r) => acc + (r.total_generated || 0), 0)
      : 6480;
  const validatedTasks =
    runs.length > 0
      ? runs.reduce((acc, r) => acc + (r.total_accepted || 0), 0)
      : 6302;
  const validatedPercent =
    totalTasks > 0
      ? ((validatedTasks / totalTasks) * 100).toFixed(1)
      : "97.3";

  return (
    <div className="flex flex-col gap-gutter-lg w-full pb-gutter-xl">
      {/* Page Header */}
      <header className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-gutter-md">
        <div>
          <h1
            className="font-headline text-headline-lg text-light-on-surface"
            data-component-id="typography-display"
            data-component-type="typography"
            data-component-variant="display"
            data-design-text-token="headline-lg"
          >
            Dashboard
          </h1>
          <p
            className="font-body text-body-md text-light-on-surface-variant mt-gutter-xs"
            data-component-id="typography-body"
            data-component-type="typography"
            data-component-variant="body"
            data-design-text-token="body-md"
          >
            End-to-end platform for generating, validating, and benchmarking visual reasoning tasks on manufacturing defects.
          </p>
        </div>
        <div className="flex items-center gap-gutter-sm shrink-0">
          {/* Notifications Button */}
          <div className="relative">
            <button
              aria-label="Notifications"
              type="button"
              onClick={() => setNotificationOpen(!notificationOpen)}
              className="inline-flex items-center justify-center w-10 h-10 rounded-md bg-light-surface hover:bg-light-surface-container-low text-light-on-surface border border-light-outline-variant shadow-sm transition-colors duration-state-change ease-state-change focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-violet"
              data-component-id="button-icon"
              data-component-type="button"
              data-component-variant="icon"
            >
              <span aria-hidden="true" className="material-symbols-outlined text-[20px]">
                notifications
              </span>
            </button>
            {notificationOpen && (
              <div className="absolute right-0 mt-2 w-72 bg-light-surface border border-light-outline-variant rounded-lg p-3 shadow-lg z-30">
                <p className="text-xs font-headline font-semibold text-light-on-surface">System Status</p>
                <p className="text-xs text-light-on-surface-variant mt-1">All verification services and generation pipelines operational.</p>
              </div>
            )}
          </div>

          {/* User Profile Pill */}
          <div
            onClick={onOpenReviewer}
            role="button"
            tabIndex={0}
            className="inline-flex items-center gap-gutter-sm bg-light-surface border border-light-outline-variant rounded-full pl-1.5 pr-3 py-1.5 shadow-sm cursor-pointer hover:bg-light-surface-container-low transition-colors"
          >
            <span className="w-8 h-8 rounded-full bg-brand-violet text-light-on-primary flex items-center justify-center shrink-0">
              <span
                aria-hidden="true"
                className="material-symbols-outlined text-[18px]"
                style={{ fontVariationSettings: "'FILL' 1" }}
              >
                person
              </span>
            </span>
            <div className="flex flex-col items-start text-left">
              <span
                className="font-label text-label-md text-light-on-surface leading-tight"
                data-design-text-token="label-md"
              >
                Reviewer
              </span>
              <span
                className="font-body text-label-sm text-light-on-surface-variant leading-tight"
                data-design-text-token="label-sm"
              >
                Admin
              </span>
            </div>
            <button
              aria-label="Account menu"
              className="inline-flex items-center justify-center text-light-on-surface-variant hover:text-light-on-surface ml-gutter-xs rounded-full focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-violet"
              type="button"
            >
              <span aria-hidden="true" className="material-symbols-outlined text-[18px]">
                expand_more
              </span>
            </button>
          </div>
        </div>
      </header>

      {/* Hero Banner */}
      <section className="relative overflow-hidden rounded-lg bg-hero-bg text-light-on-primary shadow-sm min-h-[220px]">
        {/* Background Laser Inspection Image */}
        <img
          alt="Automated laser inspection platform scanning a metallic surface crack"
          className="absolute inset-0 w-full h-full object-cover object-right pointer-events-none"
          src="/hero-laser-inspection.png"
        />
        {/* Gradient Overlay */}
        <div className="absolute inset-0 bg-gradient-to-r from-hero-bg via-hero-bg/90 to-transparent"></div>
        <div className="relative z-10 p-gutter-lg lg:p-gutter-xl max-w-xl flex flex-col gap-gutter-md">
          <div className="flex items-center gap-gutter-sm">
            <svg aria-hidden="true" fill="none" height="32" viewBox="0 0 32 32" width="32">
              <path d="M16 3L28 9.5L16 16L4 9.5L16 3Z" fill="#A78BFA"></path>
              <path d="M4 15.5L16 22L28 15.5" stroke="#7C3AED" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3"></path>
              <path d="M4 21.5L16 28L28 21.5" stroke="#6D3BF5" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3"></path>
            </svg>
            <h2 className="font-headline text-headline-md text-light-on-primary" data-design-text-token="headline-md">
              VisiProof AI
            </h2>
          </div>
          <p className="font-headline text-title-lg text-light-on-primary text-balance" data-design-text-token="title-lg">
            Benchmark Vision-Language Models on Realistic Manufacturing Defects
          </p>
          <ul className="flex flex-col gap-gutter-xs">
            <li className="flex items-center gap-gutter-sm">
              <span aria-hidden="true" className="material-symbols-outlined text-[18px] text-status-success shrink-0">
                check
              </span>
              <span className="font-body text-body-md text-sidebar-text" data-design-text-token="body-md">
                Generate synthetic defect datasets
              </span>
            </li>
            <li className="flex items-center gap-gutter-sm">
              <span aria-hidden="true" className="material-symbols-outlined text-[18px] text-status-success shrink-0">
                check
              </span>
              <span className="font-body text-body-md text-sidebar-text" data-design-text-token="body-md">
                Create verifiable visual reasoning questions
              </span>
            </li>
            <li className="flex items-center gap-gutter-sm">
              <span aria-hidden="true" className="material-symbols-outlined text-[18px] text-status-success shrink-0">
                check
              </span>
              <span className="font-body text-body-md text-sidebar-text" data-design-text-token="body-md">
                Evaluate and compare multimodal AI models
              </span>
            </li>
          </ul>
          <div className="flex flex-wrap items-center gap-gutter-md pt-gutter-xs">
            {/* Generate Dataset Button */}
            <button
              onClick={() => onNavigate("generator")}
              className="inline-flex items-center justify-center gap-gutter-sm px-5 py-2.5 rounded bg-brand-violet hover:bg-brand-violet-hover text-light-on-primary transition-colors duration-state-change ease-state-change shadow-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-violet cursor-pointer"
              data-component-id="button-primary"
              data-component-type="button"
              data-component-variant="primary"
              type="button"
            >
              <span className="font-label text-label-lg" data-design-text-token="label-lg">
                Generate Dataset
              </span>
            </button>
            {/* Run Evaluation Button */}
            <button
              onClick={() => onNavigate("evaluator")}
              className="inline-flex items-center justify-center gap-gutter-sm px-5 py-2.5 rounded bg-hero-bg/70 hover:bg-sidebar-card text-light-on-primary border border-sidebar-muted/50 transition-colors duration-state-change ease-state-change focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-violet cursor-pointer"
              data-component-id="button-secondary"
              data-component-type="button"
              data-component-variant="secondary"
              type="button"
            >
              <span className="font-label text-label-lg" data-design-text-token="label-lg">
                Run Evaluation
              </span>
            </button>
          </div>
        </div>
      </section>

      {/* KPI Metric Cards Row */}
      <section aria-label="Key metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md items-stretch">
        {/* KPI 1: Datasets */}
        <article
          onClick={() => onNavigate("explorer")}
          className="bg-light-surface border border-light-outline-variant rounded-md p-gutter-md shadow-sm flex items-center gap-gutter-md h-full cursor-pointer hover:border-brand-violet transition-colors"
          data-component-id="card-interactive"
          data-component-type="card"
          data-component-variant="elevated"
        >
          <div className="w-11 h-11 rounded bg-icon-lavender-bg text-brand-violet flex items-center justify-center shrink-0">
            <span aria-hidden="true" className="material-symbols-outlined text-[22px]">
              database
            </span>
          </div>
          <div>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums" data-design-text-token="headline-md">
              {totalDatasets}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant" data-design-text-token="body-sm">
              Datasets
            </p>
          </div>
        </article>

        {/* KPI 2: Total Tasks */}
        <article
          onClick={() => onNavigate("explorer")}
          className="bg-light-surface border border-light-outline-variant rounded-md p-gutter-md shadow-sm flex items-center gap-gutter-md h-full cursor-pointer hover:border-brand-violet transition-colors"
          data-component-id="card-interactive"
          data-component-type="card"
          data-component-variant="elevated"
        >
          <div className="w-11 h-11 rounded bg-icon-lavender-bg text-brand-violet flex items-center justify-center shrink-0">
            <span aria-hidden="true" className="material-symbols-outlined text-[22px]">
              layers
            </span>
          </div>
          <div>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums" data-design-text-token="headline-md">
              {totalTasks.toLocaleString()}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant" data-design-text-token="body-sm">
              Total Tasks
            </p>
          </div>
        </article>

        {/* KPI 3: Validated */}
        <article
          onClick={() => onNavigate("explorer")}
          className="bg-light-surface border border-light-outline-variant rounded-md p-gutter-md shadow-sm flex items-center gap-gutter-md h-full cursor-pointer hover:border-status-success transition-colors"
          data-component-id="card-interactive"
          data-component-type="card"
          data-component-variant="elevated"
        >
          <div className="w-11 h-11 rounded bg-status-success-bg text-status-success flex items-center justify-center shrink-0">
            <span aria-hidden="true" className="material-symbols-outlined text-[22px]">
              check_circle
            </span>
          </div>
          <div>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums" data-design-text-token="headline-md">
              {validatedTasks.toLocaleString()}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums" data-design-text-token="body-sm">
              Validated ({validatedPercent}%)
            </p>
          </div>
        </article>

        {/* KPI 4: Models Evaluated */}
        <article
          onClick={() => onNavigate("results")}
          className="bg-light-surface border border-light-outline-variant rounded-md p-gutter-md shadow-sm flex items-center gap-gutter-md h-full cursor-pointer hover:border-brand-violet transition-colors"
          data-component-id="card-interactive"
          data-component-type="card"
          data-component-variant="elevated"
        >
          <div className="w-11 h-11 rounded bg-icon-lavender-bg text-brand-violet flex items-center justify-center shrink-0">
            <span aria-hidden="true" className="material-symbols-outlined text-[22px]">
              analytics
            </span>
          </div>
          <div>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums" data-design-text-token="headline-md">
              4
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant" data-design-text-token="body-sm">
              Models Evaluated
            </p>
          </div>
        </article>
      </section>

      {/* Bottom Analytical Charts Row */}
      <section aria-label="Analytics overview" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
        {/* Left Card: Task Distribution */}
        <article
          className="lg:col-span-6 bg-light-surface border border-light-outline-variant rounded-lg p-gutter-lg shadow-sm flex flex-col justify-between gap-gutter-md h-full"
          data-component-id="card-elevated"
          data-component-type="card"
          data-component-variant="elevated"
        >
          <header>
            <h2 className="font-headline text-headline-sm text-light-on-surface" data-design-text-token="headline-sm">
              Task Distribution
            </h2>
          </header>
          <div className="flex flex-col sm:flex-row items-center gap-gutter-lg my-auto">
            {/* Donut Chart */}
            <div className="relative w-44 h-44 shrink-0 flex items-center justify-center">
              <svg
                aria-label="Task Distribution donut chart totaling 6,480 tasks"
                className="w-full h-full -rotate-90"
                role="img"
                viewBox="0 0 160 160"
              >
                {/* Circumference = 2 * pi * 60 = 376.99 */}
                {/* Identification: 20.0% = 75.40 */}
                <circle
                  cx="80"
                  cy="80"
                  fill="none"
                  r="60"
                  stroke="#7C3AED"
                  strokeDasharray="75.40 376.99"
                  strokeDashoffset="0"
                  strokeWidth="24"
                ></circle>
                {/* Counting: 20.2% = 76.15 */}
                <circle
                  cx="80"
                  cy="80"
                  fill="none"
                  r="60"
                  stroke="#2589FF"
                  strokeDasharray="76.15 376.99"
                  strokeDashoffset="-75.40"
                  strokeWidth="24"
                ></circle>
                {/* Spatial Reasoning: 20.1% = 75.77 */}
                <circle
                  cx="80"
                  cy="80"
                  fill="none"
                  r="60"
                  stroke="#2CD4BF"
                  strokeDasharray="75.77 376.99"
                  strokeDashoffset="-151.55"
                  strokeWidth="24"
                ></circle>
                {/* Comparison: 20.0% = 75.40 */}
                <circle
                  cx="80"
                  cy="80"
                  fill="none"
                  r="60"
                  stroke="#F97316"
                  strokeDasharray="75.40 376.99"
                  strokeDashoffset="-227.32"
                  strokeWidth="24"
                ></circle>
                {/* Region Understanding: 19.7% = 74.27 */}
                <circle
                  cx="80"
                  cy="80"
                  fill="none"
                  r="60"
                  stroke="#EC4899"
                  strokeDasharray="74.27 376.99"
                  strokeDashoffset="-302.72"
                  strokeWidth="24"
                ></circle>
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
                <span
                  className="font-headline text-headline-md text-light-on-surface tabular-nums leading-tight"
                  data-design-text-token="headline-md"
                >
                  {totalTasks.toLocaleString()}
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant" data-design-text-token="body-sm">
                  Tasks
                </span>
              </div>
            </div>

            {/* Legend */}
            <ul className="flex-1 w-full flex flex-col gap-gutter-sm">
              <li className="flex items-center justify-between gap-gutter-md">
                <span className="flex items-center gap-gutter-sm">
                  <span className="w-2.5 h-2.5 rounded-full bg-chart-purple shrink-0"></span>
                  <span className="font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                    Identification
                  </span>
                </span>
                <span className="font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                  20.0%
                </span>
              </li>
              <li className="flex items-center justify-between gap-gutter-md">
                <span className="flex items-center gap-gutter-sm">
                  <span className="w-2.5 h-2.5 rounded-full bg-chart-blue shrink-0"></span>
                  <span className="font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                    Counting
                  </span>
                </span>
                <span className="font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                  20.2%
                </span>
              </li>
              <li className="flex items-center justify-between gap-gutter-md">
                <span className="flex items-center gap-gutter-sm">
                  <span className="w-2.5 h-2.5 rounded-full bg-chart-teal shrink-0"></span>
                  <span className="font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                    Spatial Reasoning
                  </span>
                </span>
                <span className="font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                  20.1%
                </span>
              </li>
              <li className="flex items-center justify-between gap-gutter-md">
                <span className="flex items-center gap-gutter-sm">
                  <span className="w-2.5 h-2.5 rounded-full bg-chart-orange shrink-0"></span>
                  <span className="font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                    Comparison
                  </span>
                </span>
                <span className="font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                  20.0%
                </span>
              </li>
              <li className="flex items-center justify-between gap-gutter-md">
                <span className="flex items-center gap-gutter-sm">
                  <span className="w-2.5 h-2.5 rounded-full bg-chart-pink shrink-0"></span>
                  <span className="font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                    Region Understanding
                  </span>
                </span>
                <span className="font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                  19.7%
                </span>
              </li>
            </ul>
          </div>
        </article>

        {/* Right Card: Model Performance */}
        <article
          className="lg:col-span-6 bg-light-surface border border-light-outline-variant rounded-lg p-gutter-lg shadow-sm flex flex-col justify-between gap-gutter-md h-full"
          data-component-id="card-elevated"
          data-component-type="card"
          data-component-variant="elevated"
        >
          <header>
            <h2 className="font-headline text-headline-sm text-light-on-surface" data-design-text-token="headline-sm">
              Model Performance <span className="font-body text-body-md text-light-on-surface-variant font-normal">(Overall Accuracy)</span>
            </h2>
          </header>
          <ul className="flex-1 flex flex-col justify-center gap-gutter-md">
            <li className="grid grid-cols-12 items-center gap-gutter-sm">
              <span className="col-span-4 font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                GPT-4o
              </span>
              <div className="col-span-6 h-3.5 rounded-full bg-light-surface-container-high overflow-hidden">
                <div className="h-full rounded-full bg-brand-violet" style={{ width: "92.4%" }}></div>
              </div>
              <span className="col-span-2 text-right font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                92.4%
              </span>
            </li>
            <li className="grid grid-cols-12 items-center gap-gutter-sm">
              <span className="col-span-4 font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                Claude 3.5 Sonnet
              </span>
              <div className="col-span-6 h-3.5 rounded-full bg-light-surface-container-high overflow-hidden">
                <div className="h-full rounded-full bg-chart-blue" style={{ width: "90.1%" }}></div>
              </div>
              <span className="col-span-2 text-right font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                90.1%
              </span>
            </li>
            <li className="grid grid-cols-12 items-center gap-gutter-sm">
              <span className="col-span-4 font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                Gemini 1.5 Pro
              </span>
              <div className="col-span-6 h-3.5 rounded-full bg-light-surface-container-high overflow-hidden">
                <div className="h-full rounded-full bg-chart-teal" style={{ width: "87.6%" }}></div>
              </div>
              <span className="col-span-2 text-right font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                87.6%
              </span>
            </li>
            <li className="grid grid-cols-12 items-center gap-gutter-sm">
              <span className="col-span-4 font-body text-body-md text-light-on-surface" data-design-text-token="body-md">
                Llama 3.2 Vision
              </span>
              <div className="col-span-6 h-3.5 rounded-full bg-light-surface-container-high overflow-hidden">
                <div className="h-full rounded-full bg-chart-slate" style={{ width: "82.3%" }}></div>
              </div>
              <span className="col-span-2 text-right font-label text-label-md text-light-on-surface tabular-nums" data-design-text-token="label-md">
                82.3%
              </span>
            </li>
          </ul>
        </article>
      </section>
    </div>
  );
};
