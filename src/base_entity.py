"""Colliding/movable gameplay entities built on top of WorldObject."""

from __future__ import annotations

from src.model import Model
from src.utils import Vector2
from src.world_object import WorldObject


class BaseEntity(WorldObject):

    half_x: float
    half_y: float
    move_vector: Vector2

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
    ) -> None:
        super().__init__(
            pos_x=pos_x,
            pos_y=pos_y,
            pos_z=pos_z,
            model=model,
            model_rotation=model_rotation,
            uv_offset=uv_offset,
        )
        self.half_x = half_x
        self.half_y = half_y
        self.move_vector = move_vector or Vector2(0.0, 0.0)

    def move(self, frametime: float) -> None:
        self.pos_x += self.move_vector.x * frametime
        self.pos_y += self.move_vector.y * frametime
