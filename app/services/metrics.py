"""Metrics collection for observability."""
from datetime import datetime
from typing import Optional
from app.core.logging import get_logger

logger = get_logger(__name__)


class MetricsCollector:
    """Collects and stores metrics for monitoring."""

    def __init__(self):
        self._metrics = {
            "jobs_total": {},
            "job_duration_seconds": [],
            "step_duration_seconds": {},
            "step_retry_total": {},
            "fallback_total": {},
            "asset_semantic_score": [],
            "asset_total_score": [],
            "subtitle_drift_ms": [],
            "render_error_total": 0,
            "review_reject_total": {},
            "cost_estimate_usd_per_job": [],
        }

    def record_job_created(self, niche_id: str):
        if niche_id not in self._metrics["jobs_total"]:
            self._metrics["jobs_total"][niche_id] = {"created": 0, "completed": 0, "failed": 0}
        self._metrics["jobs_total"][niche_id]["created"] += 1

    def record_job_completed(self, niche_id: str, status: str):
        if niche_id not in self._metrics["jobs_total"]:
            self._metrics["jobs_total"][niche_id] = {"created": 0, "completed": 0, "failed": 0}
        if status in ["approved", "rejected"]:
            self._metrics["jobs_total"][niche_id]["completed"] += 1
        elif status == "failed":
            self._metrics["jobs_total"][niche_id]["failed"] += 1

    def record_job_duration(self, duration_seconds: float):
        self._metrics["job_duration_seconds"].append(duration_seconds)

    def record_step_duration(self, step: str, duration_seconds: float):
        if step not in self._metrics["step_duration_seconds"]:
            self._metrics["step_duration_seconds"][step] = []
        self._metrics["step_duration_seconds"][step].append(duration_seconds)

    def record_step_retry(self, step: str):
        if step not in self._metrics["step_retry_total"]:
            self._metrics["step_retry_total"][step] = 0
        self._metrics["step_retry_total"][step] += 1

    def record_fallback(self, step: str, reason: str):
        key = f"{step}:{reason}"
        if key not in self._metrics["fallback_total"]:
            self._metrics["fallback_total"][key] = 0
        self._metrics["fallback_total"][key] += 1

    def record_asset_score(self, semantic_score: float, total_score: float):
        self._metrics["asset_semantic_score"].append(semantic_score)
        self._metrics["asset_total_score"].append(total_score)

    def record_subtitle_drift(self, p95_drift_ms: int, max_drift_ms: int):
        self._metrics["subtitle_drift_ms"].append(p95_drift_ms)

    def record_render_error(self):
        self._metrics["render_error_total"] += 1

    def record_review_reject(self, reason: str):
        if reason not in self._metrics["review_reject_total"]:
            self._metrics["review_reject_total"][reason] = 0
        self._metrics["review_reject_total"][reason] += 1

    def record_cost(self, cost_usd: float):
        self._metrics["cost_estimate_usd_per_job"].append(cost_usd)

    def get_metrics(self) -> dict:
        """Get all collected metrics."""
        return {
            "jobs_total": self._metrics["jobs_total"],
            "job_duration_seconds_p50": self._percentile(self._metrics["job_duration_seconds"], 50),
            "job_duration_seconds_p95": self._percentile(self._metrics["job_duration_seconds"], 95),
            "step_duration_seconds": {step: self._average(vals) for step, vals in self._metrics["step_duration_seconds"].items()},
            "step_retry_total": self._metrics["step_retry_total"],
            "fallback_total": self._metrics["fallback_total"],
            "asset_semantic_score_avg": self._average(self._metrics["asset_semantic_score"]),
            "asset_total_score_avg": self._average(self._metrics["asset_total_score"]),
            "subtitle_drift_ms_p95": self._percentile(self._metrics["subtitle_drift_ms"], 95),
            "render_error_total": self._metrics["render_error_total"],
            "review_reject_total": self._metrics["review_reject_total"],
            "cost_estimate_usd_avg": self._average(self._metrics["cost_estimate_usd_per_job"]),
        }

    def _average(self, values: list) -> float:
        return sum(values) / len(values) if values else 0.0

    def _percentile(self, values: list, percentile: int) -> float:
        if not values:
            return 0.0
        sorted_values = sorted(values)
        idx = int(len(sorted_values) * percentile / 100)
        return sorted_values[min(idx, len(sorted_values) - 1)]


# Global metrics collector
_metrics = MetricsCollector()


def get_metrics_collector() -> MetricsCollector:
    return _metrics