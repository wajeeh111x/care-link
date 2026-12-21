import hashlib
import hmac
import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.services import specialists as lab

cfg = SimpleNamespace(
    specialist_free_space="example-demo",
    specialist_secret=SecretStr("k" * 40),
    fracture_revision="a" * 40,
    lesion_revision="b" * 40,
)


@pytest.mark.parametrize("kind", ["skin_photo", "bone_xray"])
def test_cloud(kind):
    field, model, attr, count = lab.MODELS[kind]

    def respond(req):
        if req.method == "POST":
            payload, sig = json.loads(req.content)["data"]
            assert (
                sig == hmac.new(b"k" * 40, payload.encode(), hashlib.sha256).hexdigest()
            )
            assert json.loads(payload)[1:] == [kind, getattr(cfg, attr), "sample"]
            return httpx.Response(200, json={"event_id": "ok"})
        result = {
            "model": model,
            "revision": getattr(cfg, attr),
            "scores": {chr(65 + i): 1 / count for i in range(count)},
        }
        return httpx.Response(
            200,
            text="event: heartbeat\ndata: null\n\nevent: complete\ndata: "
            + json.dumps([result])
            + "\n\n",
        )

    assert (
        lab.classify(
            cfg, field, kind, "sample", transport=httpx.MockTransport(respond)
        ).model
        == model
    )


@pytest.mark.parametrize(
    "scores", [{"a": -1, "b": 2}, {"a": 0.1, "b": 0.1}, {"LABEL_1": 1, "a": 0}]
)
def test_invalid_scores(scores):
    with pytest.raises(lab.Offline):
        lab.validate({"model": "m", "revision": "r", "scores": scores}, "m", "r", 2)


def test_reject_mismatch():
    assert not lab.configured(cfg, "orthopedics", "skin_photo")
    assert not lab.configured(cfg, "dermatology", "bone_xray")
    assert not lab.configured(cfg, "neurology", "unknown")
    with pytest.raises(lab.Offline):
        lab.validate(
            {"model": "m", "revision": "old", "scores": {"a": 0, "b": 1}}, "m", "new", 2
        )


@pytest.mark.parametrize(
    "status,error", [(429, lab.Busy), (503, lab.Offline), (200, lab.Offline)]
)
def test_failure(status, error):
    with pytest.raises(error):
        lab.classify(
            cfg,
            "orthopedics",
            "bone_xray",
            "sample",
            transport=httpx.MockTransport(lambda _: httpx.Response(status, json={})),
        )
