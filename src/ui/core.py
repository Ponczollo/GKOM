"""2D OpenGL UI core renderer (HUD core) shared by HUD and future menus."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from math import cos, pi, sin
from pathlib import Path

from OpenGL import GL
from PIL import Image, ImageDraw, ImageFont

from src.texture import Texture

ColorRGBA = tuple[float, float, float, float]

ASSETS_DIR = Path(__file__).resolve().parent.parent.parent / "assets"
DEFAULT_FONT_PATH = ASSETS_DIR / "fonts" / "LilitaOne-Regular.ttf"
DEFAULT_BOLD_FONT_PATH = ASSETS_DIR / "fonts" / "LilitaOne-Regular.ttf"

DEFAULT_REFERENCE_HEIGHT = 700.0
_TEXT_SUPERSAMPLE = 2
_TEXT_PADDING_PX = 2
_CORNER_SEGMENTS = 6


@dataclass
class _CachedText:
    texture: Texture
    width: float
    height: float


def _color_to_rgba8(color: ColorRGBA) -> tuple[int, int, int, int]:
    return (
        int(round(max(0.0, min(1.0, color[0])) * 255)),
        int(round(max(0.0, min(1.0, color[1])) * 255)),
        int(round(max(0.0, min(1.0, color[2])) * 255)),
        int(round(max(0.0, min(1.0, color[3])) * 255)),
    )


def build_rect_vertices(
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    corner_radius: float = 0.0,
    corner_cut: float = 0.0,
    skew_x: float = 0.0,
    taper_right: float = 0.0,
    segments: int = _CORNER_SEGMENTS,
) -> list[tuple[float, float]]:
    """Build clockwise perimeter vertices (top-left origin) for a rectangle, chamfered plate, or tapered housing."""
    if width <= 0.0 or height <= 0.0:
        return []

    half_skew = skew_x * 0.5
    tr = max(0.0, min(taper_right, width * 0.45))

    def _transform(vx: float, vy: float) -> tuple[float, float]:
        t = (vy - y) / height  # 0 at top, 1 at bottom
        if half_skew != 0.0:
            vx += half_skew * (1.0 - 2.0 * t)
        return (vx, vy)

    if corner_cut > 0.0 or tr > 0.0:
        c = min(max(0.0, corner_cut), width * 0.45, height * 0.45)
        right_top = x + width
        right_bot = x + width - tr
        if c > 0.0:
            # Interpolate slope along right edge for clean chamfered top-right and bottom-right corners
            rt_x = right_top - tr * (c / height)
            rb_x = right_top - tr * ((height - c) / height)
            raw = [
                (x + c, y),
                (right_top - c, y),
                (rt_x, y + c),
                (rb_x, y + height - c),
                (right_bot - c, y + height),
                (x + c, y + height),
                (x, y + height - c),
                (x, y + c),
            ]
        else:
            raw = [
                (x, y),
                (right_top, y),
                (right_bot, y + height),
                (x, y + height),
            ]
        return [_transform(vx, vy) for vx, vy in raw]

    r = max(0.0, min(corner_radius, width * 0.5, height * 0.5))
    if r <= 0.0:
        return [
            _transform(x, y),
            _transform(x + width, y),
            _transform(x + width, y + height),
            _transform(x, y + height),
        ]

    corners = (
        (x + r, y + r, pi, 1.5 * pi),
        (x + width - r, y + r, 1.5 * pi, 2.0 * pi),
        (x + width - r, y + height - r, 0.0, 0.5 * pi),
        (x + r, y + height - r, 0.5 * pi, pi),
    )
    vertices: list[tuple[float, float]] = []
    for cx, cy, start_a, end_a in corners:
        for step in range(segments + 1):
            angle = start_a + (end_a - start_a) * (step / segments)
            vx = cx + r * cos(angle)
            vy = cy + r * sin(angle)
            vertices.append(_transform(vx, vy))
    return vertices


class UIRenderer:
    """Low-level 2D OpenGL renderer with logical scaling and cached Pillow text textures."""

    def __init__(
        self,
        *,
        reference_height: float = DEFAULT_REFERENCE_HEIGHT,
        font_path: Path | str | None = DEFAULT_FONT_PATH,
        bold_font_path: Path | str | None = DEFAULT_BOLD_FONT_PATH,
        max_text_cache: int = 256,
    ) -> None:
        self.reference_height = reference_height
        self.font_path = Path(font_path) if font_path is not None else None
        self.bold_font_path = Path(bold_font_path) if bold_font_path is not None else None
        self.max_text_cache = max(16, max_text_cache)

        self._fonts: dict[tuple[bool, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
        self._text_cache: OrderedDict[tuple, _CachedText] = OrderedDict()
        self._viewport_size: tuple[float, float] = (1000.0, reference_height)
        self._in_2d = False

    def compute_logical_size(self, fb_width: int, fb_height: int) -> tuple[float, float]:
        """Compute logical 2D viewport size scaled proportionally to reference_height."""
        if fb_width <= 0 or fb_height <= 0:
            return (0.0, 0.0)
        logical_height = self.reference_height
        logical_width = logical_height * (fb_width / fb_height)
        return (logical_width, logical_height)

    @property
    def viewport_size(self) -> tuple[float, float]:
        """Current logical (width, height) of the active 2D pass."""
        return self._viewport_size

    def begin(self, fb_width: int, fb_height: int) -> tuple[float, float]:
        """Switch OpenGL to a top-left 2D orthographic pass while preserving 3D state."""
        logical_width, logical_height = self.compute_logical_size(fb_width, fb_height)
        self._viewport_size = (logical_width, logical_height)
        if logical_width <= 0.0 or logical_height <= 0.0:
            return (0.0, 0.0)

        GL.glPushAttrib(
            GL.GL_ENABLE_BIT
            | GL.GL_COLOR_BUFFER_BIT
            | GL.GL_DEPTH_BUFFER_BIT
            | GL.GL_LINE_BIT
            | GL.GL_CURRENT_BIT
        )
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glOrtho(0.0, logical_width, logical_height, 0.0, -1.0, 1.0)

        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()
        GL.glLoadIdentity()

        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glDepthMask(GL.GL_FALSE)
        GL.glDisable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_CULL_FACE)
        GL.glDisable(GL.GL_TEXTURE_2D)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

        self._in_2d = True
        return (logical_width, logical_height)

    def end(self) -> None:
        """Restore the previous OpenGL matrices and state after 2D rendering."""
        if not self._in_2d:
            return
        self._in_2d = False

        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPopMatrix()
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPopMatrix()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPopAttrib()

    @contextmanager
    def frame(self, fb_width: int, fb_height: int) -> Iterator[tuple[float, float]]:
        """Context manager wrapping begin()/end() for a 2D UI pass."""
        viewport = self.begin(fb_width, fb_height)
        try:
            yield viewport
        finally:
            self.end()

    def draw_polygon(
        self,
        vertices: list[tuple[float, float]],
        fill_color: ColorRGBA | None = None,
        *,
        border_color: ColorRGBA | None = None,
        border_width: float = 1.0,
    ) -> None:
        """Draw a convex 2D polygon with optional fill and line stroke."""
        if len(vertices) < 3:
            return

        GL.glDisable(GL.GL_TEXTURE_2D)
        if fill_color is not None and fill_color[3] > 0.0:
            GL.glColor4f(*fill_color)
            GL.glBegin(GL.GL_POLYGON)
            for vx, vy in vertices:
                GL.glVertex2f(vx, vy)
            GL.glEnd()

        if border_color is not None and border_color[3] > 0.0 and border_width > 0.0:
            GL.glColor4f(*border_color)
            GL.glLineWidth(border_width)
            GL.glBegin(GL.GL_LINE_LOOP)
            for vx, vy in vertices:
                GL.glVertex2f(vx, vy)
            GL.glEnd()
            GL.glLineWidth(1.0)

    def draw_rect(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        fill_color: ColorRGBA | None = None,
        *,
        border_color: ColorRGBA | None = None,
        border_width: float = 0.0,
        corner_radius: float = 0.0,
        corner_cut: float = 0.0,
        skew_x: float = 0.0,
        taper_right: float = 0.0,
        shadow_offset: tuple[float, float] | None = None,
        shadow_color: ColorRGBA | None = None,
        top_bevel_color: ColorRGBA | None = None,
        bottom_bevel_color: ColorRGBA | None = None,
        bevel_size: float = 0.0,
    ) -> None:
        """Draw a 2D shape with crisp polygonal outline, optional 3D metal bevels, and drop shadow."""
        if width <= 0.0 or height <= 0.0:
            return

        has_border = border_color is not None and border_color[3] > 0.0 and border_width > 0.0
        bw = border_width if has_border else 0.0

        # 1. Optional drop shadow behind outer silhouette
        if shadow_offset is not None and shadow_color is not None and shadow_color[3] > 0.0:
            sx, sy = shadow_offset
            shadow_verts = build_rect_vertices(
                x + sx,
                y + sy,
                width,
                height,
                corner_radius=corner_radius,
                corner_cut=corner_cut,
                skew_x=skew_x,
                taper_right=taper_right,
            )
            self.draw_polygon(shadow_verts, shadow_color)

        # 2. Crisp polygonal outer border
        if has_border and border_color is not None:
            outer_verts = build_rect_vertices(
                x,
                y,
                width,
                height,
                corner_radius=corner_radius,
                corner_cut=corner_cut,
                skew_x=skew_x,
                taper_right=taper_right,
            )
            self.draw_polygon(outer_verts, border_color)

        # 3. Inner body (with optional 3D top/bottom chamfered bevel rim)
        inner_x = x + bw
        inner_y = y + bw
        inner_w = width - 2.0 * bw
        inner_h = height - 2.0 * bw
        if inner_w <= 0.0 or inner_h <= 0.0:
            return

        scale_h = inner_h / height if height > 0.0 else 1.0
        inner_skew = skew_x * scale_h
        inner_taper = taper_right * scale_h
        inner_radius = max(0.0, corner_radius - bw)
        inner_cut = max(0.0, corner_cut - bw * 0.6) if corner_cut > 0.0 else 0.0

        bv = min(max(0.0, bevel_size), inner_w * 0.25, inner_h * 0.25)
        has_bevel = bv > 0.0 and (top_bevel_color is not None or bottom_bevel_color is not None)

        if has_bevel:
            # Bottom/right darker bevel covers full inner body first
            base_bevel = bottom_bevel_color if bottom_bevel_color is not None else fill_color
            if base_bevel is not None:
                self.draw_polygon(
                    build_rect_vertices(
                        inner_x,
                        inner_y,
                        inner_w,
                        inner_h,
                        corner_radius=inner_radius,
                        corner_cut=inner_cut,
                        skew_x=inner_skew,
                        taper_right=inner_taper,
                    ),
                    base_bevel,
                )
            # Top/left bright highlight bevel inset from bottom & right by bv
            if top_bevel_color is not None and inner_w > bv and inner_h > bv:
                hi_h = inner_h - bv
                hi_scale = hi_h / inner_h
                self.draw_polygon(
                    build_rect_vertices(
                        inner_x,
                        inner_y,
                        inner_w - bv,
                        hi_h,
                        corner_radius=inner_radius,
                        corner_cut=inner_cut,
                        skew_x=inner_skew * hi_scale,
                        taper_right=inner_taper * hi_scale,
                    ),
                    top_bevel_color,
                )
            # Main center face inset by bv on all 4 sides
            if fill_color is not None and inner_w > 2.0 * bv and inner_h > 2.0 * bv:
                face_h = inner_h - 2.0 * bv
                face_scale = face_h / inner_h
                self.draw_polygon(
                    build_rect_vertices(
                        inner_x + bv,
                        inner_y + bv,
                        inner_w - 2.0 * bv,
                        face_h,
                        corner_radius=max(0.0, inner_radius - bv),
                        corner_cut=max(0.0, inner_cut - bv * 0.6) if inner_cut > 0.0 else 0.0,
                        skew_x=inner_skew * face_scale,
                        taper_right=inner_taper * face_scale,
                    ),
                    fill_color,
                )
        elif fill_color is not None and fill_color[3] > 0.0:
            self.draw_polygon(
                build_rect_vertices(
                    inner_x,
                    inner_y,
                    inner_w,
                    inner_h,
                    corner_radius=inner_radius,
                    corner_cut=inner_cut,
                    skew_x=inner_skew,
                    taper_right=inner_taper,
                ),
                fill_color,
            )

    def draw_texture(
        self,
        texture: Texture,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        tint: ColorRGBA = (1.0, 1.0, 1.0, 1.0),
    ) -> None:
        """Draw a 2D RGBA texture quad in top-left screen coordinates."""
        if width <= 0.0 or height <= 0.0:
            return

        GL.glEnable(GL.GL_TEXTURE_2D)
        texture.bind()
        GL.glColor4f(*tint)

        # Texture.from_file flips images vertically so v=1.0 is top and v=0.0 is bottom.
        GL.glBegin(GL.GL_QUADS)
        GL.glTexCoord2f(0.0, 1.0)
        GL.glVertex2f(x, y)
        GL.glTexCoord2f(1.0, 1.0)
        GL.glVertex2f(x + width, y)
        GL.glTexCoord2f(1.0, 0.0)
        GL.glVertex2f(x + width, y + height)
        GL.glTexCoord2f(0.0, 0.0)
        GL.glVertex2f(x, y + height)
        GL.glEnd()

        texture.unbind()
        GL.glDisable(GL.GL_TEXTURE_2D)

    def _get_font(self, size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        pixel_size = max(1, int(round(size * _TEXT_SUPERSAMPLE)))
        key = (bold, pixel_size)
        cached = self._fonts.get(key)
        if cached is not None:
            return cached

        candidates: list[Path] = []
        if bold and self.bold_font_path is not None:
            candidates.append(self.bold_font_path)
        if self.font_path is not None:
            candidates.append(self.font_path)

        font: ImageFont.FreeTypeFont | ImageFont.ImageFont | None = None
        for path in candidates:
            if path.is_file():
                font = ImageFont.truetype(str(path), pixel_size)
                break
        if font is None:
            font = ImageFont.load_default()

        self._fonts[key] = font
        return font

    def _get_or_render_text(
        self,
        text: str,
        *,
        font_size: int = 20,
        bold: bool = False,
        color: ColorRGBA = (1.0, 1.0, 1.0, 1.0),
        shadow_color: ColorRGBA | None = None,
        shadow_offset: tuple[float, float] = (1.5, 1.5),
        stroke_width: float = 0.0,
        stroke_color: ColorRGBA | None = None,
    ) -> _CachedText:
        rgba = _color_to_rgba8(color)
        shadow_rgba = _color_to_rgba8(shadow_color) if shadow_color is not None else None
        stroke_rgba = _color_to_rgba8(stroke_color) if stroke_color is not None and stroke_width > 0.0 else None
        stroke_px = int(round(max(0.0, stroke_width) * _TEXT_SUPERSAMPLE)) if stroke_rgba is not None else 0
        key = (text, font_size, bold, rgba, shadow_rgba, shadow_offset, stroke_px, stroke_rgba)

        cached = self._text_cache.get(key)
        if cached is not None:
            self._text_cache.move_to_end(key)
            return cached

        font = self._get_font(font_size, bold=bold)
        display_text = text if text else " "
        bbox = font.getbbox(display_text, stroke_width=stroke_px)
        text_w = max(1, int(bbox[2] - bbox[0]))
        text_h = max(1, int(bbox[3] - bbox[1]))

        pad = _TEXT_PADDING_PX * _TEXT_SUPERSAMPLE
        sx = int(round(shadow_offset[0] * _TEXT_SUPERSAMPLE)) if shadow_rgba is not None else 0
        sy = int(round(shadow_offset[1] * _TEXT_SUPERSAMPLE)) if shadow_rgba is not None else 0

        img_w = text_w + pad * 2 + abs(sx)
        img_h = text_h + pad * 2 + abs(sy)
        draw_x = pad - bbox[0] + max(0, -sx)
        draw_y = pad - bbox[1] + max(0, -sy)

        image = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        if text:
            if shadow_rgba is not None:
                draw.text(
                    (draw_x + sx, draw_y + sy),
                    text,
                    font=font,
                    fill=shadow_rgba,
                    stroke_width=stroke_px,
                    stroke_fill=shadow_rgba if stroke_px > 0 else None,
                )
            draw.text(
                (draw_x, draw_y),
                text,
                font=font,
                fill=rgba,
                stroke_width=stroke_px,
                stroke_fill=stroke_rgba,
            )

        flipped = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        texture = Texture(
            width=flipped.width,
            height=flipped.height,
            pixels=flipped.tobytes(),
            mipmaps=False,
            clamp=True,
        )
        entry = _CachedText(
            texture=texture,
            width=img_w / _TEXT_SUPERSAMPLE,
            height=img_h / _TEXT_SUPERSAMPLE,
        )

        self._text_cache[key] = entry
        while len(self._text_cache) > self.max_text_cache:
            _, evicted = self._text_cache.popitem(last=False)
            evicted.texture.delete()

        return entry

    def measure_text(
        self,
        text: str,
        *,
        font_size: int = 20,
        bold: bool = False,
        color: ColorRGBA = (1.0, 1.0, 1.0, 1.0),
        shadow_color: ColorRGBA | None = None,
        shadow_offset: tuple[float, float] = (1.5, 1.5),
        stroke_width: float = 0.0,
        stroke_color: ColorRGBA | None = None,
    ) -> tuple[float, float]:
        """Measure rendered logical (width, height) of a text string without needing GL."""
        entry = self._get_or_render_text(
            text,
            font_size=font_size,
            bold=bold,
            color=color,
            shadow_color=shadow_color,
            shadow_offset=shadow_offset,
            stroke_width=stroke_width,
            stroke_color=stroke_color,
        )
        return (entry.width, entry.height)

    def draw_text(
        self,
        text: str,
        x: float,
        y: float,
        *,
        font_size: int = 20,
        bold: bool = False,
        color: ColorRGBA = (1.0, 1.0, 1.0, 1.0),
        shadow_color: ColorRGBA | None = None,
        shadow_offset: tuple[float, float] = (1.5, 1.5),
        stroke_width: float = 0.0,
        stroke_color: ColorRGBA | None = None,
    ) -> tuple[float, float]:
        """Draw a cached Pillow-rendered text label and return its logical (width, height)."""
        if not text:
            return (0.0, 0.0)
        entry = self._get_or_render_text(
            text,
            font_size=font_size,
            bold=bold,
            color=color,
            shadow_color=shadow_color,
            shadow_offset=shadow_offset,
            stroke_width=stroke_width,
            stroke_color=stroke_color,
        )
        self.draw_texture(entry.texture, x, y, entry.width, entry.height)
        return (entry.width, entry.height)

    def delete(self) -> None:
        """Free all cached GPU text textures."""
        for entry in self._text_cache.values():
            entry.texture.delete()
        self._text_cache.clear()
