"""Pure game state data models consumed by HUD and future menus."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

ColorRGBA = tuple[float, float, float, float]


class GameMode(Enum):
    """High-level game phase shared by gameplay, HUD, and future game menus."""

    MENU = "menu"
    PLAYING = "playing"
    PAUSED = "paused"
    GAME_OVER = "game_over"


@dataclass
class TimedItem:
    """Active temporary pickup/power-up displayed with a remaining-time bar."""

    id: str
    label: str
    icon_name: str
    remaining_time: float
    duration: float
    bar_color: ColorRGBA | None = None

    @property
    def progress(self) -> float:
        """Remaining fraction clamped to [0.0, 1.0]."""
        if self.duration <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.remaining_time / self.duration))


@dataclass
class GameState:
    """Snapshot of gameplay state passed into HUD/UI views (no rendering or game logic)."""

    score: int = 0
    lives: int = 3
    max_lives: int = 3
    zombies_slayed: int = 0
    elapsed_time: float = 0.0
    mode: GameMode = GameMode.PLAYING
    active_items: list[TimedItem] = field(default_factory=list)

    @classmethod
    def mock(cls) -> GameState:
        """Return sample state data to preview and test HUD rendering."""
        return cls(
            score=12450,
            lives=3,
            max_lives=3,
            zombies_slayed=47,
            elapsed_time=84.0,
            mode=GameMode.PLAYING,
            active_items=[
                TimedItem(
                    id="boost",
                    label="Boost",
                    icon_name="boost",
                    remaining_time=6.4,
                    duration=10.0,
                    bar_color=(0.27, 0.84, 1.0, 0.95),
                ),
                TimedItem(
                    id="magnet",
                    label="Magnet",
                    icon_name="magnet",
                    remaining_time=3.2,
                    duration=8.0,
                    bar_color=(0.95, 0.35, 0.38, 0.95),
                ),
            ],
        )
