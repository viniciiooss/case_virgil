"""DeepEval judge model = our configured provider (Claude or OpenRouter).

This is what makes "LLM-as-a-Judge / G-Eval" run on the project's selected
provider instead of defaulting to OpenAI. The judge reuses the same `llm.client`
the agent uses, so the whole project needs a single provider key.
"""
from __future__ import annotations

from deepeval.models import DeepEvalBaseLLM

from app.config import settings
from app.llm import client as llm

_JUDGE_SYSTEM = (
    "Você é um avaliador rigoroso e imparcial de respostas de um assistente de IA. "
    "Siga exatamente os critérios e responda apenas no formato solicitado."
)


class VigilJudge(DeepEvalBaseLLM):
    """Wraps app.llm.client so G-Eval uses the project's provider."""

    def load_model(self):
        return self

    def get_model_name(self) -> str:
        return f"vigil-judge:{settings.llm_provider}:{settings.judge_model()}"

    def generate(self, prompt: str, schema=None, **kwargs):
        # Judge runs on its OWN model (settings.judge_model()), separate from the
        # subject model under evaluation — avoids self-evaluation bias.
        judge = settings.judge_model()
        if schema is not None and hasattr(schema, "model_json_schema"):
            data = llm.structured(
                _JUDGE_SYSTEM, prompt, "evaluation", schema.model_json_schema(), model=judge
            )
            return schema.model_validate(data)
        return llm.complete(_JUDGE_SYSTEM, prompt, model=judge)

    async def a_generate(self, prompt: str, schema=None, **kwargs):
        return self.generate(prompt, schema=schema, **kwargs)

    def supports_structured_outputs(self) -> bool:
        return True

    def supports_json_mode(self) -> bool:
        return True
