"""Adapter factory."""
from __future__ import annotations

from ..types import ModelConfig
from .base import Adapter


def build_adapter(model: ModelConfig) -> Adapter:
    if model.kind == "mock":
        from .mock import MockAdapter

        return MockAdapter(noise=float(model.options.get("noise", 0.0)))
    if model.kind == "local_http":
        from .local_http import LocalHttpAdapter

        return LocalHttpAdapter()
    if model.kind == "api":
        from .api import build_api_adapter

        return build_api_adapter(model.adapter)
    raise ValueError(f"unknown model kind: {model.kind}")
