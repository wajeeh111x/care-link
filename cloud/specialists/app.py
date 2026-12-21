"""Deploy only on a free Gradio ZeroGPU Space. Never import on the API server."""

import base64
import hashlib
import hmac
import io
import json
import os
import re
import time

import gradio as gr
import spaces
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

SECRET = os.environ["SPECIALIST_SECRET"].encode()
if len(SECRET) < 32:
    raise RuntimeError("Set a shared secret of at least 32 random characters")
MODELS = {}


def install(kind, repo, variable, count):
    revision = os.getenv(variable, "")
    if not revision:
        return
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise RuntimeError("Use an immutable commit")
    processor = AutoImageProcessor.from_pretrained(
        repo, revision=revision, trust_remote_code=False
    )
    model = (
        AutoModelForImageClassification.from_pretrained(
            repo, revision=revision, trust_remote_code=False, use_safetensors=True
        )
        .eval()
        .to("cuda")
    )
    labels = [model.config.id2label[i] for i in range(model.config.num_labels)]
    if (
        len(set(labels)) != count
        or len(labels) != count
        or any(re.fullmatch(r"(?i)(label[_ ]?)?\d+", label) for label in labels)
    ):
        raise RuntimeError("Review class labels before enabling this model")
    MODELS[kind] = (repo, revision, processor, model, labels)


install("bone_xray", "prithivMLmods/Bone-Fracture-Detection", "FRACTURE_REVISION", 2)
install("skin_photo", "Anwarkh1/Skin_Cancer-Image_Classification", "LESION_REVISION", 7)
if not MODELS:
    raise RuntimeError("Configure at least one model revision")


@spaces.GPU(duration=10)
def score(kind, image):
    repo, revision, processor, model, labels = MODELS[kind]
    with torch.inference_mode():
        batch = processor(images=image, return_tensors="pt").to("cuda")
        values = model(**batch).logits[0].float().softmax(-1).cpu().tolist()
    return {
        "model": repo,
        "revision": revision,
        "scores": dict(zip(labels, values, strict=True)),
    }


def classify(payload, signature):
    if len(payload) > 3000000 or not hmac.compare_digest(
        hmac.new(SECRET, payload.encode(), hashlib.sha256).hexdigest(), signature
    ):
        raise gr.Error("Rejected")
    timestamp, kind, revision, data = json.loads(payload)
    if (
        abs(time.time() - timestamp) > 90
        or kind not in MODELS
        or MODELS[kind][1] != revision
    ):
        raise gr.Error("Invalid request")
    with Image.open(
        io.BytesIO(base64.b64decode(data, validate=True)), formats=["JPEG"]
    ) as image:
        if max(image.size) > 1024:
            raise gr.Error("Invalid size")
        return score(kind, image.convert("RGB"))


if __name__ == "__main__":
    with gr.Blocks() as demo:
        gr.Markdown("Synthetic research only. Signed requests from CareLink.")
        payload = gr.Textbox(visible=False)
        signature = gr.Textbox(visible=False)
        out = gr.JSON()
        gr.Button("Submit", visible=False).click(
            classify, [payload, signature], out, api_name="classify"
        )
    demo.queue(max_size=4).launch()
