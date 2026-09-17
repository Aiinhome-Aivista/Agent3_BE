# LLM Token Usage & Cost Report: Run #001

## 1. Run Metadata
- **Run Number**: `Run #001`
- **Process Name**: `rulebook_generation`
- **Target / Context**: `Connector_42 (Health insurance claims and policy management data used for coverage, claims, and payment processing.)`
- **Start Time**: `2026-09-17 12:59:23`
- **End Time**: `2026-09-17 13:00:12`
- **Duration**: `48.74s`
- **Total LLM Calls**: `1`
- **Rate Configuration**: Input: `$0.00015/1K` | Output: `$0.0006/1K` | `1 USD = ₹95.87 INR`

---

## 2. Per-Call Sequential Breakdown

| Call # | Timestamp | Purpose / Reason for Call | Model | Input Tokens | Output Tokens | Total Tokens | Cost (USD) | Cost (INR) | Latency |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-09-17 12:59:35 | Rulebook Generation (Connector 42 - Health insurance claims and policy management data used for coverage, claims, and payment processing.) | `mistral-small-latest` | 612 | 587 | 1,199 | $0.000444 | ₹0.0426 | 4960ms |

---

## 3. Grand Total Summary

| Metric | Value |
|---|---|
| **Total LLM Invocations** | `1` |
| **Total Input Tokens** | `612` |
| **Total Output Tokens** | `587` |
| **GRAND TOTAL TOKENS** | **`1,199`** |
| **TOTAL COST (USD)** | **`$0.000444 USD`** |
| **TOTAL COST (INR)** | **`₹0.0426 INR`** |

> **Calculation Formula:**
> - Cost (USD) = (Input Tokens / 1,000 × $0.00015) + (Output Tokens / 1,000 × $0.0006)
> - Cost (INR) = Cost (USD) × ₹95.87
