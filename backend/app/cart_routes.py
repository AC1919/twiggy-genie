
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .db import get_db
from .auth import get_current_user
from .models import User, Restaurant, Dish, Cart, CartItem


router = APIRouter(prefix="/api/cart", tags=["Shopping Cart"])


class AddCartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


def get_active_cart(db: Session, user_id: int):
    return db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "active",
    ).first()


def validate_dish_for_user(dish: Dish, user: User):
    # Dietary restrictions
    if user.diet == "veg" and dish.veg_type != "veg":
        raise HTTPException(403, "Dish is not vegetarian")

    if user.diet == "jain":
        if dish.veg_type != "veg" or not dish.jain_friendly:
            raise HTTPException(403, "Dish is not Jain-friendly")

    if user.diet == "eggetarian":
        if dish.veg_type not in ["veg", "egg"]:
            raise HTTPException(403, "Dish is not eggetarian-friendly")

    if user.diet not in ["veg", "jain", "eggetarian", "nonveg"]:
        raise HTTPException(400, "Invalid dietary profile")

    # Allergen protection
    blocked = {
        str(item).strip().casefold()
        for item in (user.allergens or [])
    }

    dish_allergens = {
        str(item).strip().casefold()
        for item in (dish.allergens or [])
    }

    if blocked.intersection(dish_allergens):
        raise HTTPException(
            403,
            "Dish contains an allergen in your profile",
        )


def get_cart_items(db: Session, cart_id: int):
    return db.query(CartItem, Dish).join(
        Dish,
        CartItem.dish_id == Dish.id,
    ).filter(
        CartItem.cart_id == cart_id
    ).all()


def serialize_cart(db: Session, cart: Cart | None, user: User):
    if cart is None:
        return {
            "cart_id": None,
            "restaurant_id": None,
            "items": [],
            "item_count": 0,
            "subtotal": 0,
            "budget": user.budget,
            "remaining_budget": user.budget,
        }

    rows = get_cart_items(db, cart.id)

    items = []
    subtotal = 0
    item_count = 0

    for cart_item, dish in rows:
        line_total = cart_item.unit_price * cart_item.quantity
        subtotal += line_total
        item_count += cart_item.quantity

        items.append({
            "cart_item_id": cart_item.id,
            "dish_id": dish.id,
            "name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": cart_item.unit_price,
            "line_total": line_total,
        })

    return {
        "cart_id": cart.id,
        "restaurant_id": cart.restaurant_id,
        "items": items,
        "item_count": item_count,
        "subtotal": subtotal,
        "budget": user.budget,
        "remaining_budget": user.budget - subtotal,
    }


@router.post("/items")
def add_to_cart(
    request: AddCartItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    dish = db.query(Dish).filter(
        Dish.id == request.dish_id
    ).first()

    if dish is None:
        raise HTTPException(404, "Dish not found")

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(404, "Restaurant not found")

    if not restaurant.is_open:
        raise HTTPException(409, "Restaurant is currently closed")

    validate_dish_for_user(dish, user)

    cart = get_active_cart(db, user.id)

    # One active cart can contain dishes from one restaurant.
    if cart and cart.restaurant_id != restaurant.id:
        raise HTTPException(
            409,
            "Your cart contains items from another restaurant. "
            "Clear your cart before switching restaurants.",
        )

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

    current_quantity = existing_item.quantity if existing_item else 0
    new_quantity = current_quantity + request.quantity

    if new_quantity > 20:
        raise HTTPException(400, "Maximum quantity per dish is 20")

    current_subtotal = sum(
        item.unit_price * item.quantity
        for item, _ in get_cart_items(db, cart.id)
    )

    proposed_total = (
        current_subtotal
        + (request.quantity * dish.price)
    )

    if proposed_total > user.budget:
        raise HTTPException(
            400,
            f"Cart exceeds your budget of ₹{user.budget}",
        )

    if existing_item:
        existing_item.quantity = new_quantity
    else:
        db.add(CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity,
            unit_price=dish.price,
        ))

    db.commit()
    db.refresh(cart)

    return serialize_cart(db, cart, user)


@router.get("")
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart = get_active_cart(db, user.id)
    return serialize_cart(db, cart, user)


@router.patch("/items/{cart_item_id}")
def update_cart_item(
    cart_item_id: int,
    request: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart_item = db.query(CartItem).join(
        Cart,
        CartItem.cart_id == Cart.id,
    ).filter(
        CartItem.id == cart_item_id,
        Cart.user_id == user.id,
        Cart.status == "active",
    ).first()

    if cart_item is None:
        raise HTTPException(404, "Cart item not found")

    proposed_total = sum(
        item.unit_price * item.quantity
        for item, _ in get_cart_items(db, cart_item.cart_id)
        if item.id != cart_item.id
    ) + cart_item.unit_price * request.quantity

    if proposed_total > user.budget:
        raise HTTPException(
            400,
            f"Cart exceeds your budget of ₹{user.budget}",
        )

    cart_item.quantity = request.quantity

    db.commit()

    cart = get_active_cart(db, user.id)
    return serialize_cart(db, cart, user)


@router.delete("/items/{cart_item_id}")
def remove_cart_item(
    cart_item_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart_item = db.query(CartItem).join(
        Cart,
        CartItem.cart_id == Cart.id,
    ).filter(
        CartItem.id == cart_item_id,
        Cart.user_id == user.id,
        Cart.status == "active",
    ).first()

    if cart_item is None:
        raise HTTPException(404, "Cart item not found")

    cart_id = cart_item.cart_id

    db.delete(cart_item)
    db.commit()

    cart = db.query(Cart).filter(
        Cart.id == cart_id,
        Cart.user_id == user.id,
        Cart.status == "active",
    ).first()

    return serialize_cart(db, cart, user)


@router.delete("")
def clear_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart = get_active_cart(db, user.id)

    if cart is None:
        return serialize_cart(db, None, user)

    db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).delete(synchronize_session=False)

    db.delete(cart)
    db.commit()

    return serialize_cart(db, None, user)
