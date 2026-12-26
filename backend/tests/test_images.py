from types import SimpleNamespace

import pytest
from app import images_api


@pytest.fixture(autouse=True)
def offline_images(monkeypatch):
    monkeypatch.setattr(images_api.auth_api, "rate_limit", lambda *args: None)
    monkeypatch.setattr(images_api, "_mem_cache", {})
    monkeypatch.setattr(images_api.auth_api, "public_evaluator", lambda owner: False)


def test_normalize_dish_name():
    assert images_api.normalize_dish_name("Masala Dosa (Regular)") == "masala dosa"
    assert images_api.normalize_dish_name("Veg Thali (Coastal)") == "veg thali"
    assert images_api.normalize_dish_name("  Hyderabadi   Chicken Biryani ") == "hyderabadi chicken biryani"


def test_images_returns_empty_when_key_missing(monkeypatch):
    images_api._mem_cache.clear()
    monkeypatch.setattr(images_api, "_read_db_cache", lambda keys: {})
    monkeypatch.setattr(
        images_api,
        "Settings",
        lambda: SimpleNamespace(unsplash_access_key=None),
    )
    res = images_api.resolve_dish_images(
        images_api.ImageBatchRequest(names=["Masala Dosa (Regular)"]),
        owner="test-user",
    )
    assert res == {"images": {}}


def test_images_fetches_once_and_caches(monkeypatch):
    images_api._mem_cache.clear()
    calls = []
    db_saved = {}

    monkeypatch.setattr(images_api, "_read_db_cache", lambda keys: {})
    monkeypatch.setattr(images_api, "_write_db_cache", lambda k, e: db_saved.__setitem__(k, e))
    monkeypatch.setattr(
        images_api,
        "Settings",
        lambda: SimpleNamespace(
            unsplash_access_key=SimpleNamespace(get_secret_value=lambda: "demo-key")
        ),
    )

    def fake_fetch(key, access_key, client):
        calls.append(key)
        return (
            {
                "url": f"https://images.unsplash.com/{key}",
                "credit_name": "Chef Photo",
                "credit_url": "https://unsplash.com/@chef",
            },
            False,
        )

    monkeypatch.setattr(images_api, "_fetch_unsplash", fake_fetch)

    first = images_api.resolve_dish_images(
        images_api.ImageBatchRequest(names=["Masala Dosa (Regular)", "Masala Dosa (Combo)"]),
        owner="test-user",
    )
    second = images_api.resolve_dish_images(
        images_api.ImageBatchRequest(names=["Masala Dosa (Special)"]),
        owner="test-user",
    )
    assert calls == ["masala dosa"]
    assert first["images"]["masala dosa"]["url"] == "https://images.unsplash.com/masala dosa"
    assert second == first
    assert "masala dosa" in db_saved


def test_mood_key_and_caching(monkeypatch):
    images_api._mood_cache.clear()
    assert images_api.resolve_mood_key("Evening", "Clear") == "evening"
    assert images_api.resolve_mood_key("Evening", "Rainy") == "rainy"
    assert images_api.resolve_mood_key("Morning", "Clear") == "morning"
    assert images_api.resolve_mood_key("Night", "Cloudy") == "night"

    calls = []
    saved = {}
    monkeypatch.setattr(images_api, "_read_mood_db_cache", lambda key: [])
    monkeypatch.setattr(images_api, "_write_mood_db_cache", lambda k, u: saved.__setitem__(k, u))
    monkeypatch.setattr(images_api.auth_api, "public_evaluator", lambda owner: False)
    monkeypatch.setattr(
        images_api,
        "Settings",
        lambda: SimpleNamespace(
            unsplash_access_key=SimpleNamespace(get_secret_value=lambda: "demo-key")
        ),
    )

    def fake_mood(mood_key, access_key):
        calls.append(mood_key)
        return [f"https://images.unsplash.com/mood-{i}" for i in range(8)]

    monkeypatch.setattr(images_api, "_fetch_unsplash_mood", fake_mood)
    first = images_api.resolve_mood_images("Evening", "Clear", owner="u1")
    second = images_api.resolve_mood_images("Evening", "Clear", owner="u1")
    assert calls == ["evening"]
    assert first["mood"] == "evening"
    assert len(first["images"]) == 8
    assert second == first
    assert saved["evening"] == first["images"]
