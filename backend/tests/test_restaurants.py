
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_token():
    response = client.post("/api/eval/token", json={
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 300,
    })

    assert response.status_code == 200
    return response.json()["token"]


def test_restaurant_search_enforces_safety():
    token = create_token()

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
        params={
            "max_dish_price": 300,
            "max_spice": 3,
            "delivery_lat": 13.04221,
            "delivery_lng": 77.61355,
        },
    )

    assert response.status_code == 200

    data = response.json()

    for restaurant in data["restaurants"]:
        assert restaurant["is_open"] is True
        assert restaurant["delivery_eta_minutes"] is not None

        for dish in restaurant["matching_dishes"]:
            assert dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]
            assert dish["price"] <= 300
            assert dish["spice_level"] <= 3


def test_eta_filter_requires_delivery_coordinates():
    token = create_token()

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
        params={"max_eta": 30},
    )

    assert response.status_code == 422


def test_menu_excludes_unsafe_dishes():
    token = create_token()

    response = client.get(
        "/api/restaurants/R001/menu",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    for dish in response.json()["dishes"]:
        assert dish["veg_type"] == "veg"
        assert "peanut" not in dish["allergens"]
