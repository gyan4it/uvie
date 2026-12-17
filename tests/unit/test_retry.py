from uvie.application.retry import retry_call


def test_retry_succeeds_first_try() -> None:
    calls = {"n": 0}

    def func() -> int:
        calls["n"] += 1
        return 42

    assert retry_call(func, retries=2) == 42
    assert calls["n"] == 1


def test_retry_retries_then_succeeds() -> None:
    calls = {"n": 0}

    def func() -> int:
        calls["n"] += 1
        if calls["n"] < 3:
            raise ValueError("transient")
        return 7

    assert retry_call(func, retries=2, retryable_exceptions=(ValueError,)) == 7
    assert calls["n"] == 3


def test_retry_non_retryable_propagates() -> None:
    def func() -> int:
        raise KeyError("nope")

    try:
        retry_call(func, retries=2, retryable_exceptions=(ValueError,))
    except KeyError:
        return
    raise AssertionError("expected KeyError")
