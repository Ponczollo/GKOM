from __future__ import annotations

from collections.abc import Callable, Sequence
import random

from src.interactable import Interactable

InteractableFactory = Callable[[float, float], Interactable]


class InteractableSpawner:

    def __init__(
        self,
        *,
        x_half_range: float,
        spawn_ahead: float = 35.0,
        despawn_behind: float = 15.0,
        min_y_spacing: float = 6.0,
        max_y_spacing: float = 12.0,
        first_spawn_offset: float = 8.0,
        factories: Sequence[tuple[InteractableFactory, float] | InteractableFactory] = (),
    ) -> None:
        self.x_half_range = x_half_range
        self.spawn_ahead = spawn_ahead
        self.despawn_behind = despawn_behind
        self.min_y_spacing = min_y_spacing
        self.max_y_spacing = max_y_spacing
        self.first_spawn_offset = first_spawn_offset
        self._factories: list[InteractableFactory] = []
        self._weights: list[float] = []
        self._next_spawn_y = first_spawn_offset
        for entry in factories:
            if isinstance(entry, tuple):
                factory, weight = entry
                self.register(factory, weight=weight)
            else:
                self.register(entry)

    def register(self, factory: InteractableFactory, weight: float = 1.0) -> None:
        if weight <= 0.0:
            raise ValueError("Spawn weight must be positive.")
        self._factories.append(factory)
        self._weights.append(weight)

    def reset(self, start_y: float = 0.0) -> None:
        self._next_spawn_y = start_y + self.first_spawn_offset

    def update(
        self,
        player_y: float,
        interactables: list[Interactable],
        is_position_valid: Callable[[float, float], bool] | None = None,
        max_attempts: int = 10,
    ) -> None:
        min_y = player_y - self.despawn_behind
        interactables[:] = [
            item for item in interactables if item.active and item.pos_y >= min_y
        ]

        if not self._factories:
            return

        max_y = player_y + self.spawn_ahead
        while self._next_spawn_y <= max_y:
            spawn_y = self._next_spawn_y
            self._next_spawn_y += random.uniform(self.min_y_spacing, self.max_y_spacing)

            spawn_x = self._pick_x(spawn_y, is_position_valid, max_attempts)
            if spawn_x is None:
                continue

            factory = random.choices(self._factories, weights=self._weights, k=1)[0]
            interactables.append(factory(spawn_x, spawn_y))

    def _pick_x(
        self,
        spawn_y: float,
        is_position_valid: Callable[[float, float], bool] | None,
        max_attempts: int,
    ) -> float | None:
        for _ in range(max_attempts):
            candidate_x = random.uniform(-self.x_half_range, self.x_half_range)
            if is_position_valid is None or is_position_valid(candidate_x, spawn_y):
                return candidate_x
        return None
