from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.services import brain_demo as demo


def test_scope():
    cfg = SimpleNamespace(
        roboflow_api_key=SecretStr("fake"), roboflow_free_plan_confirmed=True
    )
    assert not demo.enabled(cfg, "neurology", "brain_mri_with_prompt")
    cfg.roboflow_brain_enabled = True
    assert demo.enabled(cfg, "neurology", "brain_mri_with_prompt")
    assert not demo.enabled(cfg, "radiology", "brain_mri_with_prompt")
    assert not demo.enabled(cfg, "neurology", "bone_xray")
    cfg.roboflow_free_plan_confirmed = False
    assert not demo.enabled(cfg, "neurology", "brain_mri_with_prompt")


def call(rows, status=200):
    def mock(req):
        assert str(req.url) == "https://classify.roboflow.com/brain-tumor-1fz61/1"
        assert req.headers["authorization"] == "Bearer fake"
        return httpx.Response(status, json={"predictions": rows})

    return demo.classify("YWJj", "fake", transport=httpx.MockTransport(mock))


def test_scores():
    scores = call(
        {"glioma_tumor": 0.2, "meningioma_tumor": {"confidence": 0.3}}
    ).predictions
    assert len(scores) == 2
    assert scores["meningioma_tumor"].confidence == 0.3
    assert (
        call([{"class": "no_tumor", "confidence": 0.4}])
        .predictions["no_tumor"]
        .confidence
        == 0.4
    )


@pytest.mark.parametrize(
    "rows",
    [
        {},
        [],
        {"unknown": 0.8},
        {"no_tumor": True},
        {"no_tumor": -1},
        {"no_tumor": 1.1},
        {"no_tumor": "0.1"},
        [{"class": "no_tumor", "confidence": 0.1}] * 2,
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
    assert set(
        call({" GLIOMA_TUMOR ": 0.42, "MENINGIOMA_TUMOR": 0.21}).predictions
    ) == {"glioma_tumor", "meningioma_tumor"}


@pytest.mark.parametrize(
    "rows,code",
    [
        ([], "empty_predictions"),
        (None, "missing_predictions"),
        ([1], "invalid_rows"),
        ({"no_tumor": 2}, "invalid_score"),
        ({"sensitive": 0.7}, "unknown_label"),
        ({"no_tumor": 0.2, "NO_TUMOR": 0.7}, "duplicate_label"),
        ([{}] * 5, "extra_classes"),
        ([{}], "invalid_label"),
    ],
)
def test_safe_failure(rows, code):
    with pytest.raises(demo.InvalidResponse) as err:
        call(rows)
    assert str(err.value) == code


def test_complete_set_and_cross_model_rejection():
    assert set(call({key: 0.25 for key in demo.LABELS}).predictions) == demo.LABELS
    with pytest.raises(demo.InvalidResponse, match="unknown_label"):
        call({"NORMAL": 0.75})
