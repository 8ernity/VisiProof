# Twenty-task live evaluation plan

Date: 2026-11-24, Asia/Calcutta. Status: BLOCKED pending configured credentials and project-owner authorization. No paid request has been sent.

The comparison uses the first20accepted manufacturing tasks in stable task-ID order from browser-generated run `run_20261124_011517_36415c` (seed42,50generated/46accepted/4rejected). Both providers receive the same encoded PNG bytes and the same question, public options and short answer-format instruction. `live-evaluation-input-manifest.json` in the session evidence names all20task IDs and includes complete public prompts, actual image hashes and prompt hashes. All20image hashes were verified against real API image bytes. Selected task-set SHA-256: `7c3c128c0baa77efc718a3f5497f2bbeeda31bf055e8ca6be1a4f72d530f34c8`.

| Transport | Exact model ID | Initial requests | Output limit |
|---|---|---:|---:|
| Direct OpenAI | `gpt-6-luna` |20|300completion tokens per request |
| OpenRouter | `google/gemini-2.5-flash` |20|300completion tokens per request |

Total:40initial requests, one transport attempt per task. Any failed-task retry is a separately confirmed new evaluation and is excluded from this40-request authorization scope. The integration code and payload contract tests must pass before this plan can be executed. Availability and pricing must be rechecked at execution because this document is not an assurance of future model access.

## Data sent and retained

Outbound data: the synthetic challenge image, public question/options, model ID and output-limit parameters. Each service receives its own provider credential over HTTPS. Answer keys, rejected tasks, masks, instance geometry, private validator details, reviewer credentials and server filesystem paths are excluded. Ground-truth scoring happens locally after the response.

Persisted locally: evaluation/run/task IDs, requested and returned model identity where supplied, provider, image/prompt/dataset hashes, raw response, parsed answer, scoring version, request status/error category, reported token count and measured latency. A timeout or malformed response is failed and unscored; a valid but wrong answer is incorrect. No real score may be replaced with a simulated value.

## Cost information

Primary documentation checked2026-11-24 lists OpenAI `gpt-6-luna` at$0.10 per million input tokens and$0.50 per million output tokens ([model documentation](https://developers.openai.com/api/docs/models/gpt-6-luna)); OpenRouter lists Gemini2.5Flash at$0.30 input/$2.50 output per million tokens ([provider/model page](https://openrouter.ai/google/gemini-2.5-flash)). These are published standard rates, not observed charges.

For20requests per provider capped at300output tokens, the output-token component is at most$0.003+$0.015=$0.018 at those rates. **This is not a total-cost estimate:** image input tokenization, text input, routing, reasoning accounting, taxes and account-specific charges still apply. A reliable total has not been established. Before approval, the owner should set an explicit budget and verify image-token accounting with the selected services; no blanket or unlimited spend is requested.

## Acceptance after authorization

1. Verify exactly20accepted task IDs and actual image/prompt hashes against the saved manifest before both batches.
2. Execute20OpenAI requests and20OpenRouter requests with no automatic retry or provider fallback initiated by this application.
3. Compare persisted task hashes across providers; reject a comparison if inputs differ.
4. Verify detail/list/restart preserve provider/mode/status and all per-task results.
5. Report correct/scored accuracy, category/difficulty denominators, failed requests and latency separately for each model.20tasks are a smoke evaluation, not a statistically representative industrial benchmark.

Owner approval must name these providers/models,40requests, the transmitted data and an agreed spend limit. Until then live evaluation remains BLOCKED.

## Exact pending API requests

These requests are documented, not executed. POST each body once to `/api/v1/runs/run_20261124_011517_36415c/evaluations`, using an authorized `X-Reviewer-Key` header and the matching separately configured server credential:

```json
{"provider":"openai","model_id":"gpt-6-luna","sample_size":20}
```

```json
{"provider":"openrouter","model_id":"google/gemini-2.5-flash","sample_size":20}
```

The stable first 20 accepted task IDs match the saved input manifest. Recheck actual image/prompt hashes before execution. The OpenRouter request disables upstream fallback; neither request silently retries. The current browser offers presets, so this exact 20-task plan uses the API's supported sample_size rather than substituting a different sample count.
