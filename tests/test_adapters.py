"""Adapter contract tests: request shape and response parsing without network."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bench.adapters.api import AzureSpeechAdapter, DeepgramAdapter, OpenAISpeechAdapter, OpenRouterAdapter
from bench.adapters.local_http import LocalHttpAdapter
from bench.types import AudioItem, ModelConfig


class _FakeResponse:
    def __init__(self, payload: dict, status: int = 200) -> None:
        self._payload = payload
        self.status_code = status
        self.headers: dict = {}

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class AdapterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.audio = Path(self.tmp.name) / "a.wav"
        self.audio.write_bytes(b"fake")
        self.item = AudioItem(id="a", path=str(self.audio), domain="test", consent="synthetic", duration_s=10.0)
        os.environ["TEST_KEY"] = "dummy"

    def tearDown(self) -> None:
        self.tmp.cleanup()
        os.environ.pop("TEST_KEY", None)

    def test_local_http(self) -> None:
        model = ModelConfig(id="m", kind="local_http", model="whisper", endpoint="http://127.0.0.1:9090")
        fake = _FakeResponse({"transcript": "привет", "rtf": 0.2, "peak_mb": 100})
        with patch("bench.adapters.local_http.requests.post", return_value=fake) as post:
            res = LocalHttpAdapter().transcribe(self.item, model)
        self.assertEqual(res.text, "привет")
        self.assertEqual(res.meta["peak_mb"], 100)
        self.assertEqual(post.call_args.kwargs["data"]["model"], "whisper")

    def test_deepgram(self) -> None:
        model = ModelConfig(id="dg", kind="api", adapter="deepgram", model="nova-3", api_key_env="TEST_KEY")
        fake = _FakeResponse({"results": {"channels": [{"alternatives": [{"transcript": "текст"}]}]}, "metadata": {}})
        with patch("bench.adapters.api.requests.post", return_value=fake) as post:
            res = DeepgramAdapter().transcribe(self.item, model)
        self.assertEqual(res.text, "текст")
        self.assertIn("Authorization", post.call_args.kwargs["headers"])

    def test_azure(self) -> None:
        model = ModelConfig(
            id="az", kind="api", adapter="azure_speech", model="fast",
            api_key_env="TEST_KEY", endpoint="https://example.cognitiveservices.azure.com",
        )
        fake = _FakeResponse({"phrases": [{"text": "раз"}, {"text": "два"}], "durationMilliseconds": 1000})
        with patch("bench.adapters.api.requests.post", return_value=fake) as post:
            res = AzureSpeechAdapter().transcribe(self.item, model)
        self.assertEqual(res.text, "раз два")
        self.assertIn("definition", post.call_args.kwargs["files"])

    def test_openai(self) -> None:
        model = ModelConfig(id="oa", kind="api", adapter="openai_speech", model="gpt-4o-transcribe", api_key_env="TEST_KEY")
        fake = _FakeResponse({"text": "ответ"})
        with patch("bench.adapters.api.requests.post", return_value=fake) as post:
            res = OpenAISpeechAdapter().transcribe(self.item, model)
        self.assertEqual(res.text, "ответ")
        self.assertEqual(post.call_args.kwargs["data"]["model"], "gpt-4o-transcribe")

    def test_openrouter(self) -> None:
        model = ModelConfig(id="or", kind="api", adapter="openrouter_speech", model="openai/whisper-large-v3", api_key_env="TEST_KEY")
        fake = _FakeResponse({"text": "ответ", "usage": {"cost": 0.001, "seconds": 10}})
        with patch("bench.adapters.api.requests.post", return_value=fake) as post:
            res = OpenRouterAdapter().transcribe(self.item, model)
        self.assertEqual(res.text, "ответ")
        self.assertEqual(res.meta["api_cost_usd"], 0.001)
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "openai/whisper-large-v3")
        self.assertIn("input_audio", body)


if __name__ == "__main__":
    unittest.main()
