"""Worker entrypoint.

Runs long-lived consumers/ingestion/agent execution outside Vercel.
This Phase 0 skeleton validates packaging and configuration wiring.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class WorkerConfig:
    service_name: str = "releasecostai-worker"
    mode: str = "read-only"


def health(config: WorkerConfig | None = None) -> dict[str, str]:
    cfg = config or WorkerConfig()
    return {"status": "ok", "service": cfg.service_name, "mode": cfg.mode}


if __name__ == "__main__":
    print(health())
