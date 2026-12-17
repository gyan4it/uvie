from uvie.application.routing import PolicyTaskRouter, RoutingPolicy, UnsupportedTaskError
from uvie.domain.models import AnalysisRequest


class _Adapter:
    def capabilities(self) -> dict:
        return {"tasks": ["image.analyze"]}

    def health_check(self) -> dict:
        return {"status": "healthy"}

    def analyze_image(self, asset, question, options):
        return None

    def analyze_video(self, asset, question, options):
        return None

    def close(self) -> None:
        return None


def test_policy_routes_preferred() -> None:
    adapters = {"ollama": _Adapter()}
    policy = RoutingPolicy(task_to_adapter={"image.analyze": "ollama"})
    router = PolicyTaskRouter(adapters, policy)
    req = AnalysisRequest(
        task=__import__("uvie.domain.enums", fromlist=["Task"]).Task.IMAGE_ANALYZE
    )
    assert router.route(req) == "ollama"
    assert router.supports("image.analyze") is True


def test_fallback_capability_scan() -> None:
    adapters = {"ollama": _Adapter()}
    router = PolicyTaskRouter(adapters, RoutingPolicy(fallback_to_capability_scan=True))
    req = AnalysisRequest(
        task=__import__("uvie.domain.enums", fromlist=["Task"]).Task.IMAGE_ANALYZE
    )
    assert router.route(req) == "ollama"


def test_unsupported_raises() -> None:
    adapters = {"ollama": _Adapter()}
    router = PolicyTaskRouter(adapters, RoutingPolicy(fallback_to_capability_scan=False))
    req = AnalysisRequest(
        task=__import__("uvie.domain.enums", fromlist=["Task"]).Task.IMAGE_COMPARE
    )
    try:
        router.route(req)
    except UnsupportedTaskError:
        return
    raise AssertionError("expected UnsupportedTaskError")
