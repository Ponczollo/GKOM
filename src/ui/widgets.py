"""Display widgets (Text, Icon, IconText, ProgressBar) built on UIElement."""

from __future__ import annotations

from src.texture import Texture
from src.ui.base import Alignment, Rect, UIElement
from src.ui.core import ColorRGBA, UIRenderer, build_rect_vertices
from src.ui.theme import OUTLINE_DARK


class Text(UIElement):
    """Single-line TrueType text label backed by ``UIRenderer``'s LRU texture cache.

    Configuration:
        text: Initial string to display; mutate ``widget.text`` at any time to update.
        font_size: Logical height in pixels (rendered at 2x supersampling for crisp edges).
        bold: Use ``UIRenderer.bold_font_path`` when ``True``, else ``font_path``.
        color: RGBA fill tuple with components in ``[0.0, 1.0]``.
        shadow_color: Optional RGBA drop-shadow color (``None`` disables shadow).
        shadow_offset: ``(dx, dy)`` shadow offset in logical pixels when ``shadow_color`` is set.
        stroke_width: Optional outline thickness in logical pixels (``0.0`` disables outline).
        stroke_color: RGBA color of the outline when ``stroke_width > 0``.
        min_width: Minimum measured width in logical pixels; set this on live counters
            (timers, scores) to prevent surrounding panels from jittering as digits change.
        align: Horizontal placement inside the allocated ``Rect`` (``Alignment.START``,
            ``CENTER``, or ``END``). Vertical placement is always centered.
        visible: Whether the label is measured and drawn.

    Example:
        label = Text(
            "PAUSED",
            font_size=34,
            color=SIGN_DARK_TEXT,
            min_width=160.0,
            align=Alignment.CENTER,
        )
    """

    def __init__(
        self,
        text: str = "",
        *,
        font_size: int = 20,
        bold: bool = True,
        color: ColorRGBA = (0.96, 0.94, 0.90, 1.0),
        shadow_color: ColorRGBA | None = None,
        shadow_offset: tuple[float, float] = (1.5, 1.5),
        stroke_width: float = 0.0,
        stroke_color: ColorRGBA | None = OUTLINE_DARK,
        min_width: float = 0.0,
        align: Alignment = Alignment.START,
        visible: bool = True,
    ) -> None:
        super().__init__(visible=visible)
        self.text = text
        self.font_size = font_size
        self.bold = bold
        self.color = color
        self.shadow_color = shadow_color
        self.shadow_offset = shadow_offset
        self.stroke_width = stroke_width
        self.stroke_color = stroke_color
        self.min_width = min_width
        self.align = align

    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        if not self.visible:
            return (0.0, 0.0)
        text_w, text_h = renderer.measure_text(
            self.text,
            font_size=self.font_size,
            bold=self.bold,
            color=self.color,
            shadow_color=self.shadow_color,
            shadow_offset=self.shadow_offset,
            stroke_width=self.stroke_width,
            stroke_color=self.stroke_color,
        )
        return (max(self.min_width, text_w), text_h)

    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        if not self.text:
            return
        text_w, text_h = renderer.measure_text(
            self.text,
            font_size=self.font_size,
            bold=self.bold,
            color=self.color,
            shadow_color=self.shadow_color,
            shadow_offset=self.shadow_offset,
            stroke_width=self.stroke_width,
            stroke_color=self.stroke_color,
        )
        if self.align == Alignment.CENTER:
            draw_x = rect.x + (rect.width - text_w) * 0.5
        elif self.align == Alignment.END:
            draw_x = rect.right - text_w
        else:
            draw_x = rect.x
        draw_y = rect.y + (rect.height - text_h) * 0.5
        renderer.draw_text(
            self.text,
            draw_x,
            draw_y,
            font_size=self.font_size,
            bold=self.bold,
            color=self.color,
            shadow_color=self.shadow_color,
            shadow_offset=self.shadow_offset,
            stroke_width=self.stroke_width,
            stroke_color=self.stroke_color,
        )


