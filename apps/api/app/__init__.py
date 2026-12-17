"""CareLink backend package."""

import os

# Hugging Face reads its settings at import time, before the first model load.
# Vercel's application directory and default home are read-only.
if os.environ.get("VERCEL") == "1":
    os.environ.update(
        HF_HOME="/tmp/carelink/huggingface",
        HF_HUB_CACHE="/tmp/carelink/huggingface/hub",
        HF_XET_CACHE="/tmp/carelink/huggingface/xet",
        HF_ASSETS_CACHE="/tmp/carelink/huggingface/assets",
        HF_HUB_DISABLE_XET="1",
    )
