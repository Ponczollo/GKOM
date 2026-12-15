"""2D texture loading and OpenGL texture lifecycle management."""

from __future__ import annotations

from pathlib import Path

from OpenGL import GL
from PIL import Image


class Texture:
    """RGBA 2D texture backed by a lazily-uploaded OpenGL texture object."""

    def __init__(
        self,
        width: int,
        height: int,
        pixels: bytes,
        *,
        mipmaps: bool = False,
        clamp: bool = False,
    ) -> None:
        self.width = width
        self.height = height
        self.pixels = pixels
        self.mipmaps = mipmaps
        self.clamp = clamp
        self.texture_id: int | None = None

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        *,
        mipmaps: bool = False,
        clamp: bool = False,
    ) -> Texture:
        """Load an image file (PNG/JPG/etc.) into an RGBA texture."""
        file_path = Path(path)
        with Image.open(file_path) as image:
            # OpenGL UV origin (0, 0) is bottom-left; Pillow images are top-left.
            rgba = image.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            return cls(
                width=rgba.width,
                height=rgba.height,
                pixels=rgba.tobytes(),
                mipmaps=mipmaps,
                clamp=clamp,
            )

    def upload(self) -> int:
        """Upload pixel data to the GPU once and return the OpenGL texture ID."""
        if self.texture_id is not None:
            return self.texture_id

        texture_id = int(GL.glGenTextures(1))
        GL.glBindTexture(GL.GL_TEXTURE_2D, texture_id)
        # GL_REPEAT wraps UVs outside [0, 1] for seamless tiling (e.g. scrolling road).
        # GL_CLAMP_TO_EDGE pins out-of-range samples to the border pixel so linear/mipmap
        # filtering near the edge of a non-tiling road element doesn't bleed pixels from the opposite side.
        wrap_mode = GL.GL_CLAMP_TO_EDGE if self.clamp else GL.GL_REPEAT
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, wrap_mode)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, wrap_mode)
        if self.mipmaps:
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_GENERATE_MIPMAP, GL.GL_TRUE)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR_MIPMAP_LINEAR)
        else:
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexImage2D(
            GL.GL_TEXTURE_2D,
            0,
            GL.GL_RGBA,
            self.width,
            self.height,
            0,
            GL.GL_RGBA,
            GL.GL_UNSIGNED_BYTE,
            self.pixels,
        )
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        self.texture_id = texture_id
        return texture_id

    def bind(self) -> None:
        """Bind this texture to GL_TEXTURE_2D, uploading it first if needed."""
        GL.glBindTexture(GL.GL_TEXTURE_2D, self.upload())

    @staticmethod
    def unbind() -> None:
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)

    def delete(self) -> None:
        """Free the GPU texture if it has been uploaded."""
        if self.texture_id is not None:
            GL.glDeleteTextures(1, [self.texture_id])
            self.texture_id = None
