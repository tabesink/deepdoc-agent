import time
from typing import Any, Dict, List, Optional

from openai import OpenAI

from .config import api_config, model_config


class LLMClient:
    def __init__(self) -> None:
        self.client = OpenAI(api_key=api_config.api_key, base_url=api_config.base_url)
        # Only initialize tokenizer for local models, not OpenAI API models
        self.tokenizer = None
        self._init_tokenizer_if_needed()

    def _init_tokenizer_if_needed(self) -> None:
        """Initialize tokenizer only for local models that need it."""
        # Skip tokenizer for OpenAI models (they don't need local tokenization)
        if any(model.startswith(("gpt-", "claude-")) for model in [model_config.router_model, model_config.synthesis_model, model_config.evaluation_model]):
            print("Using OpenAI models - skipping local tokenizer initialization")
            return
        
        try:
            from transformers import AutoTokenizer
            print(f"Initializing tokenizer for '{model_config.router_model}'...")
            self.tokenizer = AutoTokenizer.from_pretrained(model_config.router_model)
        except Exception as e:
            print(f"Warning: Could not initialize tokenizer: {e}")
            print("Token counting will be approximate")

    def count_tokens(self, text: str) -> int:
        """Estimate token count. For OpenAI models, this is approximate."""
        if not isinstance(text, str):
            return 0
        
        if self.tokenizer:
            return len(self.tokenizer.encode(text))
        else:
            # Rough approximation: 1 token ≈ 4 characters for English text
            return len(text) // 4

    def chat(self, model: str, messages: List[Dict[str, str]], temperature: float = 0.0) -> Dict[str, Any]:
        start_time = time.time()
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
        )
        latency_s = time.time() - start_time
        return {
            "response": response,
            "latency_s": latency_s,
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.prompt_tokens + response.usage.completion_tokens,
            "text": response.choices[0].message.content,
        }


llm = LLMClient()