class Icon(UIElement):
    """2D RGBA textured icon with a safe colored placeholder if the texture is missing.

    Configuration:
        texture: ``Texture`` to draw (e.g. from ``Texture.from_file(path, clamp=True)``),
            or ``None`` to draw a chamfered ``fallback_color`` badge instead of failing.
            Mutate ``widget.texture`` at runtime to swap icons (e.g. full vs. empty heart).
        size: ``(width, height)`` in logical pixels; centered within its assigned ``Rect``.
        tint: RGBA multiplier applied to the texture (default white = unmodified colors).
        fallback_color: RGBA fill used only when ``texture is None``.
        visible: Whether the icon is measured and drawn.

    Example:
        heart = Icon(heart_tex, size=(28.0, 28.0))
    """

    def __init__(
        self,
        texture: Texture | None,
        *,
        size: tuple[float, float] = (28.0, 28.0),
        tint: ColorRGBA = (1.0, 1.0, 1.0, 1.0),
        fallback_color: ColorRGBA = (0.85, 0.85, 0.85, 0.9),
        visible: bool = True,
    ) -> None:
        super().__init__(visible=visible)
        self.texture = texture
        self.size = size
        self.tint = tint
        self.fallback_color = fallback_color

    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        if not self.visible:
            return (0.0, 0.0)
        return self.size

    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        icon_w, icon_h = self.size
        draw_x = rect.x + (rect.width - icon_w) * 0.5
        draw_y = rect.y + (rect.height - icon_h) * 0.5
        if self.texture is not None:
            renderer.draw_texture(self.texture, draw_x, draw_y, icon_w, icon_h, tint=self.tint)
        else:
            renderer.draw_rect(
                draw_x,
                draw_y,
                icon_w,
                icon_h,
                self.fallback_color,
                border_color=OUTLINE_DARK,
                border_width=2.0,
                corner_cut=3.0,
            )


class IconText(UIElement):
    """Horizontal pair combining an ``Icon`` and a ``Text`` label, vertically centered.

    Exposes convenience ``.text`` and ``.texture`` properties that forward directly
    to ``self.label.text`` and ``self.icon.texture`` for easy live updates.

    Configuration:
        texture: ``Texture`` for the icon (or ``None`` for fallback badge).
        text: Initial label string.
        icon_size: ``(width, height)`` of the icon in logical pixels.
        font_size: Logical font size of the label.
        bold: Whether to use the bold font face.
        text_color: RGBA fill color of the label text.
        shadow_color: Optional RGBA text shadow color (``None`` disables shadow).
        shadow_offset: ``(dx, dy)`` text shadow offset in logical pixels.
        stroke_width: Optional text outline thickness (``0.0`` disables outline).
        stroke_color: RGBA color of the text outline when ``stroke_width > 0``.
        icon_tint: RGBA color multiplier applied to the icon texture.
        gap: Horizontal spacing in logical pixels between the icon and the label.
        icon_on_right: Place the icon to the right of the text when ``True`` (default left).
        min_text_width: Minimum reserved width for the text portion to prevent jitter.
        visible: Whether the pair is measured and drawn.

    Example:
        kills = IconText(
            zombie_tex,
            "47",
            icon_size=(30.0, 30.0),
            font_size=27,
            text_color=(0.58, 0.88, 0.36, 1.0),
            stroke_width=1.2,
            gap=9.0,
        )
        kills.text = "48"
    """

    def __init__(
        self,
        texture: Texture | None,
        text: str = "",
        *,
        icon_size: tuple[float, float] = (28.0, 28.0),
        font_size: int = 22,
        bold: bool = True,
        text_color: ColorRGBA = (0.96, 0.94, 0.90, 1.0),
        shadow_color: ColorRGBA | None = None,
        shadow_offset: tuple[float, float] = (1.5, 1.5),
        stroke_width: float = 0.0,
        stroke_color: ColorRGBA | None = OUTLINE_DARK,
        icon_tint: ColorRGBA = (1.0, 1.0, 1.0, 1.0),
        gap: float = 8.0,
        icon_on_right: bool = False,
        min_text_width: float = 0.0,
        visible: bool = True,
    ) -> None:
        super().__init__(visible=visible)
        self.icon = Icon(texture, size=icon_size, tint=icon_tint)
        self.label = Text(
            text,
            font_size=font_size,
            bold=bold,
            color=text_color,
            shadow_color=shadow_color,
            shadow_offset=shadow_offset,
            stroke_width=stroke_width,
            stroke_color=stroke_color,
            min_width=min_text_width,
        )
        self.gap = gap
        self.icon_on_right = icon_on_right

    @property
    def text(self) -> str:
        return self.label.text

    @text.setter
    def text(self, value: str) -> None:
        self.label.text = value

    @property
    def texture(self) -> Texture | None:
        return self.icon.texture

    @texture.setter
    def texture(self, value: Texture | None) -> None:
        self.icon.texture = value

    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        if not self.visible:
            return (0.0, 0.0)
        icon_w, icon_h = self.icon.measure(renderer)
        text_w, text_h = self.label.measure(renderer)
        return (icon_w + self.gap + text_w, max(icon_h, text_h))

    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        icon_w, icon_h = self.icon.measure(renderer)
        text_w, text_h = self.label.measure(renderer)

        icon_y = rect.y + (rect.height - icon_h) * 0.5
        text_y = rect.y + (rect.height - text_h) * 0.5

        if self.icon_on_right:
            text_rect = Rect(rect.x, text_y, text_w, text_h)
            icon_rect = Rect(rect.x + text_w + self.gap, icon_y, icon_w, icon_h)
        else:
            icon_rect = Rect(rect.x, icon_y, icon_w, icon_h)
            text_rect = Rect(rect.x + icon_w + self.gap, text_y, text_w, text_h)

        self.icon.render_in(renderer, icon_rect)
        self.label.render_in(renderer, text_rect)


