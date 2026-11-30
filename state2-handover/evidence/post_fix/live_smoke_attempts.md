# Live accounting

1. Initial sandbox connectivity attempt: no HTTP response (`live_smoke.json`, http_status=null). The old `provider_calls=1` key in that original record means one SDK attempt; it is not evidence that the provider received or charged a call. No usage was returned.
2. Escalated bounded connectivity: one provider response, HTTP200, finish_reason=stop, 76prompt+24completion=100tokens (`live_smoke_external.json`). No retry.
3. Bounded functional smoke: six provider responses, no SDK/application retries, 4,073reportedtokens. Stage totals: Chat612; Quiz draft738/checker827/explanation735; Roadmap draft667/review594. The existing `tests/smoke_groq.py` assertions passed for Chat, Quiz1/1 and Roadmap1step. Outer cap6calls/12,000tokens/180seconds; TPM8000 observed from the preceding response. Quota settings were patched only inside the smoke process, not persisted to `.env`.

Total received successful provider responses:7. Total reported usage:4,173tokens. No observed429 or timeout in these received responses. This is not the80Chat/8Quiz/4Roadmap acceptance protocol. The original smoke only printed assertion/mode/error results; full generated output text was not retained, so these logs alone cannot substitute for human grounding/pedagogical review.
