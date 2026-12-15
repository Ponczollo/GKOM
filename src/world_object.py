"""Base class for any positioned, renderable 3D object in the game world."""

from __future__ import annotations

from src.model import Model


class WorldObject:
    """Common spatial transform and model reference shared by entities and environment elements."""

    pos_x: float
    pos_y: float
    pos_z: float
    model: Model | None
    uv_offset: tuple[float, float]

    def __init__(
        self,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
        pos_z: float = 0.0,
        model: Model | None = None,
        model_rotation: float = 0.0,
        uv_offset: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        self.pos_x = pos_x
        self.pos_y = pos_y
        self.pos_z = pos_z
        self.model = model
        self._model_rotation = model_rotation
        self.uv_offset = uv_offset

    @property
    def model_rotation(self) -> float:
        """Z-axis rotation in degrees for rendering the object's model."""
        return self._model_rotation

    @model_rotation.setter
    def model_rotation(self, angle: float) -> None:
        self._model_rotation = angle
