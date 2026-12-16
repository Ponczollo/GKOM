from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from src.base_entity import BaseEntity
from src.model import Model
from src.utils import Vector2

if TYPE_CHECKING:
    from src.game import MainGame


class Interactable(BaseEntity, ABC):

    def __init__(
        self,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
        pos_z: float = 0.0,
        move_vector: Vector2 | None = None,
        model: Model | None = None,
        half_x: float = 0.5,
        half_y: float = 0.5,
        model_rotation: float = 0.0,
        uv_offset: tuple[float, float] = (0.0, 0.0),
        *,
        consume_on_interact: bool = True,
    ) -> None:
        super().__init__(
            pos_x=pos_x,
            pos_y=pos_y,
            pos_z=pos_z,
            move_vector=move_vector,
            model=model,
            half_x=half_x,
            half_y=half_y,
            model_rotation=model_rotation,
            uv_offset=uv_offset,
        )
        self.active = True
        self.consume_on_interact = consume_on_interact
        self._overlapping_player = False

    def overlaps(self, other: BaseEntity) -> bool:
        return (
            abs(self.pos_x - other.pos_x) < self.half_x + other.half_x
            and abs(self.pos_y - other.pos_y) < self.half_y + other.half_y
        )

    def update(self, frametime: float, game: MainGame) -> None:
        self.move(frametime)

    def check_interaction(self, game: MainGame) -> bool:
        if not self.active:
            return False

        is_overlapping = self.overlaps(game.player)
        triggered = False
        if is_overlapping and not self._overlapping_player:
            self.on_interact(game)
            triggered = True
            if self.consume_on_interact:
                self.active = False
        self._overlapping_player = is_overlapping
        return triggered

    @abstractmethod
    def on_interact(self, game: MainGame) -> None:
        pass
