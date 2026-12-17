from uvie.application.cache import CacheManager


def test_cache_put_get(tmp_path) -> None:
    cache = CacheManager(tmp_path / "cache")
    key = cache.fingerprint("a", 1)
    cache.put(key, {"x": 42})
    assert cache.get(key) == {"x": 42}


def test_cache_miss(tmp_path) -> None:
    cache = CacheManager(tmp_path / "cache")
    assert cache.get("nonexistent") is None


def test_cache_invalidate(tmp_path) -> None:
    cache = CacheManager(tmp_path / "cache")
    key = cache.fingerprint("b")
    cache.put(key, 1)
    assert cache.invalidate(key) is True
    assert cache.get(key) is None
    assert cache.invalidate(key) is False


def test_cache_fingerprint_deterministic() -> None:
    a = CacheManager.fingerprint("x", 2)
    b = CacheManager.fingerprint("x", 2)
    assert a == b
    assert a != CacheManager.fingerprint("x", 3)
