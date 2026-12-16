"""Core layout enums, Rect geometry, UIElement base interface, and viewport anchoring."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

from src.ui.core import UIRenderer


class Anchor(Enum):
    """Screen-space anchor point used to position top-level UI elements."""

    TOP_LEFT = "top_left"
    TOP_CENTER = "top_center"
    TOP_RIGHT = "top_right"
    CENTER_LEFT = "center_left"
    CENTER = "center"
    CENTER_RIGHT = "center_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_CENTER = "bottom_center"
    BOTTOM_RIGHT = "bottom_right"


class Direction(Enum):
    """Layout axis for Stack containers."""

    VERTICAL = "vertical"
    HORIZONTAL = "horizontal"


class Alignment(Enum):
    """Alignment along the cross-axis or within a target rectangle."""

    START = "start"
    CENTER = "center"
    END = "end"
    STRETCH = "stretch"


@dataclass(frozen=True)
class Rect:
    """2D screen rectangle in logical pixels (top-left origin, Y downward)."""

    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def center_x(self) -> float:
        return self.x + self.width * 0.5

    @property
    def center_y(self) -> float:
        return self.y + self.height * 0.5

    def contains(self, px: float, py: float) -> bool:
        """Check whether a logical point lies inside this rectangle (useful for future menus)."""
        return self.x <= px <= self.right and self.y <= py <= self.bottom

    def inset(self, pad_x: float, pad_y: float) -> Rect:
        """Return an inner rectangle shrunk by (pad_x, pad_y) on both sides."""
        return Rect(
            x=self.x + pad_x,
            y=self.y + pad_y,
            width=max(0.0, self.width - 2.0 * pad_x),
            height=max(0.0, self.height - 2.0 * pad_y),
        )


def resolve_anchor_rect(
    anchor: Anchor,
    offset_x: float,
    offset_y: float,
    width: float,
    height: float,
    viewport_width: float,
    viewport_height: float,
) -> Rect:
    """Compute a Rect from an Anchor and signed logical offsets (+X right, +Y down)."""
    if anchor in (Anchor.TOP_LEFT, Anchor.CENTER_LEFT, Anchor.BOTTOM_LEFT):
        x = offset_x
    elif anchor in (Anchor.TOP_CENTER, Anchor.CENTER, Anchor.BOTTOM_CENTER):
        x = (viewport_width - width) * 0.5 + offset_x
    else:
        x = viewport_width - width + offset_x

    if anchor in (Anchor.TOP_LEFT, Anchor.TOP_CENTER, Anchor.TOP_RIGHT):
        y = offset_y
    elif anchor in (Anchor.CENTER_LEFT, Anchor.CENTER, Anchor.CENTER_RIGHT):
        y = (viewport_height - height) * 0.5 + offset_y
    else:
        y = viewport_height - height + offset_y

    return Rect(x=x, y=y, width=width, height=height)


class UIElement(ABC):
    """Base interface for all composable 2D UI widgets.

    Subclass this to build custom widgets (such as menu buttons or tables).
    All sizes and coordinates are expressed in logical pixels scaled against
    ``UIRenderer.reference_height`` (default 700 px).

    Configuration:
        visible: Toggle whether the widget participates in layout and drawing.
            When ``False``, ``measure()`` returns ``(0.0, 0.0)`` and ``render_in()``
            clears ``last_rect`` without drawing.

    Attributes:
        last_rect: Screen-space ``Rect`` recorded during the most recent
            ``render_in()`` call, or ``None`` if hidden/unrendered. Useful for
            pointer hit-testing (``widget.last_rect.contains(x, y)``) in menus.

    Implementing a custom widget:
        1. Implement ``measure(renderer) -> (width, height)``.
        2. Implement ``draw(renderer, rect)`` to render inside ``rect``.
        3. Call ``child.render_in(renderer, child_rect)`` for any nested children.
    """

    def __init__(self, *, visible: bool = True) -> None:
        self.visible = visible
        self.last_rect: Rect | None = None

    @abstractmethod
    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        """Return preferred (width, height) in logical pixels."""

    @abstractmethod
    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        """Draw this component within the given logical rectangle."""

    def render_in(self, renderer: UIRenderer, rect: Rect) -> None:
        """Record layout bounds and draw if visible."""
        if not self.visible:
            self.last_rect = None
            return
        self.last_rect = rect
        self.draw(renderer, rect)


class AnchoredElement:
    """Binds a top-level ``UIElement`` to a screen ``Anchor`` and signed logical offset.

    Use this to pin HUD groups or centered menu modals to viewport edges/corners so
    they stay properly positioned across window resizes and aspect ratio changes.

    Configuration:
        element: Top-level ``UIElement`` to position and draw.
        anchor: Viewport reference point from ``Anchor`` (e.g. ``Anchor.TOP_LEFT``,
            ``Anchor.TOP_RIGHT``, ``Anchor.BOTTOM_LEFT``, ``Anchor.CENTER``).
        offset_x: Signed horizontal offset in logical pixels (``+`` moves right,
            ``-`` moves left; e.g. use ``-20.0`` with ``Anchor.TOP_RIGHT`` for a 20 px margin).
        offset_y: Signed vertical offset in logical pixels (``+`` moves down,
            ``-`` moves up; e.g. use ``-20.0`` with ``Anchor.BOTTOM_LEFT`` for a 20 px margin).

    Example:
        pause_overlay = AnchoredElement(pause_modal, Anchor.CENTER, offset_x=0.0, offset_y=0.0)
        pause_overlay.draw(ui_renderer, viewport_w, viewport_h)
    """

    def __init__(
        self,
        element: UIElement,
        anchor: Anchor,
        offset_x: float = 0.0,
        offset_y: float = 0.0,
    ) -> None:
        self.element = element
        self.anchor = anchor
        self.offset_x = offset_x
        self.offset_y = offset_y

    def resolve_rect(
        self,
        renderer: UIRenderer,
        viewport_width: float,
        viewport_height: float,
    ) -> Rect:
        width, height = self.element.measure(renderer)
        return resolve_anchor_rect(
            self.anchor,
            self.offset_x,
            self.offset_y,
            width,
            height,
            viewport_width,
            viewport_height,
        )

    def draw(
        self,
        renderer: UIRenderer,
        viewport_width: float,
        viewport_height: float,
    ) -> None:
        if not self.element.visible:
            self.element.last_rect = None
            return
        rect = self.resolve_rect(renderer, viewport_width, viewport_height)
        self.element.render_in(renderer, rect)
