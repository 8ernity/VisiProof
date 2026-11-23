/**
 * API Client for Visual Task Factory Web Interface.
 */

const API_BASE = ""; // Uses Next.js rewrite or direct path

export interface FamilyMetadata {
  id: string;
  name: string;
  description: string;
  source_repository: string;
  source_commit: string;
  supported_task_types: string[];
  supported_difficulty_levels: number[];
  cognitive_operations: string[];
  evidence_types: string[];
  validator_types: string[];
}

export interface DefectOptions {
  surface?: string;
  classes?: string[];
  min_instances?: number;
  max_instances?: number;
  resolution?: [number, number];
  lighting?: string;
  noise?: string;
}

export interface GenerationSpec {
  family: string;
  task_types: string[];
  difficulty_levels: number[];
  count: number;
  seed: number;
  output_format: "jsonl" | "parquet";
  defect_options?: DefectOptions;
}

export interface GenerationRunResult {
  run_id: string;
  status: string;
  manifest: {
    pipeline_version: string;
    total_generated: number;
    total_accepted: number;
    total_rejected: number;
    config: GenerationSpec;
  };
}

export interface EvaluationRunResult {
  evaluation_id: string;
  status: string;
  summary: Pick<EvaluationSummary, "run_id" | "model_id" | "successful_requests" | "failed_requests" | "correct_count" | "accuracy">;
}

async function requestError(response: Response, fallback: string): Promise<string> {
  const body = await response.json().catch(() => null);
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail)) {
    return body.detail.map((item: { loc?: unknown[]; msg?: string }) =>
      `${item.loc?.filter(part => part !== "body").join(".") || "Request"}: ${item.msg || "Invalid value"}`
    ).join("; ");
  }
  return fallback;
}

export interface RunSummary {
  run_id: string;
  status: string;
  pipeline_version: string;
  family: string;
  config: Record<string, any>;
  total_generated: number;
  total_accepted: number;
  total_rejected: number;
  difficulty_distribution?: Record<string, { generated: number; accepted: number; rejected: number }>;
  artifacts: Record<string, string>;
  created_at: string;
}

export interface TaskRecord {
  schema_version: string;
  task_id: string;
  run_id: string;
  family: string;
  task_type: string;
  difficulty: number;
  seed: number;
  image_path: string;
  image_sha256: string;
  question: string;
  answer_type: string;
  evidence_refs: string[];
  validation_status: "accepted" | "rejected";
}

export interface ValidationCheck {
  name: string;
  passed: boolean;
  details: string;
}

export interface TaskReviewData {
  task: TaskRecord;
  validation: {
    task_id: string;
    accepted: boolean;
    checks: ValidationCheck[];
    rejection_codes: string[];
    validator_version: string;
  };
  reviewer_answer_key: {
    task_id: string;
    reference_answer: string;
    answer_type: string;
    scoring_rule: Record<string, any>;
    oracle_inputs: Record<string, any>;
    reference_method: string;
  } | null;
  scene_annotation?: {
    image_id: string;
    surface: string;
    defect_count: number;
    defect_classes: string[];
    instances: Array<{
      instance_id: string;
      class: string;
      bbox_xywh: [number, number, number, number];
      centroid_xy: [number, number];
      area_px: number;
      quadrant: string;
    }>;
  } | null;
  has_mask?: boolean;
}

export function getTaskMaskUrl(runId: string, taskId: string): string {
  return `/api/v1/runs/${runId}/review/${taskId}/mask`;
}

export function getTaskInstancesUrl(runId: string, taskId: string): string {
  return `/api/v1/runs/${runId}/review/${taskId}/instances`;
}

export interface EvaluationSummary {
  evaluation_id: string;
  run_id: string;
  model_id: string;
  status: string;
  total_tasks: number;
  evaluated_tasks: number;
  successful_requests: number;
  failed_requests: number;
  correct_count: number;
  accuracy: number | null;
  is_mock?: boolean | null;
  provider_id?: string;
  evaluation_mode?: "simulated" | "live" | "unverified";
  difficulty_breakdown: Record<string, { total: number; correct: number; failed: number; accuracy: number | null }>;
  task_type_breakdown: Record<string, { total: number; correct: number; failed: number; accuracy: number | null }>;
  created_at: string;
  predictions?: Array<{
    task_id: string;
    model_id: string;
    response_text: string;
    parsed_answer: string | null;
    status: string;
    latency_ms: number;
    tokens?: number;
    correct: boolean | null;
    error_message?: string;
  }>;
}

export async function fetchHealth() {
  const res = await fetch("/health");
  if (!res.ok) throw new Error("Health check failed");
  return res.json();
}

export async function fetchFamilies(): Promise<FamilyMetadata[]> {
  const res = await fetch("/api/v1/families");
  if (!res.ok) throw new Error("Failed to load task families");
  return res.json();
}

