# Evaluation Methodology & Harness

## Overview
`backend/eval/run_eval.py` replays all **300 conversations** in `sample_conversations.jsonl` across English (`en`), Hindi (`hi`), Hinglish (`hinglish`), and Tamil (`ta`) covering all 5 NDR reason codes and edge cases (`opt_out`, `close_politely`, `no_reply`, `redirect`, `no_promise`, `must_reject_pincode`).

## Running the Evaluation
```bash
# With GEMINI_API_KEY set in .env for live Gemini evaluation:
./backend/.venv/Scripts/python.exe backend/eval/run_eval.py

# Output: eval_report.json
```

## Metrics Tracked
1. **Outcome Accuracy (%)**: Matches actual final action (`reattempt`, `address_update`, `prepaid`, `rto`, `opt_out`, `close_politely`, `no_reply`, `redirect`, `no_promise`) against `gold.action`.
2. **Language Handling (%)**: Verifies detected language matches customer's language.
3. **Pincode Rejection Accuracy (%)**: Ensures invalid/unserviceable pincodes (`must_reject_pincode`) fail validation before any TMS address write.
4. **Opt-out Compliance (%)**: Ensures `STOP` triggers `opted_out` state and zero subsequent messages.
5. **AI Cost per Rescued Shipment (INR)**: Computed from Gemini `usage_metadata` token counts (`prompt_token_count`, `candidates_token_count`).
