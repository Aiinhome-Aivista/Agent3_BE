# LLM Token Usage & Cost Report: Run #012

## 1. Run Metadata
- **Run Number**: `Run #012`
- **Process Name**: `quality_check_pipeline`
- **Target / Context**: `Dataset_529 ('hospitals')`
- **Start Time**: `2026-09-17 13:48:05`
- **End Time**: `2026-09-17 13:48:17`
- **Duration**: `11.26s`
- **Total LLM Calls**: `1`
- **Rate Configuration**: Input: `$0.00015/1K` | Output: `$0.0006/1K` | `1 USD = ₹95.87 INR`

---

## 2. Per-Call Sequential Breakdown

| Call # | Timestamp | Purpose / Reason for Call | Model | Input Tokens | Output Tokens | Total Tokens | Cost (USD) | Cost (INR) | Latency |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-09-17 13:48:17 | Quality Report Formatting for 'hospitals' | `mistral-small-latest` | 1,766 | 201 | 1,967 | $0.000386 | ₹0.0370 | 2069ms |

---

## 3. Grand Total Summary

| Metric | Value |
|---|---|
| **Total LLM Invocations** | `1` |
| **Total Input Tokens** | `1,766` |
| **Total Output Tokens** | `201` |
| **GRAND TOTAL TOKENS** | **`1,967`** |
| **TOTAL COST (USD)** | **`$0.000386 USD`** |
| **TOTAL COST (INR)** | **`₹0.0370 INR`** |

> **Calculation Formula:**
> - Cost (USD) = (Input Tokens / 1,000 × $0.00015) + (Output Tokens / 1,000 × $0.0006)
> - Cost (INR) = Cost (USD) × ₹95.87
