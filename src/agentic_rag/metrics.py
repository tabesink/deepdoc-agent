from typing import Any, Dict, Iterable

from .config import pricing_config


def cost_for_metric(metric: Dict[str, Any]) -> float:
    prices = pricing_config.prices_per_million_tokens.get(metric.get("model", ""), {"input": 0.0, "output": 0.0})
    input_cost = (float(metric.get("prompt_tokens", 0)) / 1_000_000) * prices["input"]
    output_cost = (float(metric.get("completion_tokens", 0)) / 1_000_000) * prices["output"]
    return input_cost + output_cost


def summarize_metrics(metrics: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    estimated_cost_usd = 0.0

    for metric in metrics:
        prompt_tokens += int(metric.get("prompt_tokens", 0))
        completion_tokens += int(metric.get("completion_tokens", 0))
        total_tokens += int(metric.get("total_tokens", 0))
        estimated_cost_usd += cost_for_metric(metric)

    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "estimated_cost_usd": estimated_cost_usd,
    }

