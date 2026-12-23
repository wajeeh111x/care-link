from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.services import retina_demo as demo


def test_scope():
    cfg = SimpleNamespace(
        roboflow_api_key=SecretStr("fake"), roboflow_free_plan_confirmed=True
    )
    assert not demo.enabled(cfg, "ophthalmology", "fundus_photo")
    cfg.roboflow_retina_enabled = True
    assert demo.enabled(cfg, "ophthalmology", "fundus_photo")
    assert not demo.enabled(cfg, "radiology", "fundus_photo")
    assert not demo.enabled(cfg, "ophthalmology", "bone_xray")
    cfg.roboflow_free_plan_confirmed = False
    assert not demo.enabled(cfg, "ophthalmology", "fundus_photo")


def call(rows, status=200):
    def mock(req):
        assert (
            str(req.url) == "https://classify.roboflow.com/diabetic-retinopathy-gmqiq/2"
        )
        assert req.headers["authorization"] == "Bearer fake"
        return httpx.Response(status, json={"predictions": rows})

    return demo.classify("YWJj", "fake", transport=httpx.MockTransport(mock))


def test_scores():
    scores = call({"Mild": 0.2, "Moderate": {"confidence": 0.3}}).predictions
    assert len(scores) == 2
    assert scores["Moderate"].confidence == 0.3
    assert (
        call([{"class": "No_DR", "confidence": 0.4}]).predictions["No_DR"].confidence
        == 0.4
    )


@pytest.mark.parametrize(
    "rows",
    [
        {},
        [],
        {"unknown": 0.8},
        {"No_DR": True},
        {"No_DR": -1},
        {"No_DR": 1.1},
        {"No_DR": "0.1"},
        [{"class": "No_DR", "confidence": 0.1}] * 2,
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


def test_normalized_labels():
    assert set(call({" MILD ": 0.42, "MODERATE": 0.21}).predictions) == {
        "Mild",
        "Moderate",
    }


@pytest.mark.parametrize(
    "rows,code",
    [
        ([], "empty_predictions"),
        (None, "missing_predictions"),
        ([1], "invalid_rows"),
        ({"No_DR": 2}, "invalid_score"),
        ({"sensitive": 0.7}, "unknown_label"),
        ({"No_DR": 0.2, "NO_DR": 0.7}, "duplicate_label"),
        ([{}] * 6, "extra_classes"),
        ([{}], "invalid_label"),
    ],
)
def test_safe_failure(rows, code):
    with pytest.raises(demo.InvalidResponse) as err:
        call(rows)
    assert str(err.value) == code


def test_complete_set_and_cross_model_rejection():
    assert set(call({key: 0.2 for key in demo.LABELS}).predictions) == demo.LABELS
    with pytest.raises(demo.InvalidResponse, match="unknown_label"):
        call({"NORMAL": 0.75})


def test_publisher_labels():
    assert demo.LABELS == {"No_DR", "Mild", "Moderate", "Severe", "Proliferate_DR"}
    result = call([{"class": " proliferate_dr ", "confidence": 0.61}])
    assert result.model_dump() == {
        "predictions": {"Proliferate_DR": {"confidence": 0.61}}
    }


def test_missing_key():
    cfg = SimpleNamespace(
        roboflow_api_key=SecretStr("  "),
        roboflow_retina_enabled=True,
        roboflow_free_plan_confirmed=True,
    )
    assert not demo.enabled(cfg, "ophthalmology", "fundus_photo")
