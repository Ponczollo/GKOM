from __future__ import annotations

from typing import TYPE_CHECKING

from src.interactable import Interactable
from src.model import Model
from src.utils import Vector2

if TYPE_CHECKING:
    from src.game import MainGame


class Enemy(Interactable):

    MIN_DEFEAT_VELOCITY: float = 4.0
    DAMAGE_PERCENT: float = 10.0
    HIT_VELOCITY_LOSS_FACTOR: float = 0.1
    HALF_X: float = 0.5
    HALF_Y: float = 0.5
    HEIGHT: float = 1.0
    COLOR: tuple[float, float, float] = (0.90, 0.30, 0.20)

    def __init__(
        self,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
        pos_z: float = 0.0,
        move_vector: Vector2 | None = None,
        model: Model | None = None,
        half_x: float | None = None,
        half_y: float | None = None,
        min_defeat_velocity: float | None = None,
        damage_percent: float | None = None,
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
            consume_on_interact=consume_on_interact,
        )
        self.min_defeat_velocity = (
            self.MIN_DEFEAT_VELOCITY if min_defeat_velocity is None else min_defeat_velocity
        )
        self.damage_percent = (
            self.DAMAGE_PERCENT if damage_percent is None else damage_percent
        )

    def on_interact(self, game: MainGame) -> None:
        if game.player.move_vector.length >= self.min_defeat_velocity:
            self.on_defeat(game)
        else:
            self.on_player_damage(game)
        self._apply_velocity_loss(game)

    def _apply_velocity_loss(self, game: MainGame) -> None:
        current_speed = game.player.move_vector.length
        if current_speed <= 1e-6:
            return
        velocity_loss = self.min_defeat_velocity * self.HIT_VELOCITY_LOSS_FACTOR
        game.player.move_vector.length = max(0.0, current_speed - velocity_loss)

    def on_defeat(self, game: MainGame) -> None:
        print(
            f"Defeated {type(self).__name__} "
            f"(speed={game.player.move_vector.length:.2f} >= {self.min_defeat_velocity:.2f})"
        )

    def on_player_damage(self, game: MainGame) -> None:
        game.player.take_damage_percent(self.damage_percent)
        print(
            f"Took {self.damage_percent:.0f}% damage from {type(self).__name__} "
            f"(speed={game.player.move_vector.length:.2f} < {self.min_defeat_velocity:.2f}, "
            f"health={game.player.health:.1f}/{game.player.max_health:.1f})"
        )


class SmallEnemy(Enemy):

    MODEL_PATH = "zombie_small.obj"
    TEXTURE_PATH = "zombie_small.png"
    MIN_DEFEAT_VELOCITY = 4.2
    DAMAGE_PERCENT = 5.0
    HALF_X = 0.35
    HALF_Y = 0.35
    HEIGHT = 0.7
    COLOR = (0.95, 0.75, 0.20)


class BaseEnemy(Enemy):

    MODEL_PATH = "zombie_base.obj"
    TEXTURE_PATH = "zombie_base.png"
    MIN_DEFEAT_VELOCITY = 5.3
    DAMAGE_PERCENT = 10.0
    HALF_X = 0.5
    HALF_Y = 0.5
    HEIGHT = 1.0
    COLOR = (0.90, 0.30, 0.20)


class LargeEnemy(Enemy):

    MODEL_PATH = "zombie_large.obj"
    TEXTURE_PATH = "zombie_large.png"
    MIN_DEFEAT_VELOCITY = 6.2
    DAMAGE_PERCENT = 20.0
    HALF_X = 0.7
    HALF_Y = 0.7
    HEIGHT = 1.4
    COLOR = (0.65, 0.12, 0.25)
