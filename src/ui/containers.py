"""Layout and surface containers (Stack, Panel) built on UIElement."""

from __future__ import annotations

from src.ui.base import Alignment, Direction, Rect, UIElement
from src.ui.core import ColorRGBA, UIRenderer
from src.ui.theme import (
    DROP_SHADOW,
    METAL_BEVEL_DARK,
    METAL_BEVEL_LIGHT,
    METAL_FACE,
    OUTLINE_DARK,
)


class Stack(UIElement):
    """Linear layout container arranging child widgets in a vertical column or horizontal row.

    Hidden children (``child.visible == False``) are automatically skipped when
    measuring and positioning. Mutate ``stack.children`` to add/remove items dynamically.

    Configuration:
        children: Initial list of ``UIElement`` instances (defaults to empty list).
        direction: Main layout axis — ``Direction.VERTICAL`` (top-to-bottom) or
            ``Direction.HORIZONTAL`` (left-to-right).
        gap: Spacing in logical pixels inserted between consecutive visible children.
        align: Cross-axis alignment inside the stack's ``Rect``:
            - ``Alignment.START``: left (vertical) or top (horizontal)
            - ``Alignment.CENTER``: centered along the cross-axis
            - ``Alignment.END``: right (vertical) or bottom (horizontal)
            - ``Alignment.STRETCH``: expand every child to match the stack's cross-axis size
        visible: Whether the stack and all its children are measured and drawn.

    Example:
        menu_buttons = Stack(
            [resume_btn, leaderboard_btn, quit_btn],
            direction=Direction.VERTICAL,
            gap=12.0,
            align=Alignment.STRETCH,
        )
    """

    def __init__(
        self,
        children: list[UIElement] | None = None,
        *,
        direction: Direction = Direction.VERTICAL,
        gap: float = 8.0,
        align: Alignment = Alignment.START,
        visible: bool = True,
    ) -> None:
        super().__init__(visible=visible)
        self.children: list[UIElement] = list(children) if children is not None else []
        self.direction = direction
        self.gap = gap
        self.align = align

    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        if not self.visible:
            return (0.0, 0.0)
        visible_children = [child for child in self.children if child.visible]
        if not visible_children:
            return (0.0, 0.0)

        sizes = [child.measure(renderer) for child in visible_children]
        total_gap = self.gap * (len(sizes) - 1)
        if self.direction == Direction.VERTICAL:
            width = max(w for w, _ in sizes)
            height = sum(h for _, h in sizes) + total_gap
        else:
            width = sum(w for w, _ in sizes) + total_gap
            height = max(h for _, h in sizes)
        return (width, height)

    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        visible_children = [child for child in self.children if child.visible]
        if not visible_children:
            return

        cursor = rect.y if self.direction == Direction.VERTICAL else rect.x
        for child in visible_children:
            child_w, child_h = child.measure(renderer)
            if self.direction == Direction.VERTICAL:
                if self.align == Alignment.STRETCH:
                    x, w = rect.x, rect.width
                elif self.align == Alignment.CENTER:
                    x, w = rect.x + (rect.width - child_w) * 0.5, child_w
                elif self.align == Alignment.END:
                    x, w = rect.right - child_w, child_w
                else:
                    x, w = rect.x, child_w
                child_rect = Rect(x, cursor, w, child_h)
                cursor += child_h + self.gap
            else:
                if self.align == Alignment.STRETCH:
                    y, h = rect.y, rect.height
                elif self.align == Alignment.CENTER:
                    y, h = rect.y + (rect.height - child_h) * 0.5, child_h
                elif self.align == Alignment.END:
                    y, h = rect.bottom - child_h, child_h
                else:
                    y, h = rect.y, child_h
                child_rect = Rect(cursor, y, child_w, h)
                cursor += child_w + self.gap

            child.render_in(renderer, child_rect)


