"""Non-colliding visual environment elements (roads, terrain, road elements, decorative buildings)."""

from __future__ import annotations

from collections.abc import Sequence
import random

from src.model import Model
from src.world_object import WorldObject


class EnvironmentElement(WorldObject):
    """Visual world element without collision or movement physics."""

    def update(self, center_y: float) -> None:
        """Per-frame update hook relative to the camera/player Y position."""


class ScrollingSurface(EnvironmentElement):
    """Environment surface that follows the player along Y with world-space UV scrolling."""

    def __init__(
        self,
        *,
        tile_length: float | None = None,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
        pos_z: float = 0.0,
        model: Model | None = None,
    ) -> None:
        super().__init__(
            pos_x=pos_x,
            pos_y=pos_y,
            pos_z=pos_z,
            model=model,
        )
        self.tile_length = tile_length

    def update(self, center_y: float) -> None:
        """Keep the surface centered on center_y while anchoring its texture in world space."""
        self.pos_y = center_y
        if self.tile_length:
            self.uv_offset = (0.0, center_y / self.tile_length)


class RoadElement(EnvironmentElement):
    """Recycled road detail (crack, tire marks, oil stain) that wraps ahead with fresh variation."""

    def __init__(
        self,
        *,
        models: Sequence[Model],
        x_half_range: float,
        y_span: float,
        pos_y: float = 0.0,
        pos_z: float = 0.0,
    ) -> None:
        super().__init__(pos_y=pos_y, pos_z=pos_z)
        self._models = tuple(models)
        self._x_half_range = x_half_range
        self._y_span = y_span
        self._randomize()

    def _randomize(self) -> None:
        self.pos_x = random.uniform(-self._x_half_range, self._x_half_range)
        self.model_rotation = random.uniform(0.0, 360.0)
        self.model = random.choice(self._models)

    def update(self, center_y: float) -> None:
        """Recycle the road element into the visible Y window with fresh placement and variant."""
        min_y = center_y - self._y_span / 2.0
        max_y = center_y + self._y_span / 2.0
        if self.pos_y < min_y or self.pos_y > max_y:
            self.pos_y = min_y + ((self.pos_y - min_y) % self._y_span)
            self._randomize()
