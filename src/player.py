from math import atan2, degrees

from src.base_entity import BaseEntity
from src.model import Model
from src.utils import Vector2


class Player(BaseEntity):

    def __init__(
        self,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
        pos_z: float = 0.0,
        move_vector: Vector2 | None = None,
        model: Model | None = None,
        max_health: float = 100.0,
        health: float | None = None,
    ) -> None:
        super().__init__(pos_x, pos_y, pos_z, move_vector, model)
        self.max_health = max_health
        self.health = max_health if health is None else health

    def take_damage(self, amount: float) -> None:
        self.health = max(0.0, self.health - amount)

    def take_damage_percent(self, percent: float) -> float:
        damage = self.max_health * (percent / 100.0)
        self.take_damage(damage)
        return damage

    @property
    def model_rotation(self) -> float:
        """Z-axis rotation in degrees that points the model along its velocity."""
        if self.move_vector.length == 0:
            return 0.0
        return degrees(atan2(-self.move_vector.x, self.move_vector.y))
