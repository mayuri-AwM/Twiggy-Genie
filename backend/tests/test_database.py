"""Optional integration checks use temporary rows rolled back after the test."""
import os
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.db import get_engine
from app.models import load_models

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_DB_TESTS") != "1", reason="Set RUN_DB_TESTS=1 for Neon integration checks."
)


def test_catalogue_orm_and_quantity_constraint():
    engine = get_engine()
    try:
        models = load_models(engine)
        with engine.connect() as connection:
            with connection.begin() as transaction:
                assert connection.scalar(select(func.count()).select_from(models.restaurants)) == 120
                assert connection.scalar(select(func.count()).select_from(models.dishes)) == 3000
                assert connection.scalar(select(models.dishes.restaurant_id).where(models.dishes.id == "D0001")) == "R001"
                user_id, cart_id = uuid4(), uuid4()
                connection.execute(text("INSERT INTO users(id, is_eval_user) VALUES (:id, true)"), {"id": user_id})
                connection.execute(text("INSERT INTO carts(id, user_id) VALUES (:id, :owner)"),
                                   {"id": cart_id, "owner": user_id})
                with pytest.raises(IntegrityError):
                    with connection.begin_nested():
                        connection.execute(text(
                            "INSERT INTO cart_items(cart_id, dish_id, quantity) VALUES (:id, 'D0001', 0)"
                        ), {"id": cart_id})
                transaction.rollback()
    finally:
        engine.dispose()
