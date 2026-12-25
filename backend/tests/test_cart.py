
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


def get_headers():
    return {"Authorization": f"Bearer {create_token()}"}


def get_available_dish(token):
    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
        params={"max_dish_price": 500},
    )

    assert response.status_code == 200

    for restaurant in response.json()["restaurants"]:
        for dish in restaurant["matching_dishes"]:
            if dish["price"] <= 500:
                return restaurant, dish

    raise AssertionError("No suitable dish found for cart testing")


def test_add_item_to_cart():
    token = create_token()
    restaurant, dish = get_available_dish(token)

    response = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish["id"], "quantity": 1},
    )

    assert response.status_code == 200
    assert response.json()["item_count"] >= 1


def test_view_cart():
    token = create_token()
    response = client.get(
        "/api/cart",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert "items" in response.json()
    assert "subtotal" in response.json()


def test_add_invalid_quantity():
    token = create_token()
    _, dish = get_available_dish(token)

    response = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish["id"], "quantity": 0},
    )

    assert response.status_code == 422


def test_add_quantity_above_limit():
    token = create_token()
    _, dish = get_available_dish(token)

    response = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish["id"], "quantity": 21},
    )

    assert response.status_code == 422


def test_cart_requires_authentication():
    response = client.get("/api/cart")

    assert response.status_code == 401

def test_update_cart_item_quantity():
    token = create_token()
    _, dish = get_available_dish(token)
    headers = {"Authorization": f"Bearer {token}"}

    added = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": dish["id"], "quantity": 1},
    )
    assert added.status_code == 200

    cart = client.get("/api/cart", headers=headers).json()
    item_id = cart["items"][0]["cart_item_id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 2},
    )

    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["quantity"] == 2


def test_remove_cart_item():
    token = create_token()
    _, dish = get_available_dish(token)
    headers = {"Authorization": f"Bearer {token}"}

    client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": dish["id"], "quantity": 1},
    )

    cart = client.get("/api/cart", headers=headers).json()
    item_id = cart["items"][0]["cart_item_id"]

    response = client.delete(
        f"/api/cart/items/{item_id}",
        headers=headers,
    )

    assert response.status_code == 200


def test_clear_cart():
    token = create_token()
    _, dish = get_available_dish(token)
    headers = {"Authorization": f"Bearer {token}"}

    client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": dish["id"], "quantity": 1},
    )

    response = client.delete("/api/cart", headers=headers)

    assert response.status_code == 200

    cart = client.get("/api/cart", headers=headers).json()
    assert cart["items"] == []


def test_update_cart_rejects_invalid_quantity():
    token = create_token()
    _, dish = get_available_dish(token)
    headers = {"Authorization": f"Bearer {token}"}

    client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": dish["id"], "quantity": 1},
    )

    cart = client.get("/api/cart", headers=headers).json()
    item_id = cart["items"][0]["cart_item_id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 0},
    )

    assert response.status_code == 422


def test_user_cannot_remove_another_users_cart_item():
    token1 = create_token()
    token2 = create_token()

    _, dish = get_available_dish(token1)

    headers1 = {"Authorization": f"Bearer {token1}"}
    headers2 = {"Authorization": f"Bearer {token2}"}

    client.post(
        "/api/cart/items",
        headers=headers1,
        json={"dish_id": dish["id"], "quantity": 1},
    )

    cart = client.get("/api/cart", headers=headers1).json()
    item_id = cart["items"][0]["cart_item_id"]

    response = client.delete(
        f"/api/cart/items/{item_id}",
        headers=headers2,
    )

    assert response.status_code in (403, 404)
