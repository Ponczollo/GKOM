"""2D texture loading and OpenGL texture lifecycle management."""

from __future__ import annotations

from pathlib import Path

from OpenGL import GL
from PIL import Image


class Texture:
    """RGBA 2D texture backed by a lazily-uploaded OpenGL texture object."""

    def __init__(self, width: int, height: int, pixels: bytes) -> None:
        self.width = width
        self.height = height
        self.pixels = pixels
        self.texture_id: int | None = None

    @classmethod
    def from_file(cls, path: str | Path) -> Texture:
        """Load an image file (PNG/JPG/etc.) into an RGBA texture."""
        file_path = Path(path)
        with Image.open(file_path) as image:
            # OpenGL UV origin (0, 0) is bottom-left; Pillow images are top-left.
            rgba = image.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            return cls(width=rgba.width, height=rgba.height, pixels=rgba.tobytes())

    def upload(self) -> int:
        """Upload pixel data to the GPU once and return the OpenGL texture ID."""
        if self.texture_id is not None:
            return self.texture_id

        texture_id = int(GL.glGenTextures(1))
        GL.glBindTexture(GL.GL_TEXTURE_2D, texture_id)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_REPEAT)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_REPEAT)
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
