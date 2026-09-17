# LLM Token Usage & Cost Report: Run #010

## 1. Run Metadata
- **Run Number**: `Run #010`
- **Process Name**: `quality_check_pipeline`
- **Target / Context**: `Dataset_529 ('hospitals')`
- **Start Time**: `2026-09-17 13:47:59`
- **End Time**: `2026-09-17 13:48:16`
- **Duration**: `17.75s`
- **Total LLM Calls**: `1`
- **Rate Configuration**: Input: `$0.00015/1K` | Output: `$0.0006/1K` | `1 USD = ₹95.87 INR`

---

## 2. Per-Call Sequential Breakdown

| Call # | Timestamp | Purpose / Reason for Call | Model | Input Tokens | Output Tokens | Total Tokens | Cost (USD) | Cost (INR) | Latency |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-09-17 13:48:16 | Quality Report Formatting for 'hospitals' | `mistral-small-latest` | 1,766 | 170 | 1,936 | $0.000367 | ₹0.0352 | 1831ms |

---

## 3. Grand Total Summary

| Metric | Value |
|---|---|
| **Total LLM Invocations** | `1` |
| **Total Input Tokens** | `1,766` |
| **Total Output Tokens** | `170` |
| **GRAND TOTAL TOKENS** | **`1,936`** |
| **TOTAL COST (USD)** | **`$0.000367 USD`** |
| **TOTAL COST (INR)** | **`₹0.0352 INR`** |

> **Calculation Formula:**
> - Cost (USD) = (Input Tokens / 1,000 × $0.00015) + (Output Tokens / 1,000 × $0.0006)
> - Cost (INR) = Cost (USD) × ₹95.87