class ProgressBar(UIElement):
    """Recessed horizontal progress meter with configurable slanted discrete segments.

    Mutate ``bar.value`` (automatically clamped to ``[0.0, 1.0]``) to update fill.
    Set ``segments=1`` and ``segment_skew=0.0`` for a smooth continuous bar instead
    of discrete slanted cells.

    Configuration:
        value: Initial progress fraction in ``[0.0, 1.0]``.
        width: Total outer bar width in logical pixels.
        height: Total outer bar height in logical pixels.
        fill_color: RGBA color of filled segments (a brighter top highlight is auto-derived).
        background_color: RGBA color of the recessed empty channel.
        border_color: RGBA outline color around the channel (``None`` disables border).
        border_width: Outline thickness in logical pixels.
        taper_right: Inward horizontal slant of the right edge in pixels (``0.0`` = straight).
        segments: Number of discrete cells across the bar (``1`` = single continuous bar).
        segment_gap: Horizontal spacing in logical pixels between adjacent segments.
        segment_skew: Horizontal shear in pixels applied to each segment cell.
        visible: Whether the bar is measured and drawn.

    Example:
        boost_bar = ProgressBar(
            value=0.64,
            width=156.0,
            height=15.0,
            fill_color=(0.27, 0.84, 1.0, 1.0),
            segments=10,
            taper_right=6.0,
        )
        boost_bar.value = remaining / duration
    """

    def __init__(
        self,
        value: float = 1.0,
        *,
        width: float = 160.0,
        height: float = 14.0,
        fill_color: ColorRGBA = (0.38, 0.78, 0.95, 1.0),
        background_color: ColorRGBA = (0.21, 0.21, 0.20, 1.0),
        border_color: ColorRGBA | None = OUTLINE_DARK,
        border_width: float = 2.0,
        taper_right: float = 5.0,
        segments: int = 10,
        segment_gap: float = 3.0,
        segment_skew: float = 5.0,
        visible: bool = True,
    ) -> None:
        super().__init__(visible=visible)
        self.value = value
        self.width = width
        self.height = height
        self.fill_color = fill_color
        self.background_color = background_color
        self.border_color = border_color
        self.border_width = border_width
        self.taper_right = taper_right
        self.segments = max(1, segments)
        self.segment_gap = segment_gap
        self.segment_skew = segment_skew

    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        if not self.visible:
            return (0.0, 0.0)
        return (self.width, self.height)

    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        renderer.draw_rect(
            rect.x,
            rect.y,
            rect.width,
            rect.height,
            self.background_color,
            border_color=self.border_color,
            border_width=self.border_width,
            taper_right=self.taper_right,
        )

        clamped = max(0.0, min(1.0, self.value))
        if clamped <= 0.0:
            return

        bw = self.border_width if self.border_color is not None else 0.0
        pad_x = bw + 3.0
        pad_y = bw + 2.0
        inner_x = rect.x + pad_x
        inner_y = rect.y + pad_y
        inner_h = max(0.0, rect.height - 2.0 * pad_y)
        inner_w = max(0.0, rect.width - 2.0 * pad_x - self.taper_right * 0.65)
        if inner_w <= 0.0 or inner_h <= 0.0:
            return

        n = self.segments
        seg_w = (inner_w - self.segment_gap * (n - 1)) / n
        if seg_w <= 1.0:
            return

        filled_units = clamped * n
        hi_color: ColorRGBA = (
            min(1.0, self.fill_color[0] + 0.18),
            min(1.0, self.fill_color[1] + 0.18),
            min(1.0, self.fill_color[2] + 0.18),
            self.fill_color[3],
        )

        for i in range(n):
            seg_fill = max(0.0, min(1.0, filled_units - i))
            if seg_fill <= 0.02:
                break
            sx = inner_x + i * (seg_w + self.segment_gap)
            sw = seg_w * seg_fill
            verts = build_rect_vertices(sx, inner_y, sw, inner_h, skew_x=self.segment_skew)
            renderer.draw_polygon(verts, self.fill_color)
            if inner_h >= 5.0:
                hi_h = max(2.0, inner_h * 0.30)
                hi_skew = self.segment_skew * (hi_h / inner_h)
                top_shift = (self.segment_skew - hi_skew) * 0.5
                hi_verts = build_rect_vertices(sx + top_shift, inner_y, sw, hi_h, skew_x=hi_skew)
                renderer.draw_polygon(hi_verts, hi_color)
