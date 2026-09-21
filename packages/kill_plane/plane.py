"""Kill-plane controls independent of the strategy coordinator."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class KillScope(str, Enum):
    STRATEGY = "strategy-stop"
    VENUE = "venue-stop"
    GLOBAL = "global-stop"
    CANCEL_FLATTEN = "cancel-flatten"


@dataclass(frozen=True)
class KillState:
    scope: KillScope
    reason: str
    authorized_by: str
    active: bool = True


class KillPlane:
    def __init__(self) -> None:
        self._states: dict[KillScope, KillState] = {}

    def activate(self, scope: KillScope, reason: str, authorized_by: str) -> KillState:
        if not reason.strip() or not authorized_by.strip():
            raise ValueError("kill activation requires reason and authorization")
        state = KillState(scope, reason, authorized_by)
        self._states[scope] = state
        return state

    def can_submit(self, *, strategy: str, venue: str) -> bool:
        active = set(self._states)
        if KillScope.GLOBAL in active or KillScope.CANCEL_FLATTEN in active:
            return False
        return KillScope.STRATEGY not in active and KillScope.VENUE not in active

    def is_active(self, scope: KillScope | None = None) -> bool:
        return bool(self._states) if scope is None else scope in self._states

    def cancel_all_required(self) -> bool:
        return KillScope.CANCEL_FLATTEN in self._states or KillScope.GLOBAL in self._states

    def snapshot(self) -> list[dict[str, str]]:
        return [{"scope": state.scope.value, "reason": state.reason, "authorized_by": state.authorized_by} for state in self._states.values()]