export async function createGenerationRun(spec: GenerationSpec): Promise<GenerationRunResult> {
  const res = await fetch("/api/v1/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  if (!res.ok) {
    throw new Error(await requestError(res, "Failed to generate run"));
  }
  return res.json();
}

export const createRun = createGenerationRun;

export async function fetchRuns(): Promise<RunSummary[]> {
  const res = await fetch("/api/v1/runs");
  if (!res.ok) throw new Error("Failed to list runs");
  return res.json();
}

export async function fetchRunDetails(runId: string): Promise<RunSummary> {
  const res = await fetch(`/api/v1/runs/${runId}`);
  if (!res.ok) throw new Error("Failed to fetch run details");
  return res.json();
}

export async function fetchRunTasks(runId: string, limit = 50, offset = 0, acceptedOnly = false): Promise<TaskRecord[]> {
  const boundedLimit = Math.min(Math.max(1, limit), 100);
  const res = await fetch(`/api/v1/runs/${runId}/tasks?limit=${boundedLimit}&offset=${offset}&accepted_only=${acceptedOnly}`);
  if (!res.ok) {
    let detailMsg = "Failed to fetch tasks";
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        detailMsg = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      detailMsg = res.statusText || detailMsg;
    }
    throw new Error(`HTTP ${res.status}: ${detailMsg}`);
  }
  const data = await res.json();
  if (Array.isArray(data)) return data;
  if (data && Array.isArray((data as any).tasks)) return (data as any).tasks;
  if (data && Array.isArray((data as any).items)) return (data as any).items;
  return [];
}

export async function fetchTaskReview(runId: string, taskId: string, reviewerKey?: string): Promise<TaskReviewData> {
  const headers: Record<string, string> = {};
  if (reviewerKey) {
    headers["X-Reviewer-Key"] = reviewerKey;
  }
  const res = await fetch(`/api/v1/runs/${runId}/tasks/${taskId}`, { headers });
  if (!res.ok) {
    if (res.status === 401 || res.status === 403) {
      throw new Error(`Reviewer authorization required (HTTP ${res.status}). Provide a valid Reviewer Key.`);
    }
    throw new Error("Failed to fetch task review data");
  }
  return res.json();
}

export const fetchReviewerTaskDetails = fetchTaskReview;

export async function fetchPublicTaskDetails(runId: string, taskId: string): Promise<TaskReviewData> {
  const res = await fetch(`/api/v1/runs/${runId}/tasks/${taskId}/public`);
  if (!res.ok) throw new Error("Failed to fetch public task details");
  return res.json();
}

export function getTaskImageUrl(runId: string, taskId: string): string {
  return `/api/v1/runs/${runId}/images/${taskId}`;
}

export async function downloadDatasetExport(
  runId: string,
  includeAnswerKey = false,
  format: "jsonl" | "parquet" = "jsonl",
  reviewerKey?: string,
): Promise<void> {
  const headers: Record<string, string> = {};
  if (includeAnswerKey && reviewerKey) {
    headers["X-Reviewer-Key"] = reviewerKey;
  }
  const url = `/api/v1/runs/${runId}/export?include_answer_key=${includeAnswerKey}&format=${format}`;
  const res = await fetch(url, { headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Export failed" }));
    throw new Error(err.detail || `Export failed with HTTP ${res.status}`);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition");
  let filename = `${runId}_dataset${includeAnswerKey ? "_with_answers" : ""}_${format}.zip`;
  if (disposition && disposition.includes("filename=")) {
    const match = disposition.match(/filename="?([^";]+)"?/);
    if (match && match[1]) filename = match[1];
  }
  const objectUrl = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objectUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  window.URL.revokeObjectURL(objectUrl);
  document.body.removeChild(a);
}

export async function startEvaluation(
  runId: string,
  payload: { model_id: string; provider: string; api_key?: string; sample_size?: number; retry_failed_from?: string },
  reviewerKey?: string,
): Promise<EvaluationRunResult> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (reviewerKey) {
    headers["X-Reviewer-Key"] = reviewerKey;
  }
  const res = await fetch(`/api/v1/runs/${runId}/evaluations`, {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await requestError(res, "Failed to start evaluation"));
  }
  return res.json();
}

export const triggerEvaluation = startEvaluation;

export async function fetchEvaluationDetails(evaluationId: string): Promise<EvaluationSummary> {
  const res = await fetch(`/api/v1/evaluations/${evaluationId}`);
  if (!res.ok) throw new Error("Failed to fetch evaluation details");
  return res.json();
}

export async function fetchRunEvaluations(runId: string): Promise<EvaluationSummary[]> {
  const res = await fetch(`/api/v1/runs/${runId}/evaluations`);
  if (!res.ok) throw new Error("Failed to fetch evaluations");
  return res.json();
}
