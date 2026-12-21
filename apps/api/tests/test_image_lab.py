import base64
import io
import json

import httpx
import pytest
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from app.services import image_lab as lab


def test_supported_image_modalities_include_orthopedics():
    assert "bone_xray" in lab.MODALITIES


def test_clean():
    buf = io.BytesIO()
    info = PngInfo()
    info.add_text("Comment", "private-marker")
    Image.new("RGB", (1200, 50)).save(buf, "PNG", pnginfo=info)
    raw = buf.getvalue()
    encoded = base64.b64decode(lab.clean_image(raw, "image/png"))
    assert b"private-marker" not in encoded
    assert Image.open(io.BytesIO(encoded)).width == 1024
    for bad in [raw, b"x", bytes(2000001)]:
        with pytest.raises(ValueError):
            lab.clean_image(bad, "image/jpeg")


def test_response():
    fields = dict(palette="color", brightness="dark", sharpness="sharp", framing="centered")

    def mock(request):
        assert json.loads(request.content)["model"] == lab.MODEL
        message = {"content": json.dumps(fields)}
        return httpx.Response(200, json={"model": lab.MODEL, "choices": [{"message": message}]})

    transport = httpx.MockTransport(mock)
    assert lab.analyze("test", "fake", transport=transport).palette == "color"
    fields["diagnosis"] = "unsupported"
    with pytest.raises(lab.Offline):
        lab.analyze("test", "fake", transport=transport)


@pytest.mark.parametrize("status,error", [(429, lab.Busy), (500, lab.Offline), (401, lab.Offline)])
def test_failure(status, error):
    with pytest.raises(error):
        lab.analyze("test", "fake", transport=httpx.MockTransport(lambda _: httpx.Response(status)))
