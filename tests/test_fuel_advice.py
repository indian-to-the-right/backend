"""給油判定 API のテスト。DB も Google Maps も使わない。

ステップごとに実行する: uv run pytest tests/test_fuel_advice.py -k step1
"""

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)
URL = "/v1/routes/fuel-advice"


def make_input(**changes):
    """正しい入力を作る。変えたい項目だけ引数で渡す。"""
    return {
        "current_location": {"latitude": 37.483, "longitude": 138.801},
        "remaining_polyline": "w{wcFgqdnYwaLfpZ",
        "remaining_distance_m": 16500,
        **changes,
    }


def test_step1_api_responds():
    response = client.post(URL, json=make_input())

    assert response.status_code == 200
    assert response.json() == {"status": "unknown", "reserve_m": 10000, "stations": []}


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"remaining_distance_m": -1}, id="negative-distance"),
        pytest.param({"remaining_range_m": -1}, id="negative-range"),
        pytest.param({"reserve_m": -1}, id="negative-reserve"),
        pytest.param({"remaining_distance_m": "遠い"}, id="distance-not-number"),
        pytest.param({"remaining_polyline": "abc"}, id="short-polyline"),
        pytest.param(
            {"current_location": {"latitude": 91, "longitude": 138}}, id="bad-latitude"
        ),
        pytest.param({"typo": 1}, id="unknown-field"),
    ],
)
def test_step2_invalid_input_is_rejected(changes):
    assert client.post(URL, json=make_input(**changes)).status_code == 422


def test_step2_distance_is_required():
    body = make_input()
    del body["remaining_distance_m"]

    assert client.post(URL, json=body).status_code == 422


# 残り 16,500 m + 余裕 10,000 m = 26,500 m が境目
CASES = [
    pytest.param(None, "unknown", id="no-range"),
    pytest.param(0, "refuel_suggested", id="zero-range"),
    pytest.param(26499, "refuel_suggested", id="1m-short"),
    pytest.param(26500, "within_range", id="exactly-enough"),
    pytest.param(26501, "within_range", id="1m-extra"),
]


@pytest.mark.parametrize(("remaining_range_m", "expected"), CASES)
def test_step3_judge_fuel(remaining_range_m, expected):
    from routers.fuel import judge_fuel

    result = judge_fuel(
        remaining_distance_m=16500,
        reserve_m=10000,
        remaining_range_m=remaining_range_m,
    )

    assert result == expected


@pytest.mark.parametrize(("remaining_range_m", "expected"), CASES)
def test_step4_api_returns_judgement(remaining_range_m, expected):
    body = make_input()
    if remaining_range_m is not None:
        body["remaining_range_m"] = remaining_range_m

    assert client.post(URL, json=body).json()["status"] == expected


def test_step4_reserve_can_be_changed():
    body = make_input(reserve_m=0, remaining_range_m=16500)

    assert client.post(URL, json=body).json() == {
        "status": "within_range",
        "reserve_m": 0,
        "stations": [],
    }


def test_step4_response_shape_is_documented():
    operation = app.openapi()["paths"][URL]["post"]
    schema = operation["responses"]["200"]["content"]["application/json"]["schema"]

    assert schema.get("$ref", "").endswith("/FuelAdvice")
