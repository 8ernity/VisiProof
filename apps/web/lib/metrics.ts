import type { EvaluationSummary, RunSummary } from "./api";

export function difficultyMetrics(breakdown: EvaluationSummary["difficulty_breakdown"] = {}) {
  return [1, 2, 3, 4, 5].map(level => {
    const row = breakdown[`Level ${level}`];
    const total = row?.total ?? 0;
    const correct = row?.correct ?? 0;
    const failed = row?.failed ?? 0;
    const scored = Math.max(0, total - failed);
    const accuracy = scored > 0 && correct <= scored ? correct / scored : null;
    return { level, total, correct, failed, scored, accuracy };
  });
}

export function acceptedDifficultyCounts(runs: RunSummary[]) {
  if (runs.some(run => !run.difficulty_distribution)) return null;
  const counts: Record<number, number> = { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0 };
  for (const run of runs) {
    for (const level of [1, 2, 3, 4, 5]) counts[level] += run.difficulty_distribution?.[String(level)]?.accepted ?? 0;
  }
  return counts;
}

export function evaluationMode(evaluation: EvaluationSummary): "SIMULATED" | "LIVE" | "UNVERIFIED" {
  if (evaluation.is_mock === true || evaluation.provider_id === "mock" || evaluation.model_id === "mock_vision_v1") return "SIMULATED";
  if (evaluation.is_mock === false && evaluation.evaluation_mode === "live" &&
      ["openrouter", "openai", "groq", "gemini"].includes(evaluation.provider_id ?? "") && evaluation.successful_requests > 0) return "LIVE";
  return "UNVERIFIED";
}

export function liveEvaluations(evaluations: EvaluationSummary[]) {
  return evaluations.filter(evaluation => evaluationMode(evaluation) === "LIVE" &&
    (!evaluation.checkpoint_version || ["completed", "partial"].includes(evaluation.status)));
}
