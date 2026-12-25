
import json
from pathlib import Path

from .db import Base, engine, SessionLocal
from .models import Restaurant, Dish

DATA = Path(__file__).resolve().parents[2] / "data"


def load_json(filename):
    with (DATA / filename).open(encoding="utf-8") as file:
        return json.load(file)


def seed():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        if db.query(Restaurant).count() == 0:
            db.add_all(
                Restaurant(**row)
                for row in load_json("restaurants.json")
            )
            db.commit()

        if db.query(Dish).count() == 0:
            db.add_all(
                Dish(**row)
                for row in load_json("dishes.json")
            )
            db.commit()

        print(
            f"Seed complete: "
            f"{db.query(Restaurant).count()} restaurants, "
            f"{db.query(Dish).count()} dishes"
        )

    finally:
        db.close()


if __name__ == "__main__":
    seed()
