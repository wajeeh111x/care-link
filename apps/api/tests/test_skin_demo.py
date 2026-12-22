from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.services import skin_demo as skin


def call(data, status=200):
    def mock(req):
        assert str(req.url) == "https://classify.roboflow.com/dermatology-prediction/7"
        assert req.headers["authorization"] == "Bearer fake"
        assert req.content == b"YWJj"
        return httpx.Response(status, json={"predictions": data})

    return skin.classify("YWJj", "fake", transport=httpx.MockTransport(mock))


def test_guard():
    cfg = SimpleNamespace(
        roboflow_api_key=SecretStr("test"), roboflow_free_plan_confirmed=True
    )
    assert not skin.enabled(cfg, "dermatology", "skin_photo")
    cfg.roboflow_skin_enabled = True
    assert skin.enabled(cfg, "dermatology", "skin_photo")
    assert not skin.enabled(cfg, "orthopedics", "skin_photo")
    assert not skin.enabled(cfg, "dermatology", "bone_xray")
    cfg.roboflow_free_plan_confirmed = False
    assert not skin.enabled(cfg, "dermatology", "skin_photo")


def test_independent():
    scores = call({label: {"confidence": 0.7} for label in skin.LABELS})
    assert scores.predictions["Akne"].confidence == 0.7
    assert len(scores.predictions) == 5


def test_numeric_and_case_insensitive_payload():
    scores = call({label.lower(): 0.7 for label in skin.LABELS})
    assert scores.predictions["Akne"].confidence == 0.7


@pytest.mark.parametrize(
    "bad",
    [
        {},
        [],
        {"new": {"confidence": 0.1}},
        {"Black": {"confidence": 2}},
        {"Basal": {"confidence": -1}},
        {"Akne": {"confidence": "0.5"}},
    ],
)
def test_invalid(bad):
    with pytest.raises(skin.Offline):
        call(bad)


@pytest.mark.parametrize(
    "status,error", [(429, skin.Busy), (401, skin.Offline), (500, skin.Offline)]
)
def test_errors(status, error):
    with pytest.raises(error):
        call({}, status)


def test_rows():
    data = [
        {"class": "akne", "confidence": 0.81},
        {"class": "Black", "confidence": 0.55},
    ]
    assert call(data).predictions["Akne"].confidence == 0.81
    assert (
        skin._classification([{"predictions": data}]).predictions["Black"].confidence
        == 0.55
    )


@pytest.mark.parametrize(
    "bad,reason",
    [
        (
            [{"class": "Akne", "confidence": 1}, {"class": "akne", "confidence": 0}],
            "duplicate_label",
        ),
        ([{"class": "secret-label", "confidence": 1}], "unknown_label"),
        ([{"class": "Akne", "confidence": True}], "invalid_score"),
        ([{}], "invalid_rows"),
        ([], "empty_predictions"),
    ],
)
def test_safe_errors(bad, reason, caplog):
    with pytest.raises(skin.InvalidPayload, match=reason):
        call(bad)
    assert reason in caplog.text
    assert "secret-label" not in caplog.text


@pytest.mark.parametrize("rows", [True, False])
def test_extra_scores(rows, caplog):
    data = {label.lower(): 0.42 for label in skin.LABELS}
    data["secret-label"] = 0.99
    if rows:
        data = [{"class": k, "confidence": v} for k, v in data.items()]
    result = call(data)
    assert result.predictions.keys() == skin.LABELS
    assert result.omitted_count == 1
    assert result.predictions["Akne"].confidence == 0.42
    assert "secret-label" not in result.model_dump_json() + caplog.text


@pytest.mark.parametrize(
    "extra", [{"x": 2}, {"akne": 0.5}, {"": 0.2}, {str(i): 0.2 for i in range(28)}]
)
def test_invalid_extras(extra):
    with pytest.raises(skin.InvalidPayload):
        call({label: 0.4 for label in skin.LABELS} | extra)


def test_missing_approved_with_extra():
    with pytest.raises(skin.InvalidPayload, match="unknown_label"):
        call({"Black": 0.3, "secret-label": 0.8})