class Panel(UIElement):
    """Beveled chamfered metal / road-sign container wrapping a single child widget.

    Defaults to MonkeySwing's warm industrial metal plate look; swap face/bevel colors
    using the palette constants (``SIGN_YELLOW_*``, ``STEEL_*``, ``METAL_INSET``) or
    custom RGBA tuples to build signs, modals, inset displays, or future menu buttons.

    Configuration:
        child: Single nested ``UIElement`` (use a ``Stack`` to group multiple children),
            or ``None`` for a decorative empty plate.
        padding: ``(pad_x, pad_y)`` inner spacing between the bevel frame and ``child``.
        background_color: RGBA color of the central plate face.
        top_bevel_color: RGBA highlight along the top/left inner rim (``None`` disables bevel).
        bottom_bevel_color: RGBA shadow along the bottom/right inner rim (``None`` disables bevel).
        bevel_size: Thickness of the 3D bevel rim in logical pixels (``0.0`` = flat panel).
        border_color: RGBA crisp polygonal outer outline (``None`` disables outline).
        border_width: Outer outline thickness in logical pixels.
        corner_cut: 45-degree chamfer length on all four corners (``0.0`` = sharp corners).
        corner_radius: Rounded corner radius used when ``corner_cut == 0.0``.
        skew_x: Optional horizontal parallelogram shear in logical pixels.
        taper_right: Optional inward slant of the right edge in pixels (for gauge housings).
        side_lugs: When ``True``, draws small metallic mounting ears on the left/right edges.
        shadow_offset: ``(dx, dy)`` drop-shadow offset behind the plate (``None`` disables shadow).
        shadow_color: RGBA drop-shadow color when ``shadow_offset`` is set.
        min_width: Minimum outer width in logical pixels (``0.0`` fits tightly to ``child``).
        min_height: Minimum outer height in logical pixels (``0.0`` fits tightly to ``child``).
        visible: Whether the panel and its child are measured and drawn.

    Example:
        pause_modal = Panel(
            menu_stack,
            padding=(24.0, 20.0),
            background_color=METAL_FACE,
            corner_cut=8.0,
            min_width=320.0,
        )
    """

    def __init__(
        self,
        child: UIElement | None = None,
        *,
        padding: tuple[float, float] = (14.0, 9.0),
        background_color: ColorRGBA = METAL_FACE,
        top_bevel_color: ColorRGBA | None = METAL_BEVEL_LIGHT,
        bottom_bevel_color: ColorRGBA | None = METAL_BEVEL_DARK,
        bevel_size: float = 3.0,
        border_color: ColorRGBA | None = OUTLINE_DARK,
        border_width: float = 2.5,
        corner_cut: float = 6.0,
        corner_radius: float = 0.0,
        skew_x: float = 0.0,
        taper_right: float = 0.0,
        side_lugs: bool = False,
        shadow_offset: tuple[float, float] | None = (0.0, 3.0),
        shadow_color: ColorRGBA | None = DROP_SHADOW,
        min_width: float = 0.0,
        min_height: float = 0.0,
        visible: bool = True,
    ) -> None:
        super().__init__(visible=visible)
        self.child = child
        self.padding = padding
        self.background_color = background_color
        self.top_bevel_color = top_bevel_color
        self.bottom_bevel_color = bottom_bevel_color
        self.bevel_size = bevel_size
        self.border_color = border_color
        self.border_width = border_width
        self.corner_cut = corner_cut
        self.corner_radius = corner_radius
        self.skew_x = skew_x
        self.taper_right = taper_right
        self.side_lugs = side_lugs
        self.shadow_offset = shadow_offset
        self.shadow_color = shadow_color
        self.min_width = min_width
        self.min_height = min_height

    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        if not self.visible:
            return (0.0, 0.0)
        child_w, child_h = (
            self.child.measure(renderer)
            if self.child is not None and self.child.visible
            else (0.0, 0.0)
        )
        pad_x, pad_y = self.padding
        frame = (self.border_width if self.border_color is not None else 0.0) + self.bevel_size
        return (
            max(self.min_width, child_w + 2.0 * (pad_x + frame) + self.taper_right * 0.65),
            max(self.min_height, child_h + 2.0 * (pad_y + frame)),
        )

    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        if self.side_lugs:
            lug_w = 8.0
            lug_h = min(14.0, rect.height * 0.42)
            lug_y = rect.center_y - lug_h * 0.5
            for lx in (rect.x - lug_w + 2.0, rect.right - 2.0):
                renderer.draw_rect(
                    lx,
                    lug_y,
                    lug_w,
                    lug_h,
                    self.background_color,
                    border_color=self.border_color,
                    border_width=2.0,
                    corner_cut=2.0,
                    top_bevel_color=self.top_bevel_color,
                    bottom_bevel_color=self.bottom_bevel_color,
                    bevel_size=1.5,
                )

        renderer.draw_rect(
            rect.x,
            rect.y,
            rect.width,
            rect.height,
            self.background_color,
            border_color=self.border_color,
            border_width=self.border_width,
            corner_radius=self.corner_radius,
            corner_cut=self.corner_cut,
            skew_x=self.skew_x,
            taper_right=self.taper_right,
            shadow_offset=self.shadow_offset,
            shadow_color=self.shadow_color,
            top_bevel_color=self.top_bevel_color,
            bottom_bevel_color=self.bottom_bevel_color,
            bevel_size=self.bevel_size,
        )

        if self.child is not None and self.child.visible:
            pad_x, pad_y = self.padding
            frame = (self.border_width if self.border_color is not None else 0.0) + self.bevel_size
            content_rect = Rect(
                x=rect.x + frame + pad_x,
                y=rect.y + frame + pad_y,
                width=max(0.0, rect.width - 2.0 * (frame + pad_x) - self.taper_right * 0.65),
                height=max(0.0, rect.height - 2.0 * (frame + pad_y)),
            )
            self.child.render_in(renderer, content_rect)
