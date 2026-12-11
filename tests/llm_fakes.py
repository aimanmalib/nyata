"""A stand-in for the Anthropic client that answers from recorded tool input (CI never calls the model)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any


class FakeClient:
    def __init__(
        self,
        raw: dict[str, Any] | None = None,
        *,
        error: Exception | None = None,
        stop_reason: str = "tool_use",
        tokens: tuple[int, int] = (1200, 300),
    ):
        self.raw, self.error, self.stop_reason, self.tokens = raw, error, stop_reason, tokens
        self.calls: list[dict[str, Any]] = []
        self.messages = self

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        name = kwargs["tools"][0]["name"]
        content = [] if self.raw is None else [SimpleNamespace(type="tool_use", name=name, input=self.raw)]
        return SimpleNamespace(
            content=content,
            stop_reason=self.stop_reason,
            usage=SimpleNamespace(input_tokens=self.tokens[0], output_tokens=self.tokens[1]),
        )


class ExplodingClient:
    """Fails the test if the code reaches the model when it should not."""

    def __init__(self) -> None:
        self.messages = self

    def create(self, **kwargs: Any) -> None:
        raise AssertionError("the model must not be called here")
