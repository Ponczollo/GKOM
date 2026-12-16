"""2D UI core, reusable components, theme palette, and gameplay HUD."""

from src.ui.base import (
    Alignment,
    Anchor,
    AnchoredElement,
    Direction,
    Rect,
    UIElement,
    resolve_anchor_rect,
)
from src.ui.containers import Panel, Stack
from src.ui.core import ColorRGBA, UIRenderer
from src.ui.hud import HUD
from src.ui.theme import (
    DROP_SHADOW,
    METAL_BEVEL_DARK,
    METAL_BEVEL_LIGHT,
    METAL_FACE,
    METAL_INSET,
    OUTLINE_DARK,
    SIGN_DARK_TEXT,
    SIGN_YELLOW_DARK,
    SIGN_YELLOW_FACE,
    SIGN_YELLOW_LIGHT,
    STEEL_BEVEL_DARK,
    STEEL_BEVEL_LIGHT,
    STEEL_FACE,
    STEEL_INSET,
)
from src.ui.widgets import Icon, IconText, ProgressBar, Text

__all__ = [
    "Alignment",
    "Anchor",
    "AnchoredElement",
    "ColorRGBA",
    "DROP_SHADOW",
    "Direction",
    "HUD",
    "Icon",
    "IconText",
    "METAL_BEVEL_DARK",
    "METAL_BEVEL_LIGHT",
    "METAL_FACE",
    "METAL_INSET",
    "OUTLINE_DARK",
    "Panel",
    "ProgressBar",
    "Rect",
    "SIGN_DARK_TEXT",
    "SIGN_YELLOW_DARK",
    "SIGN_YELLOW_FACE",
    "SIGN_YELLOW_LIGHT",
    "STEEL_BEVEL_DARK",
    "STEEL_BEVEL_LIGHT",
    "STEEL_FACE",
    "STEEL_INSET",
    "Stack",
    "Text",
    "UIElement",
    "UIRenderer",
    "resolve_anchor_rect",
]
