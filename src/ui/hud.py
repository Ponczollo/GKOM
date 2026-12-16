"""Gameplay HUD view styled as beveled highway road-signs and metallic industrial gauges."""

from __future__ import annotations

from pathlib import Path

from src.game_state import GameState, TimedItem
from src.texture import Texture
from src.ui.base import (
    Alignment,
    Anchor,
    AnchoredElement,
    Direction,
    Rect,
    UIElement,
)
from src.ui.containers import Panel, Stack
from src.ui.core import ASSETS_DIR, ColorRGBA, UIRenderer
from src.ui.theme import (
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

UI_ICONS_DIR = ASSETS_DIR / "textures" / "ui"

HUD_MARGIN_X = 20.0
HUD_MARGIN_Y = 20.0
CREAM_TEXT: ColorRGBA = (0.95, 0.93, 0.88, 1.0)
ZOMBIE_GREEN: ColorRGBA = (0.58, 0.88, 0.36, 1.0)
DEFAULT_TIMED_BAR_COLOR: ColorRGBA = (0.38, 0.78, 0.95, 1.0)


MAX_DISPLAY_SECONDS = 99 * 60 + 59


def _format_compact(n: int, tiers: tuple[tuple[int, str], ...], overflow: str) -> str:
    """Truncate and format a large integer across (unit_size, suffix) tiers."""
    for unit, suffix in tiers:
        if n < unit * 100:
            return f"{(n // (unit // 10)) / 10:.1f}{suffix}"
        if n < unit * 1_000:
            return f"{n // unit}{suffix}"
    return overflow


def format_score(score: int) -> str:
    """Format score with space separators up to 9 digits, then compact (e.g. 1.2B, 999T+)."""
    n = max(0, int(score))
    if n < 1_000_000_000:
        return f"{n:,}".replace(",", " ")
    return _format_compact(
        n,
        ((1_000_000_000, "B"), (1_000_000_000_000, "T")),
        "999T+",
    )


def format_count(count: int) -> str:
    """Format a counter compactly so large values never overflow (e.g. 47, 12.4K, 1.2M)."""
    n = max(0, int(count))
    if n < 10_000:
        return str(n)
    return _format_compact(
        n,
        ((1_000, "K"), (1_000_000, "M"), (1_000_000_000, "B")),
        "999B+",
    )


def format_time(seconds: float) -> str:
    """Format elapsed seconds as MM:SS, capped at 99:59+."""
    total_seconds = max(0, int(seconds))
    if total_seconds > MAX_DISPLAY_SECONDS:
        return "99:59+"
    minutes, secs = divmod(total_seconds, 60)
    return f"{minutes:02d}:{secs:02d}"


def _draw_metal_strut(renderer: UIRenderer, x: float, y: float, width: float, height: float) -> None:
    """Draw a small outlined industrial mounting post connecting two plates."""
    if height <= 0.0 or width <= 0.0:
        return
    renderer.draw_rect(
        x,
        y,
        width,
        height,
        METAL_FACE,
        border_color=OUTLINE_DARK,
        border_width=2.0,
        top_bevel_color=METAL_BEVEL_LIGHT,
        bottom_bevel_color=METAL_BEVEL_DARK,
        bevel_size=1.5,
    )


class _TimedGaugeCard(UIElement):
    """Two-part industrial power-up gauge: chamfered icon socket + tapered meter housing.

    Configuration:
        icon_texture: ``Texture`` drawn inside the left icon socket (or ``None`` for fallback).
        label: Power-up title shown in uppercase inside the recessed header strip.
        remaining_text: Formatted remaining duration (e.g. ``"6.4s"``) tinted with ``bar_color``.
        progress: Remaining fraction in ``[0.0, 1.0]`` forwarded to the segmented ``ProgressBar``.
        bar_color: RGBA color used for both the remaining-time label and gauge segments.
        use_steel_casing: When ``True``, styles the housing in steel-blue (``STEEL_*``);
            when ``False``, uses warm industrial gunmetal (``METAL_*``).
    """

    def __init__(
        self,
        icon_texture: Texture | None,
        label: str,
        remaining_text: str,
        progress: float,
        bar_color: ColorRGBA,
        *,
        use_steel_casing: bool = False,
    ) -> None:
        super().__init__()
        face = STEEL_FACE if use_steel_casing else METAL_FACE
        bevel_hi = STEEL_BEVEL_LIGHT if use_steel_casing else METAL_BEVEL_LIGHT
        bevel_lo = STEEL_BEVEL_DARK if use_steel_casing else METAL_BEVEL_DARK
        inset_bg = STEEL_INSET if use_steel_casing else METAL_INSET

        self.socket_panel = Panel(
            Icon(icon_texture, size=(36.0, 36.0)),
            padding=(7.0, 6.0),
            background_color=face,
            top_bevel_color=bevel_hi,
            bottom_bevel_color=bevel_lo,
            bevel_size=3.0,
            border_width=2.5,
            corner_cut=5.0,
            min_width=58.0,
            min_height=58.0,
        )

        self._remaining_label = Text(remaining_text, font_size=15, bold=True, color=bar_color)
        header_text = Stack(
            [
                Text(label.upper(), font_size=15, bold=True, color=CREAM_TEXT),
                self._remaining_label,
            ],
            direction=Direction.HORIZONTAL,
            gap=10.0,
            align=Alignment.CENTER,
        )
        header_inset = Panel(
            header_text,
            padding=(9.0, 3.0),
            background_color=inset_bg,
            top_bevel_color=None,
            bottom_bevel_color=None,
            bevel_size=0.0,
            border_width=1.5,
            corner_cut=0.0,
            taper_right=6.0,
            shadow_offset=None,
        )
        self._meter = ProgressBar(
            value=progress,
            width=156.0,
            height=15.0,
            fill_color=bar_color,
            taper_right=6.0,
            segments=10,
            segment_gap=3.0,
            segment_skew=5.0,
        )
        self.body_panel = Panel(
            Stack(
                [header_inset, self._meter],
                direction=Direction.VERTICAL,
                gap=4.0,
                align=Alignment.START,
            ),
            padding=(12.0, 5.0),
            background_color=face,
            top_bevel_color=bevel_hi,
            bottom_bevel_color=bevel_lo,
            bevel_size=2.5,
            border_width=2.5,
            corner_cut=4.0,
            taper_right=14.0,
            min_height=50.0,
        )
        self._left_tab_color = face
        self._left_tab_hi = bevel_hi
        self._left_tab_lo = bevel_lo

    def update(self, remaining_text: str, progress: float) -> None:
        """Update live remaining-time readout and progress bar fill in place."""
        self._remaining_label.text = remaining_text
        self._meter.value = progress

    def measure(self, renderer: UIRenderer) -> tuple[float, float]:
        sw, sh = self.socket_panel.measure(renderer)
        bw, bh = self.body_panel.measure(renderer)
        # Overlap slightly so socket clamps cleanly over the left edge of the gauge housing
        return (6.0 + sw + bw - 8.0, max(sh, bh))

    def draw(self, renderer: UIRenderer, rect: Rect) -> None:
        sw, sh = self.socket_panel.measure(renderer)
        bw, bh = self.body_panel.measure(renderer)

        # Left mounting flange tab behind the icon socket
        tab_h = sh * 0.72
        renderer.draw_rect(
            rect.x,
            rect.center_y - tab_h * 0.5,
            10.0,
            tab_h,
            self._left_tab_color,
            border_color=OUTLINE_DARK,
            border_width=2.0,
            corner_cut=3.0,
            top_bevel_color=self._left_tab_hi,
            bottom_bevel_color=self._left_tab_lo,
            bevel_size=1.5,
        )

        # Draw tapered right gauge housing first, then icon socket clamping cleanly on top
        body_x = rect.x + 6.0 + sw - 8.0
        body_y = rect.center_y - bh * 0.5
        self.body_panel.render_in(renderer, Rect(body_x, body_y, bw, bh))

        socket_x = rect.x + 6.0
        socket_y = rect.center_y - sh * 0.5
        self.socket_panel.render_in(renderer, Rect(socket_x, socket_y, sw, sh))


class HUD:
    """Pure presentation HUD view driven exclusively by a ``GameState`` snapshot.

    Contains no gameplay logic: call ``hud.render(game_state, fb_width, fb_height)``
    once per frame after the 3D scene pass, and ``hud.delete()`` on shutdown.

    Configuration:
        renderer: Optional shared ``UIRenderer`` instance. Pass the same renderer to
            ``HUD`` and future ``GameMenu`` screens so they share font and text caches.
            If omitted, ``HUD`` creates and owns a private ``UIRenderer``.
        icons_dir: Directory containing icon PNGs (defaults to ``assets/textures/ui``).
            Icons are loaded lazily by name via ``get_icon(name)`` and cached on GPU.

    Example:
        ui_renderer = UIRenderer()
        hud = HUD(renderer=ui_renderer)
        hud.render(game_state, fb_width, fb_height)
    """

    def __init__(
        self,
        *,
        renderer: UIRenderer | None = None,
        icons_dir: Path | str = UI_ICONS_DIR,
    ) -> None:
        self._owns_renderer = renderer is None
        self.renderer = renderer if renderer is not None else UIRenderer()
        self.icons_dir = Path(icons_dir)
        self._icon_textures: dict[str, Texture | None] = {}
        self._last_lives: tuple[int, int] | None = None
        self._gauge_cards: dict[tuple[str, str, str, ColorRGBA], _TimedGaugeCard] = {}

        # Top-left: yellow highway road-sign score plate + hanging metal timer plate
        self.score_widget = IconText(
            self.get_icon("score"),
            "0",
            icon_size=(36.0, 36.0),
            font_size=36,
            bold=True,
            text_color=SIGN_DARK_TEXT,
            gap=11.0,
        )
        self.score_plate = Panel(
            self.score_widget,
            padding=(16.0, 9.0),
            background_color=SIGN_YELLOW_FACE,
            top_bevel_color=SIGN_YELLOW_LIGHT,
            bottom_bevel_color=SIGN_YELLOW_DARK,
            bevel_size=3.5,
            border_width=2.5,
            corner_cut=7.0,
        )

        max_time_w = max(
            self.renderer.measure_text(sample, font_size=19, bold=True, color=CREAM_TEXT)[0]
            for sample in (*(f"{d}{d}:{d}{d}" for d in "0123456789"), "99:59+")
        )
        self.time_text = Text(
            "00:00",
            font_size=19,
            bold=True,
            color=CREAM_TEXT,
            min_width=max_time_w + 2.0,
            align=Alignment.CENTER,
        )
        self.time_inset = Panel(
            self.time_text,
            padding=(8.0, 4.0),
            background_color=METAL_INSET,
            top_bevel_color=None,
            bottom_bevel_color=None,
            bevel_size=0.0,
            border_width=1.5,
            corner_cut=2.0,
            shadow_offset=None,
        )
        self.time_plate = Panel(
            Stack(
                [Icon(self.get_icon("time"), size=(24.0, 24.0)), self.time_inset],
                direction=Direction.HORIZONTAL,
                gap=8.0,
                align=Alignment.CENTER,
            ),
            padding=(10.0, 6.0),
            background_color=METAL_FACE,
            top_bevel_color=METAL_BEVEL_LIGHT,
            bottom_bevel_color=METAL_BEVEL_DARK,
            bevel_size=2.5,
            border_width=2.5,
            corner_cut=5.0,
            side_lugs=True,
        )

        self.top_left_group = Stack(
            [self.score_plate, self.time_plate],
            direction=Direction.VERTICAL,
            gap=10.0,
            align=Alignment.START,
        )

        # Top-right: hanging metal hearts plate + zombies slayed counter plate
        self.hearts_row = Stack(
            [],
            direction=Direction.HORIZONTAL,
            gap=8.0,
            align=Alignment.CENTER,
        )
        self.hearts_plate = Panel(
            self.hearts_row,
            padding=(12.0, 8.0),
            background_color=METAL_FACE,
            top_bevel_color=METAL_BEVEL_LIGHT,
            bottom_bevel_color=METAL_BEVEL_DARK,
            bevel_size=3.0,
            border_width=2.5,
            corner_cut=6.0,
        )

        self.zombies_widget = IconText(
            self.get_icon("zombie"),
            "0",
            icon_size=(30.0, 30.0),
            font_size=27,
            bold=True,
            text_color=ZOMBIE_GREEN,
            stroke_width=1.2,
            stroke_color=OUTLINE_DARK,
            gap=9.0,
        )
        self.zombies_plate = Panel(
            self.zombies_widget,
            padding=(13.0, 7.0),
            background_color=METAL_FACE,
            top_bevel_color=METAL_BEVEL_LIGHT,
            bottom_bevel_color=METAL_BEVEL_DARK,
            bevel_size=3.0,
            border_width=2.5,
            corner_cut=6.0,
        )

        self.top_right_group = Stack(
            [self.hearts_plate, self.zombies_plate],
            direction=Direction.VERTICAL,
            gap=10.0,
            align=Alignment.END,
        )

        # Bottom-left: industrial segmented power-up gauges
        self.timed_items_stack = Stack(
            [],
            direction=Direction.VERTICAL,
            gap=10.0,
            align=Alignment.START,
            visible=False,
        )

        self.anchored_elements: list[AnchoredElement] = [
            AnchoredElement(self.top_left_group, Anchor.TOP_LEFT, HUD_MARGIN_X, HUD_MARGIN_Y),
            AnchoredElement(self.top_right_group, Anchor.TOP_RIGHT, -HUD_MARGIN_X, HUD_MARGIN_Y + 6.0),
            AnchoredElement(self.timed_items_stack, Anchor.BOTTOM_LEFT, HUD_MARGIN_X, -HUD_MARGIN_Y),
        ]

    @property
    def time_widget(self) -> Text:
        """Direct handle to the timer Text element."""
        return self.time_text

    def get_icon(self, name: str) -> Texture | None:
        """Load and cache a smooth cel-shaded RGBA icon Texture."""
        if name in self._icon_textures:
            return self._icon_textures[name]

        filename = name if name.endswith(".png") else f"{name}.png"
        path = self.icons_dir / filename
        texture = Texture.from_file(path, mipmaps=False, clamp=True) if path.is_file() else None
        self._icon_textures[name] = texture
        return texture

    def _build_timed_item_gauge(self, item: TimedItem) -> _TimedGaugeCard:
        icon_texture = self.get_icon(item.icon_name) or self.get_icon("shield")
        bar_color = item.bar_color if item.bar_color is not None else DEFAULT_TIMED_BAR_COLOR
        # Cool blue/cyan items get steel-blue industrial casing; warm items get gunmetal grey
        use_steel = bar_color[2] > bar_color[0] + 0.15
        return _TimedGaugeCard(
            icon_texture=icon_texture,
            label=item.label,
            remaining_text=f"{max(0.0, item.remaining_time):.1f}s",
            progress=item.progress,
            bar_color=bar_color,
            use_steel_casing=use_steel,
        )

    def _draw_mounting_struts(self, vw: float, vh: float) -> None:
        """Draw stout mechanical brackets hanging and linking the metal plates."""
        # Top-left: two thick vertical rods between score plate and timer plate
        tl_rect = self.anchored_elements[0].resolve_rect(self.renderer, vw, vh)
        score_w, score_h = self.score_plate.measure(self.renderer)
        time_w, _ = self.time_plate.measure(self.renderer)
        if time_w > 36.0:
            strut_y = tl_rect.y + score_h - 4.0
            strut_h = 18.0
            shared_tl_w = min(score_w, time_w)
            _draw_metal_strut(self.renderer, tl_rect.x + 20.0, strut_y, 13.0, strut_h)
            if shared_tl_w > 64.0:
                _draw_metal_strut(self.renderer, tl_rect.x + shared_tl_w - 32.0, strut_y, 13.0, strut_h)

        # Top-right: two thick hanger posts from top edge into hearts plate, plus link down to zombies plate
        tr_rect = self.anchored_elements[1].resolve_rect(self.renderer, vw, vh)
        hearts_w, hearts_h = self.hearts_plate.measure(self.renderer)
        zombies_w, _ = self.zombies_plate.measure(self.renderer)
        if self.hearts_plate.visible and hearts_w > 48.0:
            hx = tr_rect.right - hearts_w
            _draw_metal_strut(self.renderer, hx + 16.0, -3.0, 14.0, tr_rect.y + 8.0)
            _draw_metal_strut(self.renderer, tr_rect.right - 30.0, -3.0, 14.0, tr_rect.y + 8.0)
            # Stout connectors between hearts plate and zombies plate
            link_y = tr_rect.y + hearts_h - 4.0
            link_h = 18.0
            shared_w = min(hearts_w, zombies_w)
            _draw_metal_strut(self.renderer, tr_rect.right - 30.0, link_y, 13.0, link_h)
            if shared_w > 64.0:
                _draw_metal_strut(self.renderer, tr_rect.right - shared_w + 18.0, link_y, 13.0, link_h)

    def sync_state(self, state: GameState) -> None:
        """Update all HUD components from the provided GameState snapshot."""
        self.score_widget.text = format_score(state.score)
        self.time_text.text = format_time(state.elapsed_time)

        max_lives = max(0, state.max_lives)
        filled_lives = max(0, min(state.lives, max_lives))
        lives_key = (filled_lives, max_lives)
        if lives_key != self._last_lives:
            self._last_lives = lives_key
            full_heart = self.get_icon("heart")
            empty_heart = self.get_icon("heart_empty")
            self.hearts_row.children = [
                Icon(full_heart if i < filled_lives else empty_heart, size=(28.0, 28.0))
                for i in range(max_lives)
            ]
            self.hearts_plate.visible = max_lives > 0

        self.zombies_widget.text = format_count(state.zombies_slayed)

        active = [item for item in state.active_items if item.duration > 0.0 and item.remaining_time > 0.0]
        next_cards: dict[tuple[str, str, str, ColorRGBA], _TimedGaugeCard] = {}
        ordered_cards: list[UIElement] = []
        for item in active:
            bar_color = item.bar_color if item.bar_color is not None else DEFAULT_TIMED_BAR_COLOR
            card_key = (item.id, item.label, item.icon_name, bar_color)
            remaining_text = f"{max(0.0, item.remaining_time):.1f}s"
            card = self._gauge_cards.get(card_key)
            if card is None:
                card = self._build_timed_item_gauge(item)
            else:
                card.update(remaining_text, item.progress)
            next_cards[card_key] = card
            ordered_cards.append(card)
        self._gauge_cards = next_cards
        self.timed_items_stack.children = ordered_cards
        self.timed_items_stack.visible = bool(ordered_cards)

    def render(self, state: GameState, fb_width: int, fb_height: int) -> None:
        """Render the HUD overlay for the given GameState and framebuffer dimensions."""
        if fb_width <= 0 or fb_height <= 0:
            return

        self.sync_state(state)
        with self.renderer.frame(fb_width, fb_height) as (vw, vh):
            self._draw_mounting_struts(vw, vh)
            for anchored in self.anchored_elements:
                anchored.draw(self.renderer, vw, vh)

    def delete(self) -> None:
        """Release icon textures (and the UIRenderer if owned by this HUD)."""
        for texture in self._icon_textures.values():
            if texture is not None:
                texture.delete()
        self._icon_textures.clear()
        if self._owns_renderer:
            self.renderer.delete()
