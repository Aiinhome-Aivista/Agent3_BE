# LLM Token Usage & Cost Report: Run #030

## 1. Run Metadata
- **Run Number**: `Run #030`
- **Process Name**: `quality_check_pipeline`
- **Target / Context**: `Dataset_531 ('payments')`
- **Start Time**: `2026-09-17 13:48:52`
- **End Time**: `2026-09-17 13:49:03`
- **Duration**: `11.11s`
- **Total LLM Calls**: `1`
- **Rate Configuration**: Input: `$0.00015/1K` | Output: `$0.0006/1K` | `1 USD = ₹95.87 INR`

---

## 2. Per-Call Sequential Breakdown

| Call # | Timestamp | Purpose / Reason for Call | Model | Input Tokens | Output Tokens | Total Tokens | Cost (USD) | Cost (INR) | Latency |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-09-17 13:49:03 | Quality Report Formatting for 'payments' | `mistral-small-latest` | 2,000 | 318 | 2,318 | $0.000491 | ₹0.0471 | 3367ms |

---

## 3. Grand Total Summary

| Metric | Value |
|---|---|
| **Total LLM Invocations** | `1` |
| **Total Input Tokens** | `2,000` |
| **Total Output Tokens** | `318` |
| **GRAND TOTAL TOKENS** | **`2,318`** |
| **TOTAL COST (USD)** | **`$0.000491 USD`** |
| **TOTAL COST (INR)** | **`₹0.0471 INR`** |

> **Calculation Formula:**
> - Cost (USD) = (Input Tokens / 1,000 × $0.00015) + (Output Tokens / 1,000 × $0.0006)
> - Cost (INR) = Cost (USD) × ₹95.87
