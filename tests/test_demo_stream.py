"""Mount the real chat routers without loading a provider, database or PyTune configuration."""
import os
import sys
import unittest
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import APIRouter
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]


def isolated_main(production):
    config = SimpleNamespace(IS_PRODUCTION=production, USE_RATE_MIDDLEWARE=False,
                             ALLOWED_CORS_ORIGINS=[], RATE_MIDDLEWARE_RATE_LIMIT=1,
                             RATE_MIDDLEWARE_TIME_WINDOW=1, RATE_MIDDLEWARE_LOCK_TIME=1)
    modules = {
        "pytune_configuration.sync_config_singleton": SimpleNamespace(config=config, SimpleConfig=object),
        "pytune_auth_common.services.rate_middleware": SimpleNamespace(
            RateLimitMiddleware=Mock(), RateLimitConfig=Mock()),
        "simple_logger.logger": SimpleNamespace(get_logger=Mock(), SimpleLogger=object),
        "pytune_chat.models": SimpleNamespace(Role=Mock()),
        "pytune_chat.store": SimpleNamespace(append_message=AsyncMock(), get_conversation_history=AsyncMock()),
        "pytune_data.models": SimpleNamespace(UserContext=Mock()),
        "app.core.policy_loader": SimpleNamespace(load_policy_and_resolve=AsyncMock()),
    }
    for name in ("agent_launcher_router", "agents.piano_photos", "task_stream_router", "tts_router"):
        modules[f"app.routers.{name}"] = SimpleNamespace(router=APIRouter())
    with patch.dict(sys.modules, modules), patch.object(sys, "path", [str(ROOT), *sys.path]):
        return import_module("app.main")


class DemoStreamTests(unittest.TestCase):
    def check_stream(self, enabled, production, expected_status):
        with TemporaryDirectory() as audio, patch.dict(os.environ, TTS_AUDIO_DIR=audio, LOG_DIR=""):
            if enabled:
                os.environ["PYTUNE_ENABLE_DEMOS"] = "1"
            else:
                os.environ.pop("PYTUNE_ENABLE_DEMOS", None)
            main = isolated_main(production)
            timer = SimpleNamespace(sleep=AsyncMock())
            with patch.object(main.chat_router, "asyncio", timer), TestClient(main.app) as client:
                self.assertEqual(client.get("/").status_code, 200)
                self.assertIn("/ai/chat/message", main.app.openapi()["paths"])
                result = client.get("/ai/chat/stream")
                self.assertEqual(result.status_code, expected_status)
                if expected_status == 200:
                    self.assertIn("text/event-stream", result.headers["content-type"])
                    self.assertIn("data: [END]", result.text)

    def test_disabled_by_default(self):
        self.check_stream(enabled=False, production=False, expected_status=404)

    def test_enabled_in_development(self):
        self.check_stream(enabled=True, production=False, expected_status=200)

    def test_disabled_in_production(self):
        self.check_stream(enabled=True, production=True, expected_status=404)
