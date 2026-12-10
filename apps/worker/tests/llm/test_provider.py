from worker.llm.provider import MockProvider, ModelRouter


def test_router_falls_back() -> None:
    class Broken:
        name = "broken"

        def generate(self, prompt: str, *, model: str | None = None):
            _ = prompt, model
            raise RuntimeError("boom")

    router = ModelRouter(primary=Broken(), fallback=MockProvider())
    res = router.generate("hello")
    assert res.provider == "mock"
    assert res.content.startswith("MOCK_SUMMARY:")
