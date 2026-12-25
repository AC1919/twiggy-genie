
from contextvars import ContextVar
from typing import Any

from mcp.server import MCPServer
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from .auth import hash_token
from .db import SessionLocal
from .models import AccessToken, Dish, User, Restaurant
from .restaurant_routes import (
    get_safe_dishes,
    calculate_distance_km,
    calculate_delivery_eta,
)
from fastapi import HTTPException
from .models import User, Dish, Restaurant, Cart, CartItem
from .cart_routes import (
    get_active_cart,
    validate_dish_for_user,
    get_cart_items,
    serialize_cart,
)
import hashlib
import secrets
from datetime import timedelta

#from .models import OrderConfirmation
from .order_routes import (
    get_validated_cart,
    make_snapshot,
    utc_now,
)
import hmac
from datetime import timezone

from .models import Order, OrderItem, OrderConfirmation
from .order_routes import serialize_order
# The authenticated user is set for each incoming MCP HTTP request.
current_mcp_user_id: ContextVar[int | None] = ContextVar(
    "current_mcp_user_id",
    default=None,
)


class MCPBearerAuth:
    """Validate the existing Twiggy bearer token on every MCP request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode()

        if not authorization.lower().startswith("bearer "):
            response = JSONResponse(
                {"detail": "Bearer token required"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        raw_token = authorization[7:].strip()

        if not raw_token:
            response = JSONResponse(
                {"detail": "Bearer token required"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        db = SessionLocal()

        try:
            token_record = db.query(AccessToken).filter(
                AccessToken.token_hash == hash_token(raw_token)
            ).first()

            if token_record is None:
                response = JSONResponse(
                    {"detail": "Invalid bearer token"},
                    status_code=401,
                )
                await response(scope, receive, send)
                return

            user = db.query(User).filter(
                User.id == token_record.user_id
            ).first()

            if user is None:
                response = JSONResponse(
                    {"detail": "Token user no longer exists"},
                    status_code=401,
                )
                await response(scope, receive, send)
                return

            user_id = user.id

        finally:
            db.close()

        context_token = current_mcp_user_id.set(user_id)

        try:
            await self.app(scope, receive, send)
        finally:
            current_mcp_user_id.reset(context_token)


mcp = MCPServer("Twiggy Genie")


@mcp.tool()
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    max_dish_price: int | None = None,
    min_restaurant_rating: float | None = None,
    min_dish_rating: float | None = None,
    max_spice: int | None = None,
    delivery_lat: float | None = None,
    delivery_lng: float | None = None,
    max_eta: int | None = None,
) -> dict[str, Any]:
    """
    Search open restaurants using the authenticated user's city,
    dietary restrictions and allergen profile.

    Only restaurants with matching safe dishes are returned.
    """

    user_id = current_mcp_user_id.get()

    if user_id is None:
        raise ValueError("Authentication required")

    if (delivery_lat is None) != (delivery_lng is None):
        raise ValueError(
            "Provide both delivery_lat and delivery_lng"
        )

    if max_eta is not None and delivery_lat is None:
        raise ValueError(
            "Delivery coordinates are required for ETA filtering"
        )

    db: Session = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            raise ValueError("Authenticated user not found")

        selected_city = city or user.city

        query = db.query(Restaurant).filter(
            Restaurant.city.ilike(selected_city),
            Restaurant.is_open.is_(True),
        )

        if cuisine:
            query = query.filter(
                Restaurant.cuisine.ilike(cuisine)
            )

        if min_restaurant_rating is not None:
            query = query.filter(
                Restaurant.rating >= min_restaurant_rating
            )

        restaurants = query.all()
        results = []

        for restaurant in restaurants:
            safe_dishes = get_safe_dishes(
                db=db,
                restaurant_id=restaurant.id,
                user=user,
                max_price=max_dish_price,
                min_rating=min_dish_rating,
                max_spice=max_spice,
            )

            if not safe_dishes:
                continue

            distance_km = None
            eta = None

            if delivery_lat is not None:
                distance_km = calculate_distance_km(
                    delivery_lat,
                    delivery_lng,
                    restaurant.lat,
                    restaurant.lng,
                )

                eta = min(
                    calculate_delivery_eta(
                        dish.prep_minutes,
                        distance_km,
                    )
                    for dish in safe_dishes
                )

                if max_eta is not None and eta > max_eta:
                    continue

            results.append({
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "distance_km": (
                    round(distance_km, 2)
                    if distance_km is not None else None
                ),
                "delivery_eta_minutes": eta,
                "matching_dishes": [
                    {
                        "id": dish.id,
                        "name": dish.name,
                        "veg_type": dish.veg_type,
                        "price": dish.price,
                        "spice_level": dish.spice_level,
                        "allergens": dish.allergens,
                        "rating": dish.rating,
                    }
                    for dish in safe_dishes[:10]
                ],
            })

        return {
            "count": len(results),
            "city": selected_city,
            "restaurants": results,
        }

    finally:
        db.close()


@mcp.tool()
def get_menu(restaurant_id: str) -> dict[str, Any]:
    """
    Get the menu of a restaurant.

    Only dishes compatible with the authenticated user's
    dietary preferences and allergen restrictions are returned.
    """

    user_id = current_mcp_user_id.get()

    if user_id is None:
        raise ValueError("Authentication required")

    db: Session = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            raise ValueError("Authenticated user not found")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        if restaurant is None:
            return {
                "success": False,
                "message": "Restaurant not found",
                "restaurant_id": restaurant_id,
            }

        safe_dishes = get_safe_dishes(
            db=db,
            restaurant_id=restaurant.id,
            user=user,
        )

        return {
            "success": True,
            "restaurant": {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
            },
            "dietary_profile": user.diet,
            "allergens_excluded": user.allergens,
            "menu_count": len(safe_dishes),
            "menu": [
    {
        "id": dish.id,
        "name": dish.name,
        "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly,
        "price": dish.price,
        "rating": dish.rating,
        "spice_level": dish.spice_level,
        "prep_minutes": dish.prep_minutes,
        "allergens": dish.allergens,
    }
    for dish in safe_dishes
],
        }

    finally:
        db.close()
@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1):
    """Add a dish to the authenticated user's active cart."""

    user_id = current_mcp_user_id.get()

    if user_id is None:
        return {
            "success": False,
            "error": "Authentication required",
        }

    db = SessionLocal()

    try:
        # Validate quantity
        if quantity < 1 or quantity > 20:
            return {
                "success": False,
                "error": "Quantity must be between 1 and 20",
            }

        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return {
                "success": False,
                "error": "User not found",
            }

        dish = db.query(Dish).filter(
            Dish.id == dish_id
        ).first()

        if dish is None:
            return {
                "success": False,
                "error": "Dish not found",
            }

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if restaurant is None:
            return {
                "success": False,
                "error": "Restaurant not found",
            }

        if not restaurant.is_open:
            return {
                "success": False,
                "error": "Restaurant is currently closed",
            }

        # Reuse existing dietary and allergen validation
        validate_dish_for_user(dish, user)

        cart = get_active_cart(db, user.id)

        if cart and cart.restaurant_id != restaurant.id:
            return {
                "success": False,
                "error": (
                    "Your cart contains items from another restaurant. "
                    "Clear your cart before switching restaurants."
                ),
            }

        if cart is None:
            cart = Cart(
                user_id=user.id,
                restaurant_id=restaurant.id,
                status="active",
            )
            db.add(cart)
            db.flush()

        existing_item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id,
        ).first()

        current_quantity = (
            existing_item.quantity if existing_item else 0
        )
        new_quantity = current_quantity + quantity

        if new_quantity > 20:
            return {
                "success": False,
                "error": "Maximum quantity per dish is 20",
            }

        current_subtotal = sum(
            item.unit_price * item.quantity
            for item, _ in get_cart_items(db, cart.id)
        )

        proposed_total = current_subtotal + quantity * dish.price

        if proposed_total > user.budget:
            return {
                "success": False,
                "error": f"Cart exceeds your budget of ₹{user.budget}",
            }

        if existing_item:
            existing_item.quantity = new_quantity
        else:
            db.add(CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=dish.price,
            ))

        db.commit()
        db.refresh(cart)

        return {
            "success": True,
            "message": "Item added to cart successfully",
            "restaurant": restaurant.name,
            "cart": serialize_cart(db, cart, user),
        }

    except HTTPException as exc:
        db.rollback()
        return {
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
@mcp.tool()
def view_cart():
    """View the authenticated user's active shopping cart."""

    user_id = current_mcp_user_id.get()

    if user_id is None:
        return {
            "success": False,
            "error": "Authentication required",
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return {
                "success": False,
                "error": "User not found",
            }

        cart = get_active_cart(db, user.id)

        return {
            "success": True,
            "cart": serialize_cart(db, cart, user),
        }

    finally:
        db.close()
@mcp.tool()
def preview_order():
    """Preview the authenticated user's cart and generate an order confirmation ID."""

    user_id = current_mcp_user_id.get()

    if user_id is None:
        return {
            "success": False,
            "error": "Authentication required",
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return {
                "success": False,
                "error": "User not found",
            }

        # Reuse all existing cart, restaurant, budget,
        # dietary and allergen validations.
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
            "success": True,
            "message": (
                "Order preview created. "
                "Explicit confirmation is required."
            ),
            "confirmation_id": confirmation_id,
            "expires_in_seconds": 300,
            "expires_at": expires_at.isoformat(),
            "restaurant": restaurant.name,
            "items": items,
            "item_count": sum(
                item["quantity"] for item in items
            ),
            "subtotal": subtotal,
            "budget": user.budget,
            "high_value_confirmation_required": subtotal > 2000,
        }

    except HTTPException as exc:
        db.rollback()
        return {
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
@mcp.tool()
def place_order(
    confirmation_id: str,
    confirm_high_value: bool = False,
):
    """Place an order using a valid, unused confirmation ID."""

    user_id = current_mcp_user_id.get()

    if user_id is None:
        return {
            "success": False,
            "error": "Authentication required",
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return {
                "success": False,
                "error": "User not found",
            }

        confirmation_hash = hashlib.sha256(
            confirmation_id.encode("utf-8")
        ).hexdigest()

        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.confirmation_hash == confirmation_hash,
            OrderConfirmation.user_id == user.id,
        ).first()

        if confirmation is None:
            return {
                "success": False,
                "error": "Invalid confirmation ID",
                "status_code": 404,
            }

        if confirmation.used:
            return {
                "success": False,
                "error": "This confirmation ID has already been used",
                "status_code": 409,
            }

        expiry = confirmation.expires_at

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        if expiry <= utc_now():
            return {
                "success": False,
                "error": "Confirmation ID has expired",
                "status_code": 410,
            }

        cart, restaurant, rows, subtotal, items = get_validated_cart(
            db, user
        )

        if cart.id != confirmation.cart_id:
            return {
                "success": False,
                "error": "The cart has changed. Please preview your order again.",
                "status_code": 409,
            }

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
            return {
                "success": False,
                "error": "Your cart has changed. Please preview your order again.",
                "status_code": 409,
            }

        if subtotal > 2000 and not confirm_high_value:
            return {
                "success": False,
                "error": (
                    "This order exceeds ₹2,000. "
                    "Additional explicit confirmation is required."
                ),
                "status_code": 400,
                "high_value_confirmation_required": True,
            }

        # Atomically consume the confirmation ID.
        updated = db.query(OrderConfirmation).filter(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.used.is_(False),
        ).update(
            {OrderConfirmation.used: True},
            synchronize_session=False,
        )

        if updated != 1:
            db.rollback()
            return {
                "success": False,
                "error": "This confirmation ID has already been used",
                "status_code": 409,
            }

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

        cart.status = "ordered"

        db.commit()
        db.refresh(order)

        return {
            "success": True,
            "message": "Order placed successfully",
            **serialize_order(db, order),
        }

    except HTTPException as exc:
        db.rollback()
        return {
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
@mcp.tool()
def track_order(order_id: int) -> dict:
    """Track an existing order belonging to the authenticated user."""

    user_id = current_mcp_user_id.get()

    if user_id is None:
        return {
            "success": False,
            "error": "Authentication required",
            "status_code": 401
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return {
                "success": False,
                "error": "User not found",
                "status_code": 404
            }

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).first()

        if order is None:
            return {
                "success": False,
                "error": "Order not found",
                "status_code": 404
            }

        return {
            "success": True,
            "message": "Order retrieved successfully",
            "order": serialize_order(db, order)
        }

    finally:
        db.close()
@mcp.tool()
def cancel_order(order_id: int) -> dict:
    """Cancel an order if it is still eligible for cancellation."""

    user_id = current_mcp_user_id.get()

    if user_id is None:
        return {
            "success": False,
            "error": "Authentication required",
            "status_code": 401
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return {
                "success": False,
                "error": "User not found",
                "status_code": 404
            }

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).first()

        if order is None:
            return {
                "success": False,
                "error": "Order not found",
                "status_code": 404
            }

        if order.status not in ["PLACED", "ACCEPTED"]:
            return {
                "success": False,
                "error": "Order cannot be cancelled at this stage",
                "status_code": 400
            }

        order.status = "CANCELLED"
        db.commit()
        db.refresh(order)

        return {
            "success": True,
            "message": "Order cancelled successfully",
            "order": serialize_order(db, order)
        }

    finally:
        db.close()
# Build the Streamable HTTP ASGI application.
mcp_http_app = MCPBearerAuth(
    mcp.streamable_http_app(streamable_http_path="/")
)
