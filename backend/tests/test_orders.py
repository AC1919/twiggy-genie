
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_token():
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Hyderabad",
            "budget": 2000,
        },
    )

    assert response.status_code == 200
    return response.json()["token"]


def get_headers(token):
    return {"Authorization": f"Bearer {token}"}


def add_test_item(token):
    headers = get_headers(token)

    response = client.get(
        "/api/restaurants",
        headers=headers,
        params={"max_dish_price": 500},
    )

    assert response.status_code == 200

    selected_dish = None

    for restaurant in response.json()["restaurants"]:
        for dish in restaurant["matching_dishes"]:
            if dish["price"] <= 500:
                selected_dish = dish
                break

        if selected_dish:
            break

    assert selected_dish is not None, "No suitable test dish found"

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": selected_dish["id"],
            "quantity": 1,
        },
    )

    assert response.status_code == 200
    return headers


def create_test_order():
    token = create_token()
    headers = get_headers(token)

    add_test_item(token)

    preview = client.post(
        "/api/orders/preview",
        headers=headers,
    )

    assert preview.status_code == 200

    confirmation_id = preview.json()["confirmation_id"]

    placed = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": confirmation_id,
            "confirm_high_value": False,
        },
    )

    assert placed.status_code == 200

    return token, headers, placed.json()


def test_order_preview():
    token = create_token()
    headers = add_test_item(token)

    response = client.post(
        "/api/orders/preview",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["confirmation_id"]
    assert data["expires_in_seconds"] == 300
    assert data["subtotal"] > 0
    assert data["items"]


def test_order_preview_requires_nonempty_cart():
    token = create_token()

    response = client.post(
        "/api/orders/preview",
        headers=get_headers(token),
    )

    assert response.status_code == 400


def test_invalid_confirmation_rejected():
    token = create_token()

    response = client.post(
        "/api/orders/place",
        headers=get_headers(token),
        json={
            "confirmation_id": "invalid-confirmation-id-123456",
        },
    )

    assert response.status_code == 404


def test_successful_order_placement():
    token = create_token()
    headers = add_test_item(token)

    preview = client.post(
        "/api/orders/preview",
        headers=headers,
    )

    confirmation_id = preview.json()["confirmation_id"]

    response = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": confirmation_id,
            "confirm_high_value": False,
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "PLACED"
    assert response.json()["order_id"] is not None


def test_confirmation_id_cannot_be_reused():
    token = create_token()
    headers = add_test_item(token)

    preview = client.post(
        "/api/orders/preview",
        headers=headers,
    )

    confirmation_id = preview.json()["confirmation_id"]

    payload = {
        "confirmation_id": confirmation_id,
        "confirm_high_value": False,
    }

    first = client.post(
        "/api/orders/place",
        headers=headers,
        json=payload,
    )

    assert first.status_code == 200

    second = client.post(
        "/api/orders/place",
        headers=headers,
        json=payload,
    )

    assert second.status_code == 409


def test_cart_modification_invalidates_preview():
    token = create_token()
    headers = add_test_item(token)

    preview = client.post(
        "/api/orders/preview",
        headers=headers,
    )

    confirmation_id = preview.json()["confirmation_id"]

    cart = client.get(
        "/api/cart",
        headers=headers,
    ).json()

    item_id = cart["items"][0]["cart_item_id"]

    update = client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 2},
    )

    assert update.status_code == 200

    response = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": confirmation_id,
            "confirm_high_value": False,
        },
    )

    assert response.status_code == 409


def test_order_history():
    token, headers, order = create_test_order()

    response = client.get(
        "/api/orders",
        headers=headers,
    )

    assert response.status_code == 200

    order_ids = [
        item["order_id"]
        for item in response.json()["orders"]
    ]

    assert order["order_id"] in order_ids


def test_track_own_order():
    token, headers, order = create_test_order()

    response = client.get(
        f"/api/orders/{order['order_id']}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "PLACED"


def test_user_cannot_track_another_users_order():
    token1, headers1, order = create_test_order()

    token2 = create_token()
    headers2 = get_headers(token2)

    response = client.get(
        f"/api/orders/{order['order_id']}",
        headers=headers2,
    )

    assert response.status_code == 404


def test_cancel_placed_order():
    token, headers, order = create_test_order()

    response = client.post(
        f"/api/orders/{order['order_id']}/cancel",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_cannot_cancel_preparing_order():
    token, headers, order = create_test_order()
    order_id = order["order_id"]

    accepted = client.post(
        f"/api/orders/{order_id}/simulate-next-status",
        headers=headers,
    )

    assert accepted.status_code == 200
    assert accepted.json()["current_status"] == "ACCEPTED"

    preparing = client.post(
        f"/api/orders/{order_id}/simulate-next-status",
        headers=headers,
    )

    assert preparing.status_code == 200
    assert preparing.json()["current_status"] == "PREPARING"

    cancellation = client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers,
    )

    assert cancellation.status_code == 409
