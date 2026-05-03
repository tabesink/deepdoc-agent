import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict

from dotenv import load_dotenv  # type: ignore[import-not-found]


load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


@dataclass(frozen=True)
class ModelConfig:
    router_model: str = "gpt-4o-mini"
    synthesis_model: str = "gpt-4o-mini"
    evaluation_model: str = "gpt-4o-mini"


@dataclass(frozen=True)
class APIConfig:
    api_key: str = os.getenv("OPENAI_API_KEY")
    base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")


@dataclass
class PricingConfig:
    prices_per_million_tokens: Dict[str, Dict[str, float]] = field(default_factory=lambda: {
        "gpt-4o-mini": {
            "input": 0.15,
            "output": 0.60,
        },
        "gpt-4o": {
            "input": 5.00,
            "output": 15.00,
        },
        "gpt-3.5-turbo": {
            "input": 0.50,
            "output": 1.50,
        },
        "claude-3-5-sonnet": {
            "input": 3.00,
            "output": 15.00,
        },
        "claude-3-haiku": {
            "input": 0.25,
            "output": 1.25,
        },
    })


model_config = ModelConfig()
api_config = APIConfig()
pricing_config = PricingConfig()


