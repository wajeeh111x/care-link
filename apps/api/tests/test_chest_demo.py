from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.services import chest_demo as demo


def test_scope():
    cfg = SimpleNamespace(
        roboflow_api_key=SecretStr("fake"), roboflow_free_plan_confirmed=True
    )
    assert not demo.enabled(cfg, "pulmonology", "chest_xray")
    cfg.roboflow_chest_enabled = True
    assert demo.enabled(cfg, "pulmonology", "chest_xray")
    assert not demo.enabled(cfg, "radiology", "chest_xray")
    assert not demo.enabled(cfg, "pulmonology", "bone_xray")
    cfg.roboflow_free_plan_confirmed = False
    assert not demo.enabled(cfg, "pulmonology", "chest_xray")


def call(rows, status=200):
    def mock(req):
        assert str(req.url) == "https://classify.roboflow.com/pneumonia-3pr8g/3"
        assert req.headers["authorization"] == "Bearer fake"
        return httpx.Response(status, json={"predictions": rows})

    return demo.classify("YWJj", "fake", transport=httpx.MockTransport(mock))


def test_scores():
    scores = call(
        {"PNEUMONIA_BACTERIA": 0.2, "PNEUMONIA_BACTERIAL": {"confidence": 0.3}}
    ).predictions
    assert len(scores) == 2
    assert scores["PNEUMONIA_BACTERIAL"].confidence == 0.3
    assert (
        call([{"class": "NORMAL", "confidence": 0.4}]).predictions["NORMAL"].confidence
        == 0.4
    )


@pytest.mark.parametrize(
    "rows",
    [
        {},
        [],
        {"unknown": 0.8},
        {"NORMAL": True},
        {"NORMAL": -1},
        {"NORMAL": 1.1},
        {"NORMAL": "0.1"},
        [{"class": "NORMAL", "confidence": 0.1}] * 2,
    ],
)
def test_reject(rows):
    with pytest.raises(demo.Offline):
        call(rows)


@pytest.mark.parametrize(
    "status,error", [(429, demo.Busy), (401, demo.Offline), (500, demo.Offline)]
)
def test_errors(status, error):
    with pytest.raises(error):
        call({}, status)
