from typing import Any, Callable, Dict, Optional


AgentEvent = Dict[str, Any]
EventCallback = Optional[Callable[[AgentEvent], None]]


def emit_event(event_callback: EventCallback, event_type: str, **payload: Any) -> None:
    if event_callback is None:
        return

    event_callback({"type": event_type, **payload})
