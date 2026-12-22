from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.services import fracture_demo as demo


def test_scope():
    cfg = SimpleNamespace(
        roboflow_api_key=SecretStr("test"), roboflow_free_plan_confirmed=False
    )
    assert not demo.enabled(cfg, "orthopedics", "bone_xray")
    cfg.roboflow_free_plan_confirmed = True
    assert demo.enabled(cfg, "orthopedics", "bone_xray")
    assert not demo.enabled(cfg, "dermatology", "bone_xray")
    assert not demo.enabled(cfg, "orthopedics", "skin_photo")
    cfg.roboflow_api_key = SecretStr("")
    assert not demo.enabled(cfg, "orthopedics", "bone_xray")


def call(predictions, status=200):
    def mock(req):
        assert str(req.url) == "https://serverless.roboflow.com/bone-fracture-tn84w/1"
        assert req.headers["authorization"] == "Bearer key"
        assert req.content == b"YWJj"
        return httpx.Response(
            status,
            json={"image": {"width": 300, "height": 200}, "predictions": predictions},
        )

    return demo.detect("YWJj", "key", transport=httpx.MockTransport(mock))


BOX = {
    "x": 120,
    "y": 94,
    "width": 30,
    "height": 50,
    "confidence": 0.72,
    "class": "Fracture",
}


def test_box():
    assert call([BOX]).model_dump()["predictions"][0]["label"] == "Fracture"
    assert call([]).predictions == []


@pytest.mark.parametrize(
    "bad", [{"confidence": 2}, {"x": 301}, {"width": 0}, {"class": ""}]
)
def test_bad(bad):
    with pytest.raises(demo.Offline):
        call([BOX | bad])


@pytest.mark.parametrize(
    "status,error", [(429, demo.Busy), (403, demo.Offline), (500, demo.Offline)]
)
def test_limits(status, error):
    with pytest.raises(error):
        call([], status)
