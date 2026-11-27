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
  summary: EvaluationSummary;
  replayed?: boolean;
}

export interface EvaluationIntent {
  model_id: string;
  provider: string;
  sample_size?: number;
  retry_failed_from?: string;
  retry_uncertain_from?: string;
  expected_retry_count?: number;
  confirmed?: boolean;
  acknowledge_duplicate_charge?: boolean;
}

export interface StoredEvaluationRequest {
  run_id: string;
  client_request_id: string;
  payload: EvaluationIntent;
}

const EVALUATION_JOURNAL = "visiproof_evaluation_requests";
type JournalStorage = Pick<Storage, "getItem" | "setItem">;

// Copy only execution intent. Credentials must never enter the recovery journal.
function evaluationIntent(input: EvaluationIntent): EvaluationIntent {
  if (!input || !["mock", "openrouter", "openai", "groq", "gemini"].includes(input.provider) || typeof input.model_id !== "string" || !input.model_id) throw new Error("Invalid saved evaluation request.");
  const result: EvaluationIntent = { model_id: input.model_id, provider: input.provider };
  if (input.sample_size !== undefined) {
    if (!Number.isInteger(input.sample_size) || input.sample_size < 1 || input.sample_size > 100) throw new Error("Invalid saved evaluation sample size.");
    result.sample_size = input.sample_size;
  }
  if (input.expected_retry_count !== undefined) {
    if (!Number.isInteger(input.expected_retry_count) || input.expected_retry_count < 1 || input.expected_retry_count > 100) throw new Error("Invalid saved retry count.");
    result.expected_retry_count = input.expected_retry_count;
  }
  for (const name of ["retry_failed_from", "retry_uncertain_from"] as const) {
    if (input[name] !== undefined) {
      if (typeof input[name] !== "string" || !input[name]) throw new Error("Invalid saved retry source.");
      result[name] = input[name];
    }
  }
  if (input.confirmed !== undefined) result.confirmed = input.confirmed === true;
  if (input.acknowledge_duplicate_charge !== undefined) result.acknowledge_duplicate_charge = input.acknowledge_duplicate_charge === true;
  return result;
}

function savedRequest(input: StoredEvaluationRequest): StoredEvaluationRequest {
  if (!input || typeof input.run_id !== "string" || !input.run_id || typeof input.client_request_id !== "string" || !/^[A-Za-z0-9._:-]{1,128}$/.test(input.client_request_id)) throw new Error("Invalid saved evaluation request ID.");
  return { run_id: input.run_id, client_request_id: input.client_request_id, payload: evaluationIntent(input.payload) };
}

export function readEvaluationJournal(storage: JournalStorage = sessionStorage): StoredEvaluationRequest[] {
  const raw = storage.getItem(EVALUATION_JOURNAL);
  if (!raw) return [];
  const records = JSON.parse(raw);
  if (!Array.isArray(records)) throw new Error("The saved evaluation journal is invalid. No request was sent.");
  const normalized: StoredEvaluationRequest[] = records.map(savedRequest);
  const identities = new Map<string, string>();
  for (const record of normalized) {
    const content = JSON.stringify(record);
    if (identities.has(record.client_request_id) && identities.get(record.client_request_id) !== content) throw new Error("The recovery journal binds one request ID to different payloads. No request was sent.");
    identities.set(record.client_request_id, content);
  }
  return normalized;
}

export function persistEvaluationRequest(input: StoredEvaluationRequest, storage: JournalStorage = sessionStorage): StoredEvaluationRequest {
  const request = savedRequest(input);
  const records = readEvaluationJournal(storage);
  const existing = records.find(record => record.client_request_id === request.client_request_id);
  if (existing && JSON.stringify(existing) !== JSON.stringify(request)) throw new Error("This request ID is already bound to a different payload. Recover the saved request or explicitly start a new evaluation.");
  try { storage.setItem(EVALUATION_JOURNAL, JSON.stringify(existing ? records : [...records, request])); }
  catch { throw new Error("Could not save the recovery request in browser session storage. No evaluation was sent."); }
  return request;
}

export function newEvaluationRequest(runId: string, payload: EvaluationIntent): StoredEvaluationRequest {
  if (typeof crypto === "undefined" || typeof crypto.randomUUID !== "function") throw new Error("Secure request IDs are unavailable. No evaluation was sent.");
  return persistEvaluationRequest({ run_id: runId, client_request_id: crypto.randomUUID(), payload });
}

export function acknowledgeEvaluationRequest(clientRequestId: string, storage: JournalStorage = sessionStorage): void {
  storage.setItem(EVALUATION_JOURNAL, JSON.stringify(readEvaluationJournal(storage).filter(record => record.client_request_id !== clientRequestId)));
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
  client_request_id?: string | null;
  provenance?: {
    task_set_sha256?: string;
    sampling?: {
      sampling_method?: string;
      balance_note?: string;
      distinct_images_selected?: number;
      selected_count?: number;
      fully_balanced?: boolean;
    };
    [key: string]: any;
  };
  checkpoint_version?: number;
  checkpoint_counts?: { pending: number; in_flight: number; completed: number; uncertain: number } | null;
  retryable_failed?: number;
  retryable_uncertain?: number;
  retry_children?: string[];
  resume_available?: boolean;
  execution?: { lease_active: boolean; lease_epoch: number; lease_expires_at: number | null } | null;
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
  payload: EvaluationIntent & { api_key?: string; client_request_id?: string },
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

export async function fetchEvaluationRequest(clientRequestId: string): Promise<EvaluationSummary> {
  const res = await fetch(`/api/v1/evaluation-requests/${encodeURIComponent(clientRequestId)}`);
  if (!res.ok) throw Object.assign(new Error(await requestError(res, "Saved request could not be found.")), { status: res.status });
  return res.json();
}

export async function resumeEvaluation(evaluationId: string, payload: { confirmed: true; api_key?: string }, reviewerKey?: string): Promise<EvaluationRunResult> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (reviewerKey) headers["X-Reviewer-Key"] = reviewerKey;
  const res = await fetch(`/api/v1/evaluations/${encodeURIComponent(evaluationId)}/resume`, {
    method: "POST", headers, body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await requestError(res, "Resume did not start. Refresh history to check the worker lease and saved progress."));
  return res.json();
}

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
