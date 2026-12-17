"""Exercise package startup without loading models or connecting to services."""

import os
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

STARTUP = Path(__file__).resolve().parents[1] / "app" / "__init__.py"


class VercelCacheTests(unittest.TestCase):
    def test_vercel_redirects_downloads_before_model_import(self):
        with patch.dict(os.environ, {"VERCEL": "1", "HF_HOME": "/readonly"}, clear=True):
            runpy.run_path(str(STARTUP))
            for key in ("HF_HOME", "HF_HUB_CACHE", "HF_XET_CACHE", "HF_ASSETS_CACHE"):
                self.assertTrue(Path(os.environ[key]).is_relative_to("/tmp/carelink"))
            self.assertEqual(os.environ["HF_HUB_DISABLE_XET"], "1")

    def test_local_settings_are_preserved(self):
        settings = {"HF_HOME": "/local/cache", "HF_HUB_DISABLE_XET": "0"}
        with patch.dict(os.environ, settings, clear=True):
            runpy.run_path(str(STARTUP))
            self.assertEqual(dict(os.environ), settings)
