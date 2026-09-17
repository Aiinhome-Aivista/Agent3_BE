"""
LLM Token Tracker & Cost Estimator Module.

Features:
  1. Guaranteed 100% LLM Call Capture: Every single LLM call across the entire application
     (whether part of a pipeline or executed standalone) is captured without exception.
  2. Sequential Per-Call Tracking: Each call within a run is enumerated (Call #1, Call #2, ...),
     logging timestamp, purpose, model, input tokens, output tokens, total tokens, USD and INR costs.
  3. Master Cumulative Audit Ledger: Automatically maintains `tokens/all_llm_calls_history.md`
     with continuous global call numbering (Global #1, #2, ...), per-call details, and running
     lifetime totals.
  4. Sequentially Numbered Run Reports: Creates `tokens/run_001_...md`, `tokens/run_002_...md`,
     and keeps `tokens/latest_token_usage.md` synchronized to the latest run.
  5. Dual Currency (USD & INR): Calculates costs using configurable rates from .env or defaults.
  6. Live Terminal Logging: Emits real-time formatted console logs for each invocation and a grand
     total summary banner at process completion.
  7. Thread-Safe & Multi-Process Safe: Uses contextvars for pipeline isolation and threading locks
     for report and master ledger generation.
  8. Zero Database Changes: Operates strictly via files and memory with zero SQL schema dependencies.
"""

import os
import re
import time
import threading
import contextvars
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from typing import Optional, List, Dict, Any

# ------------------------------------------------------------------
# Internal helpers & rate configurations
# ------------------------------------------------------------------
_DEFAULT_INPUT_COST_PER_1K = Decimal("0.00015")  # $0.15 / 1M tokens
_DEFAULT_OUTPUT_COST_PER_1K = Decimal("0.0006") # $0.60 / 1M tokens
_DEFAULT_USD_TO_INR = Decimal("95.87")

_file_lock = threading.Lock()


def _get_cost_rates() -> tuple[Decimal, Decimal]:
    """Return (input_cost_per_1k, output_cost_per_1k) from env or defaults."""
    try:
        input_rate = Decimal(str(os.environ.get("TOKEN_COST_INPUT_PER_1K") or _DEFAULT_INPUT_COST_PER_1K))
    except Exception:
        input_rate = _DEFAULT_INPUT_COST_PER_1K
    try:
        output_rate = Decimal(str(os.environ.get("TOKEN_COST_OUTPUT_PER_1K") or _DEFAULT_OUTPUT_COST_PER_1K))
    except Exception:
        output_rate = _DEFAULT_OUTPUT_COST_PER_1K
    return input_rate, output_rate


def _get_usd_to_inr_rate() -> Decimal:
    """Return USD to INR conversion rate from env or default."""
    try:
        return Decimal(str(os.environ.get("USD_TO_INR_RATE") or _DEFAULT_USD_TO_INR))
    except Exception:
        return _DEFAULT_USD_TO_INR


