from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING

from src.base_entity import BaseEntity
from src.model import Model
from src.utils import Vector2

if TYPE_CHECKING:
    from src.game import MainGame


class Interactable(BaseEntity, ABC):

    MODEL_PATH: str | Path | None = None
    TEXTURE_PATH: str | Path | None = None
    MODEL_SCALE: float = 1.0
    HALF_X: float = 0.5
    HALF_Y: float = 0.5
    HEIGHT: float = 1.0
    COLOR: tuple[float, float, float] = (1.0, 1.0, 1.0)

    def __init__(
        self,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
        pos_z: float = 0.0,
        move_vector: Vector2 | None = None,
        model: Model | None = None,
        half_x: float | None = None,
        half_y: float | None = None,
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
            half_x=self.HALF_X if half_x is None else half_x,
            half_y=self.HALF_Y if half_y is None else half_y,
            model_rotation=model_rotation,
            uv_offset=uv_offset,
        )
        self.active = True
        self.consume_on_interact = consume_on_interact
        self._overlapping_player = False

    @classmethod
    def create_model(cls, assets_dir: Path | None = None) -> Model:
        if cls.MODEL_PATH is not None:
            model_path = Path(cls.MODEL_PATH)
            if not model_path.is_absolute() and assets_dir is not None:
                model_path = assets_dir / "models" / model_path

            texture_path: Path | None = None
            if cls.TEXTURE_PATH is not None:
                texture_path = Path(cls.TEXTURE_PATH)
                if not texture_path.is_absolute() and assets_dir is not None:
                    texture_path = assets_dir / "textures" / texture_path

            return Model.from_obj(
                model_path,
                texture_path=texture_path,
                scale=cls.MODEL_SCALE,
            )

        return Model.box(
            cls.HALF_X * 2,
            cls.HALF_Y * 2,
            cls.HEIGHT,
            color=cls.COLOR,
        )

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
