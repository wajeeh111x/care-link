"""Metadata only. Never imports a model or downloads weights."""

import re
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.specialists import MODELS


def inspect_repo(repo, count):
    base = "https://huggingface.co"
    with httpx.Client(trust_env=False, timeout=15, follow_redirects=True) as client:
        info = client.get(f"{base}/api/models/{repo}").raise_for_status().json()
        rev = info["sha"]
        if not re.fullmatch("[a-f0-9]{40}", rev):
            raise ValueError("revision")
        files = {item["rfilename"] for item in info["siblings"]}
        if (
            not {"model.safetensors", "preprocessor_config.json", "config.json"}
            <= files
        ):
            raise ValueError("missing model files")
        if info["cardData"]["license"] != "apache-2.0":
            raise ValueError("check license")
        config = (
            client.get(f"{base}/{repo}/resolve/{rev}/config.json")
            .raise_for_status()
            .json()
        )
        labels = [config["id2label"][str(i)] for i in range(count)]
        if (
            len(config["id2label"]) != count
            or len(set(labels)) != count
            or any(
                not re.fullmatch(r"[\w .(),/+:-]{1,100}", label)
                or re.fullmatch(r"(?i)(label[_ ]?)?\d+", label)
                for label in labels
            )
        ):
            raise ValueError("check label mapping")
        print(repo, ascii(labels))
        return rev


if __name__ == "__main__":
    failed = False
    for _, repo, variable, count in MODELS.values():
        try:
            revision = inspect_repo(repo, count)
            print(f"{variable.upper()}={revision}")
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as error:
            print(repo, "unverified, leave disabled", type(error).__name__)
            failed = True
    sys.exit(int(failed))
