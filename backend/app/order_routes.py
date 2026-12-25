
import hashlib
import hmac
import json
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .db import get_db
from .auth import get_current_user
from .models import (
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation,
)
from .cart_routes import (
    get_active_cart,
    get_cart_items,
    validate_dish_for_user,
)


router = APIRouter(prefix="/api/orders", tags=["Orders"])


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=20, max_length=200)
    confirm_high_value: bool = False


def utc_now():
    return datetime.now(timezone.utc)


def make_snapshot(cart_id: int, user_id: int, restaurant_id: str, rows):
    """Create a stable fingerprint of the cart contents."""
    items = [
        {
            "dish_id": cart_item.dish_id,
            "quantity": cart_item.quantity,
            "unit_price": cart_item.unit_price,
        }
        for cart_item, dish in rows
    ]

    items.sort(key=lambda item: item["dish_id"])

    snapshot = {
        "cart_id": cart_id,
        "user_id": user_id,
        "restaurant_id": restaurant_id,
        "items": items,
    }

    encoded = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def get_validated_cart(db: Session, user: User):
    cart = get_active_cart(db, user.id)

    if cart is None:
        raise HTTPException(400, "Your cart is empty")

    rows = get_cart_items(db, cart.id)

    if not rows:
        raise HTTPException(400, "Your cart is empty")

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == cart.restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(404, "Restaurant not found")

    if not restaurant.is_open:
        raise HTTPException(409, "Restaurant is currently closed")

    subtotal = 0
    items = []

    for cart_item, dish in rows:
        if dish.restaurant_id != restaurant.id:
            raise HTTPException(409, "Invalid restaurant in cart")

        validate_dish_for_user(dish, user)

        line_total = cart_item.unit_price * cart_item.quantity
        subtotal += line_total

        items.append({
            "dish_id": dish.id,
            "name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": cart_item.unit_price,
            "line_total": line_total,
        })

    if subtotal > user.budget:
        raise HTTPException(
            400,
            f"Order exceeds your budget of ₹{user.budget}",
        )

    return cart, restaurant, rows, subtotal, items


def serialize_order(db: Session, order: Order):
    items = db.query(OrderItem).filter(
        OrderItem.order_id == order.id
    ).all()

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == order.restaurant_id
    ).first()

    return {
        "order_id": order.id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else None,
        "status": order.status,
        "total_amount": order.total_amount,
        "created_at": order.created_at,
        "items": [
            {
                "dish_id": item.dish_id,
                "name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.quantity * item.unit_price,
            }
            for item in items
        ],
    }


@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart, restaurant, rows, subtotal, items = get_validated_cart(
        db, user
    )

    snapshot_hash = make_snapshot(
        cart.id,
        user.id,
        restaurant.id,
        rows,
    )

    confirmation_id = secrets.token_urlsafe(32)
    confirmation_hash = hashlib.sha256(
        confirmation_id.encode("utf-8")
    ).hexdigest()

    expires_at = utc_now() + timedelta(minutes=5)

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        confirmation_hash=confirmation_hash,
        snapshot_hash=snapshot_hash,
        expires_at=expires_at,
        used=False,
    )

    db.add(confirmation)
    db.commit()

    return {
        "message": "Order preview created. Explicit confirmation is required.",
        "confirmation_id": confirmation_id,
        "expires_in_seconds": 300,
        "expires_at": expires_at,
        "restaurant": restaurant.name,
        "items": items,
        "item_count": sum(item["quantity"] for item in items),
        "subtotal": subtotal,
        "budget": user.budget,
        "high_value_confirmation_required": subtotal > 2000,
    }


@router.post("/place")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    confirmation_hash = hashlib.sha256(
        request.confirmation_id.encode("utf-8")
    ).hexdigest()

    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_hash == confirmation_hash,
        OrderConfirmation.user_id == user.id,
    ).first()

    if confirmation is None:
        raise HTTPException(404, "Invalid confirmation ID")

    if confirmation.used:
        raise HTTPException(409, "This confirmation ID has already been used")

    expiry = confirmation.expires_at

    # SQLite may return a naive datetime even when timezone=True.
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= utc_now():
        raise HTTPException(410, "Confirmation ID has expired")

    cart, restaurant, rows, subtotal, items = get_validated_cart(
        db, user
    )

    if cart.id != confirmation.cart_id:
        raise HTTPException(
            409,
            "The cart has changed. Please preview your order again.",
        )

    current_snapshot = make_snapshot(
        cart.id,
        user.id,
        restaurant.id,
        rows,
    )

    if not hmac.compare_digest(
        current_snapshot,
        confirmation.snapshot_hash,
    ):
        raise HTTPException(
            409,
            "Your cart has changed. Please preview your order again.",
        )

    if subtotal > 2000 and not request.confirm_high_value:
        raise HTTPException(
            400,
            "This order exceeds ₹2,000. Additional explicit confirmation is required.",
        )

    try:
        # Atomically consume the confirmation ID.
        # Only one request can successfully change used=False to True.
        updated = db.query(OrderConfirmation).filter(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.used.is_(False),
        ).update(
            {OrderConfirmation.used: True},
            synchronize_session=False,
        )

        if updated != 1:
            db.rollback()
            raise HTTPException(
                409,
                "This confirmation ID has already been used",
            )

        order = Order(
            user_id=user.id,
            restaurant_id=restaurant.id,
            status="PLACED",
            total_amount=subtotal,
        )

        db.add(order)
        db.flush()

        for cart_item, dish in rows:
            db.add(OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                dish_name=dish.name,
                quantity=cart_item.quantity,
                unit_price=cart_item.unit_price,
            ))

        # Preserve the old cart and its items as an order record.
        cart.status = "ordered"

        db.commit()
        db.refresh(order)

        return {
            "message": "Order placed successfully",
            **serialize_order(db, order),
        }

    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise HTTPException(
            500,
            "Could not place your order. Please try again.",
        )


@router.get("")
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    orders = db.query(Order).filter(
        Order.user_id == user.id
    ).order_by(
        Order.created_at.desc()
    ).limit(50).all()

    return {
        "orders": [
            serialize_order(db, order)
            for order in orders
        ]
    }


@router.get("/{order_id}")
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id,
    ).first()

    if order is None:
        raise HTTPException(404, "Order not found")

    return serialize_order(db, order)


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id,
    ).first()

    if order is None:
        raise HTTPException(404, "Order not found")

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            409,
            f"Order cannot be cancelled when its status is {order.status}",
        )

    order.status = "CANCELLED"
    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully",
        **serialize_order(db, order),
    }

@router.post("/{order_id}/simulate-next-status")
def simulate_next_status(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Development/testing endpoint.
    Advance an order by exactly one lifecycle status.
    """

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id,
    ).first()

    if order is None:
        raise HTTPException(404, "Order not found")

    transitions = {
        "PLACED": "ACCEPTED",
        "ACCEPTED": "PREPARING",
        "PREPARING": "OUT_FOR_DELIVERY",
        "OUT_FOR_DELIVERY": "DELIVERED",
    }

    next_status = transitions.get(order.status)

    if next_status is None:
        raise HTTPException(
            409,
            f"Order cannot progress from status {order.status}",
        )

    order.status = next_status

    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully",
        "current_status": order.status,
        **serialize_order(db, order),
    }