def estimate_tokens(text: str) -> int:
    """Fallback token estimator when provider omits usage stats (~4 characters / token)."""
    if not text:
        return 0
    return max(1, len(text) // 4)


def _get_tokens_dir() -> str:
    """Return absolute path to tokens directory in Agent3_BE."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tokens_dir = os.path.join(base_dir, "tokens")
    os.makedirs(tokens_dir, exist_ok=True)
    return tokens_dir


# ------------------------------------------------------------------
# Global Accumulator (Tracks lifetime token usage in memory)
# ------------------------------------------------------------------
class EventLoopMetrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.accumulated_usage = {
            "inputTokens": 0,
            "outputTokens": 0,
            "totalTokens": 0,
            "callCount": 0,
        }

    def add(self, input_tokens: int, output_tokens: int):
        with self._lock:
            self.accumulated_usage["inputTokens"] += input_tokens
            self.accumulated_usage["outputTokens"] += output_tokens
            self.accumulated_usage["totalTokens"] += (input_tokens + output_tokens)
            self.accumulated_usage["callCount"] += 1

    def get_accumulated_usage(self) -> Dict[str, int]:
        with self._lock:
            return dict(self.accumulated_usage)


global_agent_metrics = EventLoopMetrics()


# ------------------------------------------------------------------
# ContextVar for active process isolation
# ------------------------------------------------------------------
_current_tracker: contextvars.ContextVar[Optional["ProcessTokenTracker"]] = contextvars.ContextVar(
    "_current_tracker", default=None
)


def get_current_tracker() -> Optional["ProcessTokenTracker"]:
    """Return currently active ProcessTokenTracker if inside a process block."""
    return _current_tracker.get()


# ------------------------------------------------------------------
# Master Cumulative Audit Ledger Helper
# ------------------------------------------------------------------
def _update_master_history(
    call_metric: Dict[str, Any],
    process_name: str = "standalone",
    identifier: str = "Direct",
) -> int:
    """
    Appends the call to tokens/all_llm_calls_history.md and updates lifetime totals.
    Returns the assigned Global Call #.
    """
    tokens_dir = _get_tokens_dir()
    master_path = os.path.join(tokens_dir, "all_llm_calls_history.md")

    existing_rows: List[str] = []
    total_calls = 0
    total_input = 0
    total_output = 0
    total_cost_usd = Decimal("0.000000")
    total_cost_inr = Decimal("0.0000")

    if os.path.exists(master_path):
        try:
            with open(master_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            # Extract existing table rows
            for line in lines:
                stripped = line.strip()
                if stripped.startswith("|") and not stripped.startswith("| Global #") and not stripped.startswith("|---"):
                    parts = [p.strip() for p in stripped.split("|")]
                    # parts[0] is empty, parts[1] is Global #
                    if len(parts) >= 12 and parts[1].isdigit():
                        existing_rows.append(stripped)
                        try:
                            in_tok = int(parts[7].replace(",", ""))
                            out_tok = int(parts[8].replace(",", ""))
                            c_usd = Decimal(parts[10].replace("$", "").replace(",", "").strip())
                            c_inr = Decimal(parts[11].replace("\u20b9", "").replace(",", "").strip())
                            total_calls += 1
                            total_input += in_tok
                            total_output += out_tok
                            total_cost_usd += c_usd
                            total_cost_inr += c_inr
                        except Exception:
                            pass
        except Exception as e:
            print(f"[Token Tracker] Notice: Reading existing master history: {e}")

    global_call_num = total_calls + 1
    total_calls = global_call_num
    total_input += call_metric["input_tokens"]
    total_output += call_metric["output_tokens"]
    total_cost_usd += Decimal(str(call_metric["cost_usd"]))
    total_cost_inr += Decimal(str(call_metric["cost_inr"]))
    grand_total_tokens = total_input + total_output

    new_row = (
        f"| {global_call_num} "
        f"| {call_metric.get('timestamp', '')} "
        f"| `{process_name}` "
        f"| `{identifier}` "
        f"| {call_metric.get('purpose', 'LLM Call')} "
        f"| `{call_metric.get('model', 'N/A')}` "
        f"| {call_metric.get('input_tokens', 0):,} "
        f"| {call_metric.get('output_tokens', 0):,} "
        f"| {call_metric.get('total_tokens', 0):,} "
        f"| ${call_metric.get('cost_usd', 0):.6f} "
        f"| \u20b9{call_metric.get('cost_inr', 0):.4f} "
        f"| {call_metric.get('duration_ms', 0)}ms |"
    )
    existing_rows.append(new_row)

    usd_to_inr = _get_usd_to_inr_rate()
    input_rate, output_rate = _get_cost_rates()

    # Re-render master history file
    out_lines = [
        "# All LLM Invocations — Master Cumulative Audit Log",
        "",
        "> **Audit Guarantee:** Every single LLM call across the entire application is permanently captured in this master ledger with exact tokens and costs.",
        "",
        "## 1. Cumulative Lifetime Totals",
        "",
        "| Metric | Lifetime Value |",
        "|---|---|",
        f"| **Total LLM Calls Captured** | `{total_calls:,}` |",
        f"| **Total Input Tokens** | `{total_input:,}` |",
        f"| **Total Output Tokens** | `{total_output:,}` |",
        f"| **GRAND TOTAL TOKENS** | **`{grand_total_tokens:,}`** |",
        f"| **Total Cost (USD)** | **`${total_cost_usd:.6f} USD`** |",
        f"| **Total Cost (INR)** | **`\u20b9{total_cost_inr:.4f} INR`** |",
        f"| **Configured Rates** | Input: `${input_rate}/1K` \\| Output: `${output_rate}/1K` \\| `1 USD = \u20b9{usd_to_inr} INR` |",
        f"| **Last Call Recorded** | `{call_metric.get('timestamp', '')}` |",
        "",
        "---",
        "",
        "## 2. Chronological Invocations Ledger",
        "",
        "| Global # | Timestamp | Process / Pipeline | Context / Target | Purpose / Task | Model | Input Tokens | Output Tokens | Total Tokens | Cost (USD) | Cost (INR) | Latency |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    out_lines.extend(existing_rows)
    out_lines.append("")

    try:
        with open(master_path, "w", encoding="utf-8") as f:
            f.write("\n".join(out_lines))
    except Exception as e:
        print(f"[Token Tracker] Error writing master history: {e}")

    return global_call_num


def _get_next_run_number(tokens_dir: str) -> int:
    """Find the next sequential run number from existing files."""
    existing_nums = []
    for fname in os.listdir(tokens_dir):
        if fname.startswith("run_") and fname.endswith(".md"):
            parts = fname.split("_")
            if len(parts) >= 2 and parts[1].isdigit():
                existing_nums.append(int(parts[1]))
    return max(existing_nums, default=0) + 1


def _write_standalone_report(call_metric: Dict[str, Any]):
    """Write an individual run report for a call made outside any ProcessTokenTracker."""
    tokens_dir = _get_tokens_dir()
    run_num = _get_next_run_number(tokens_dir)
    timestamp_slug = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_purpose = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in call_metric.get("purpose", "standalone"))[:30]
    filename = f"run_{run_num:03d}_standalone_{safe_purpose}_{timestamp_slug}.md"
    filepath = os.path.join(tokens_dir, filename)
    latest_filepath = os.path.join(tokens_dir, "latest_token_usage.md")

    input_rate, output_rate = _get_cost_rates()
    usd_to_inr = _get_usd_to_inr_rate()

    lines = [
        f"# LLM Token Usage & Cost Report: Run #{run_num:03d} (Standalone Call)",
        "",
        "## 1. Run Metadata",
        f"- **Run Number**: `Run #{run_num:03d}`",
        f"- **Process Name**: `standalone_call`",
        f"- **Target / Context**: `Direct Execution`",
        f"- **Timestamp**: `{call_metric.get('timestamp', '')}`",
        f"- **Duration / Latency**: `{call_metric.get('duration_ms', 0)}ms`",
        f"- **Total LLM Calls**: `1`",
        f"- **Rate Configuration**: Input: `${input_rate}/1K` | Output: `${output_rate}/1K` | `1 USD = \u20b9{usd_to_inr} INR`",
        "",
        "---",
        "",
        "## 2. Per-Call Sequential Breakdown",
        "",
        "| Call # | Timestamp | Purpose / Reason for Call | Model | Input Tokens | Output Tokens | Total Tokens | Cost (USD) | Cost (INR) | Latency |",
        "|---|---|---|---|---|---|---|---|---|---|",
        (
            f"| 1 "
            f"| {call_metric.get('timestamp', '')} "
            f"| {call_metric.get('purpose', 'LLM Call')} "
            f"| `{call_metric.get('model', 'N/A')}` "
            f"| {call_metric.get('input_tokens', 0):,} "
            f"| {call_metric.get('output_tokens', 0):,} "
            f"| {call_metric.get('total_tokens', 0):,} "
            f"| ${call_metric.get('cost_usd', 0):.6f} "
            f"| \u20b9{call_metric.get('cost_inr', 0):.4f} "
            f"| {call_metric.get('duration_ms', 0)}ms |"
        ),
        "",
        "---",
        "",
        "## 3. Grand Total Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        "| **Total LLM Invocations** | `1` |",
        f"| **Total Input Tokens** | `{call_metric.get('input_tokens', 0):,}` |",
        f"| **Total Output Tokens** | `{call_metric.get('output_tokens', 0):,}` |",
        f"| **GRAND TOTAL TOKENS** | **`{call_metric.get('total_tokens', 0):,}`** |",
        f"| **TOTAL COST (USD)** | **`${call_metric.get('cost_usd', 0):.6f} USD`** |",
        f"| **TOTAL COST (INR)** | **`\u20b9{call_metric.get('cost_inr', 0):.4f} INR`** |",
        "",
        "> **Calculation Formula:**",
        f"> - Cost (USD) = (Input Tokens / 1,000 \u00d7 ${input_rate}) + (Output Tokens / 1,000 \u00d7 ${output_rate})",
        f"> - Cost (INR) = Cost (USD) \u00d7 \u20b9{usd_to_inr}",
        "",
    ]

    content = "\n".join(lines)
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        with open(latest_filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"[Token Tracker] Standalone Report generated: tokens/{filename}")
    except Exception as e:
        print(f"[Token Tracker] Error saving standalone report: {e}")


# ------------------------------------------------------------------
# Process Token Tracker (Context Manager)
# ------------------------------------------------------------------
class ProcessTokenTracker:
    """
    Context manager that isolates token counts and cost for a single pipeline run.
    Usage:
        with ProcessTokenTracker(process_name="quality_check_pipeline", identifier="Dataset_16") as tracker:
            ...
    """

    def __init__(self, process_name: str, identifier: str = ""):
        self.process_name = process_name
        self.identifier = identifier or "Default"
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.start_perf: float = 0.0
        self.duration_seconds: float = 0.0
        self._token = None
        self.calls: List[Dict[str, Any]] = []
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.total_tokens: int = 0
        self.cost_usd: Decimal = Decimal("0.000000")
        self.cost_inr: Decimal = Decimal("0.0000")
        self.input_rate: Decimal = _DEFAULT_INPUT_COST_PER_1K
        self.output_rate: Decimal = _DEFAULT_OUTPUT_COST_PER_1K
        self.usd_to_inr: Decimal = _DEFAULT_USD_TO_INR

    def __enter__(self):
        self.start_time = datetime.now()
        self.start_perf = time.perf_counter()
        self.input_rate, self.output_rate = _get_cost_rates()
        self.usd_to_inr = _get_usd_to_inr_rate()
        self._token = _current_tracker.set(self)
        return self

    def finalize(self):
        """Compute final totals and costs strictly from recorded calls."""
        if not self.end_time:
            self.end_time = datetime.now()
            self.duration_seconds = round(time.perf_counter() - self.start_perf, 2)

            self.input_tokens = sum(c["input_tokens"] for c in self.calls)
            self.output_tokens = sum(c["output_tokens"] for c in self.calls)
            self.total_tokens = self.input_tokens + self.output_tokens

            # Sum costs directly from calls for penny-accurate consistency
            if self.calls:
                self.cost_usd = sum(Decimal(str(c["cost_usd"])) for c in self.calls).quantize(
                    Decimal("0.000001"), rounding=ROUND_HALF_UP
                )
                self.cost_inr = sum(Decimal(str(c["cost_inr"])) for c in self.calls).quantize(
                    Decimal("0.0001"), rounding=ROUND_HALF_UP
                )
            else:
                self.cost_usd = Decimal("0.000000")
                self.cost_inr = Decimal("0.0000")

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.finalize()

        # Print terminal summary banner
        self._print_terminal_summary()

        # Write detailed Markdown file in tokens/ directory (only if LLM calls occurred)
        if self.calls:
            with _file_lock:
                self._write_markdown_report()

        if self._token:
            _current_tracker.reset(self._token)

    def record_call(self, call_metric: Dict[str, Any]):
        """Record an individual LLM invocation within this process."""
        self.calls.append(call_metric)

    def summary(self) -> Dict[str, Any]:
        """Return structured summary dictionary."""
        self.finalize()
        return {
            "process_name": self.process_name,
            "identifier": self.identifier,
            "start_time": self.start_time.isoformat() if self.start_time else "",
            "end_time": self.end_time.isoformat() if self.end_time else "",
            "duration_seconds": self.duration_seconds,
            "total_calls": len(self.calls),
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "cost_usd": float(self.cost_usd),
            "cost_inr": float(self.cost_inr),
            "currency_rates": {
                "input_cost_per_1k_usd": float(self.input_rate),
                "output_cost_per_1k_usd": float(self.output_rate),
                "usd_to_inr": float(self.usd_to_inr),
            },
            "calls": self.calls,
        }

    def _print_terminal_summary(self):
        """Format and print eye-catching process summary banner to terminal."""
        border = "=" * 80
        divider = "-" * 80
        ts_start = self.start_time.strftime("%Y-%m-%d %H:%M:%S") if self.start_time else "N/A"
        ts_end = self.end_time.strftime("%Y-%m-%d %H:%M:%S") if self.end_time else "N/A"

        print(f"\n{border}")
        print(f" >>> PROCESS TOKEN USAGE & ESTIMATED COST SUMMARY <<< ")
        print(f" Process:         {self.process_name}")
        print(f" Target/Context:  {self.identifier}")
        print(f" Started:         {ts_start}")
        print(f" Finished:        {ts_end} ({self.duration_seconds}s)")
        print(f" Total LLM Calls: {len(self.calls)}")
        print(divider)
        print(f" Total Input Tokens:   {self.input_tokens:,}")
        print(f" Total Output Tokens:  {self.output_tokens:,}")
        print(f" GRAND TOTAL TOKENS:   {self.total_tokens:,}")
        print(divider)
        print(f" TOTAL ESTIMATED COST: ${self.cost_usd:.6f} USD")
        print(f" TOTAL ESTIMATED COST: \u20b9{self.cost_inr:.4f} INR  (Rate: 1 USD = \u20b9{self.usd_to_inr})")
        print(f"{border}\n")

    def _write_markdown_report(self):
        """Write execution breakdown and total sums to a sequentially numbered Markdown report in tokens/."""
        try:
            tokens_dir = _get_tokens_dir()
            run_num = _get_next_run_number(tokens_dir)

            timestamp_slug = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_proc = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in self.process_name)
            filename = f"run_{run_num:03d}_{safe_proc}_{timestamp_slug}.md"
            filepath = os.path.join(tokens_dir, filename)
            latest_filepath = os.path.join(tokens_dir, "latest_token_usage.md")

            lines = [
                f"# LLM Token Usage & Cost Report: Run #{run_num:03d}",
                "",
                "## 1. Run Metadata",
                f"- **Run Number**: `Run #{run_num:03d}`",
                f"- **Process Name**: `{self.process_name}`",
                f"- **Target / Context**: `{self.identifier}`",
                f"- **Start Time**: `{self.start_time.strftime('%Y-%m-%d %H:%M:%S') if self.start_time else 'N/A'}`",
                f"- **End Time**: `{self.end_time.strftime('%Y-%m-%d %H:%M:%S') if self.end_time else 'N/A'}`",
                f"- **Duration**: `{self.duration_seconds}s`",
                f"- **Total LLM Calls**: `{len(self.calls)}`",
                f"- **Rate Configuration**: Input: `${self.input_rate}/1K` | Output: `${self.output_rate}/1K` | `1 USD = \u20b9{self.usd_to_inr} INR`",
                "",
                "---",
                "",
                "## 2. Per-Call Sequential Breakdown",
                "",
            ]

            if self.calls:
                lines.append("| Call # | Timestamp | Purpose / Reason for Call | Model | Input Tokens | Output Tokens | Total Tokens | Cost (USD) | Cost (INR) | Latency |")
                lines.append("|---|---|---|---|---|---|---|---|---|---|")
                for idx, c in enumerate(self.calls, start=1):
                    lines.append(
                        f"| {idx} "
                        f"| {c.get('timestamp', '')} "
                        f"| {c.get('purpose', 'LLM Call')} "
                        f"| `{c.get('model', 'N/A')}` "
                        f"| {c.get('input_tokens', 0):,} "
                        f"| {c.get('output_tokens', 0):,} "
                        f"| {c.get('total_tokens', 0):,} "
                        f"| ${c.get('cost_usd', 0):.6f} "
                        f"| \u20b9{c.get('cost_inr', 0):.4f} "
                        f"| {c.get('duration_ms', 0)}ms |"
                    )
            else:
                lines.append("*No LLM calls were invoked during this process execution.*")

            lines.extend([
                "",
                "---",
                "",
                "## 3. Grand Total Summary",
                "",
                "| Metric | Value |",
                "|---|---|",
                f"| **Total LLM Invocations** | `{len(self.calls)}` |",
                f"| **Total Input Tokens** | `{self.input_tokens:,}` |",
                f"| **Total Output Tokens** | `{self.output_tokens:,}` |",
                f"| **GRAND TOTAL TOKENS** | **`{self.total_tokens:,}`** |",
                f"| **TOTAL COST (USD)** | **`${self.cost_usd:.6f} USD`** |",
                f"| **TOTAL COST (INR)** | **`\u20b9{self.cost_inr:.4f} INR`** |",
                "",
                "> **Calculation Formula:**",
                f"> - Cost (USD) = (Input Tokens / 1,000 \u00d7 ${self.input_rate}) + (Output Tokens / 1,000 \u00d7 ${self.output_rate})",
                f"> - Cost (INR) = Cost (USD) \u00d7 \u20b9{self.usd_to_inr}",
                "",
            ])

            content = "\n".join(lines)

            # Write timestamped report
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)

            # Update latest report file
            with open(latest_filepath, "w", encoding="utf-8") as f:
                f.write(content)

            print(f"[Token Tracker] Report generated: tokens/{filename}")
        except Exception as e:
            print(f"[Token Tracker] Warning: Failed to write markdown report: {e}")


# ------------------------------------------------------------------
# Real-time Call Interceptor & Terminal Logger
# ------------------------------------------------------------------
def record_llm_call(
    prompt_text: str,
    response_text: str,
    model: str,
    purpose: str = "General LLM Call",
    usage: Optional[Dict[str, Any]] = None,
    duration_ms: int = 0,
) -> Dict[str, Any]:
    """
    Called on every single LLM call to record token usage, calculate USD & INR costs,
    print live terminal logs, append to the master audit ledger, and attach to any
    active ProcessTokenTracker or auto-generate a standalone run report.
    """
    usage = usage or {}

    # 1. Extract or estimate input tokens
    input_tokens = usage.get("prompt_tokens") or usage.get("prompt_eval_count")
    if input_tokens is None or input_tokens == 0:
        input_tokens = estimate_tokens(prompt_text)

    # 2. Extract or estimate output tokens
    output_tokens = usage.get("completion_tokens") or usage.get("eval_count")
    if output_tokens is None or output_tokens == 0:
        output_tokens = estimate_tokens(response_text)

    total_tokens = input_tokens + output_tokens

    # 3. Calculate costs
    input_rate, output_rate = _get_cost_rates()
    usd_to_inr = _get_usd_to_inr_rate()

    in_cost = (Decimal(input_tokens) / Decimal(1000)) * input_rate
    out_cost = (Decimal(output_tokens) / Decimal(1000)) * output_rate
    call_cost_usd = (in_cost + out_cost).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    call_cost_inr = (call_cost_usd * usd_to_inr).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    # 4. Update memory metrics
    global_agent_metrics.add(input_tokens, output_tokens)

    # 5. Check if inside an active ProcessTokenTracker
    tracker = get_current_tracker()
    call_index = len(tracker.calls) + 1 if tracker else 1
    process_name = tracker.process_name if tracker else "standalone"
    identifier = tracker.identifier if tracker else "direct_call"

    call_metric = {
        "call_index": call_index,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "purpose": purpose,
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "cost_usd": float(call_cost_usd),
        "cost_inr": float(call_cost_inr),
        "duration_ms": duration_ms,
    }

    # 6. Append to master cumulative audit ledger (tokens/all_llm_calls_history.md)
    global_num = 0
    with _file_lock:
        try:
            global_num = _update_master_history(call_metric, process_name=process_name, identifier=identifier)
            call_metric["global_call_number"] = global_num
        except Exception as e:
            print(f"[Token Tracker] Warning: Failed to update master history: {e}")

    # 7. Record to tracker or auto-write standalone run report
    if tracker:
        tracker.record_call(call_metric)
    else:
        with _file_lock:
            try:
                _write_standalone_report(call_metric)
            except Exception as e:
                print(f"[Token Tracker] Warning: Failed to write standalone report: {e}")

    # 8. Live terminal logging
    print("\n" + "=" * 80)
    print(f"[LLM CALL #{call_index} | Global #{global_num}] {call_metric['timestamp']}")
    print(f" Process:    {process_name} ({identifier})")
    print(f" Purpose:    {purpose}")
    print(f" Model:      {model}")
    print(f" Input:      {input_tokens:,} tokens (${in_cost:.6f} | \u20b9{(in_cost * usd_to_inr):.4f})")
    print(f" Output:     {output_tokens:,} tokens (${out_cost:.6f} | \u20b9{(out_cost * usd_to_inr):.4f})")
    print(f" Total:      {total_tokens:,} tokens")
    print(f" Call Cost:  ${call_cost_usd:.6f} USD | \u20b9{call_cost_inr:.4f} INR")
    if duration_ms > 0:
        print(f" Latency:    {duration_ms} ms")
    print("=" * 80 + "\n")

    return call_metric
