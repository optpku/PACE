"""Lazy per-run clients for the model-backed roles."""

from functools import cached_property

from pace.runtime.llm import build_llm


class RoleModels:
    def __init__(self, config):
        self.config = config

    def _build(self, model, effort, *, web_search=False):
        return build_llm(
            provider=self.config.provider, model=model, reasoning_effort=effort,
            timeout_seconds=self.config.timeout_seconds, web_search=web_search,
        )

    @cached_property
    def writing(self):
        return self._build(self.config.model, self.config.reasoning_effort)

    @cached_property
    def core(self):
        client = self._build(self.config.model, self.config.reasoning_effort)
        client.theorem_search_enabled = self.config.web_search_mode != "off"
        return client

    @cached_property
    def survey(self):
        return self._build(self.config.web_search_model, self.config.web_search_reasoning_effort,
                           web_search=self.config.web_search_mode != "off")

    @cached_property
    def director(self):
        effort = "none" if self.config.reasoning_effort == "none" else "low"
        return self._build(self.config.model, effort)
