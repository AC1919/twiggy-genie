
import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .auth import get_current_user
from .db import get_db
from .models import User, Restaurant, Dish


router = APIRouter(prefix="/api", tags=["Restaurant Discovery"])

EARTH_RADIUS_KM = 6371.0
TRAVEL_SPEED_KMPH = 20.0


def calculate_distance_km(lat1, lon1, lat2, lon2):
    """Calculate straight-line distance using the Haversine formula."""

    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def calculate_delivery_eta(prep_minutes, distance_km):
    """Preparation time plus estimated travel time."""

    travel_minutes = math.ceil(
        (distance_km / TRAVEL_SPEED_KMPH) * 60
    )

    return prep_minutes + travel_minutes


def get_safe_dishes(
    db: Session,
    restaurant_id: str,
    user: User,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_spice: int | None = None,
):
    """Apply dietary, allergen and dish filters in backend code."""

    query = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    )

    # Dietary restrictions
    if user.diet == "veg":
        query = query.filter(Dish.veg_type == "veg")

    elif user.diet == "jain":
        query = query.filter(
            Dish.veg_type == "veg",
            Dish.jain_friendly.is_(True),
        )

    elif user.diet == "eggetarian":
        query = query.filter(
            Dish.veg_type.in_(["veg", "egg"])
        )

    elif user.diet == "nonveg":
        pass

    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported dietary profile",
        )

    if max_price is not None:
        query = query.filter(Dish.price <= max_price)

    if min_rating is not None:
        query = query.filter(Dish.rating >= min_rating)

    if max_spice is not None:
        query = query.filter(Dish.spice_level <= max_spice)

    dishes = query.all()

    # Allergen protection: fail closed if any allergen matches.
    blocked = {
        str(item).strip().casefold()
        for item in (user.allergens or [])
    }

    return [
        dish for dish in dishes
        if blocked.isdisjoint(
            {
                str(item).strip().casefold()
                for item in (dish.allergens or [])
            }
        )
    ]


@router.get("/restaurants")
def search_restaurants(
    cuisine: str | None = None,
    max_dish_price: int | None = Query(default=None, ge=1),
    min_restaurant_rating: float | None = Query(
        default=None, ge=0, le=5
    ),
    min_dish_rating: float | None = Query(
        default=None, ge=0, le=5
    ),
    max_spice: int | None = Query(
        default=None, ge=0, le=5
    ),
    max_eta: int | None = Query(default=None, ge=1),
    delivery_lat: float | None = Query(default=None, ge=-90, le=90),
    delivery_lng: float | None = Query(default=None, ge=-180, le=180),
    city: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Coordinates must be supplied together.
    if (delivery_lat is None) != (delivery_lng is None):
        raise HTTPException(
            status_code=422,
            detail="Provide both delivery_lat and delivery_lng",
        )

    if max_eta is not None and delivery_lat is None:
        raise HTTPException(
            status_code=422,
            detail="Delivery coordinates are required for ETA filtering",
        )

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

        # Never recommend a restaurant without a matching safe dish.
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
            "is_open": restaurant.is_open,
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
                    "jain_friendly": dish.jain_friendly,
                    "spice_level": dish.spice_level,
                    "allergens": dish.allergens,
                    "price": dish.price,
                    "prep_minutes": dish.prep_minutes,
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


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    max_price: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    dishes = get_safe_dishes(
        db=db,
        restaurant_id=restaurant_id,
        user=user,
        max_price=max_price,
    )

    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "is_open": restaurant.is_open,
        "count": len(dishes),
        "dishes": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
            }
            for dish in dishes
        ],
    }
