"""VBO-based OpenGL 2.1 renderer for 3D world objects with optional textures."""

from __future__ import annotations

import ctypes

from OpenGL import GL

from src.model import NORMAL_OFFSET, POSITION_OFFSET, UV_OFFSET, VERTEX_STRIDE
from src.world_object import WorldObject

# Byte offsets into each interleaved vertex [x, y, z, nx, ny, nz, u, v] (32 bytes total).
_POSITION_PTR = ctypes.c_void_p(POSITION_OFFSET)
_NORMAL_PTR = ctypes.c_void_p(NORMAL_OFFSET)
_UV_PTR = ctypes.c_void_p(UV_OFFSET)


class Renderer:
    def draw(self, obj: WorldObject) -> None:
        model = obj.model
        if model is None:
            return

        mesh = model.mesh
        vbo_id = mesh.upload()
        texture = model.texture

        # 1. Lighting & world transform: position/rotate the model and set vertex color.
        # Always set glColor3f: OpenGL's default GL_MODULATE multiplies texture pixels by
        # the current glColor, so skipping this would tint textured models with whatever
        # color was used by the previous draw call (white = unmodified texture).
        if not model.lit:
            GL.glDisable(GL.GL_LIGHTING)
        if model.transparent:
            # Don't write transparent pixels to the depth buffer so overlapping road elements don't clip each other.
            GL.glDepthMask(GL.GL_FALSE)

        GL.glPushMatrix()
        GL.glTranslatef(obj.pos_x, obj.pos_y, obj.pos_z)
        GL.glRotatef(obj.model_rotation, 0.0, 0.0, 1.0)
        GL.glColor3f(*model.color)

        # 2. Bind VBO & describe vertex layout (must happen before any *Pointer calls so
        # OpenGL interprets the offsets as GPU buffer byte offsets, not CPU RAM pointers).
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo_id)
        GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
        GL.glEnableClientState(GL.GL_NORMAL_ARRAY)
        GL.glVertexPointer(3, GL.GL_FLOAT, VERTEX_STRIDE, _POSITION_PTR)
        GL.glNormalPointer(GL.GL_FLOAT, VERTEX_STRIDE, _NORMAL_PTR)

        # 3. Texture & UV setup: bind texture, apply GPU UV scroll offset, and expose UVs.
        if texture is not None:
            GL.glEnable(GL.GL_TEXTURE_2D)
            texture.bind()
            GL.glMatrixMode(GL.GL_TEXTURE)
            GL.glPushMatrix()
            GL.glLoadIdentity()
            GL.glTranslatef(obj.uv_offset[0], obj.uv_offset[1], 0.0)
            GL.glMatrixMode(GL.GL_MODELVIEW)
            GL.glEnableClientState(GL.GL_TEXTURE_COORD_ARRAY)
            GL.glTexCoordPointer(2, GL.GL_FLOAT, VERTEX_STRIDE, _UV_PTR)
        else:
            GL.glDisable(GL.GL_TEXTURE_2D)

        # 4. Issue the draw call using all configured OpenGL state above.
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, mesh.vertex_count)

        # 5. Restore OpenGL global state so subsequent draw calls start clean.
        if texture is not None:
            GL.glDisableClientState(GL.GL_TEXTURE_COORD_ARRAY)
            GL.glMatrixMode(GL.GL_TEXTURE)
            GL.glPopMatrix()
            GL.glMatrixMode(GL.GL_MODELVIEW)
            texture.unbind()
            GL.glDisable(GL.GL_TEXTURE_2D)

        GL.glDisableClientState(GL.GL_NORMAL_ARRAY)
        GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        GL.glPopMatrix()

        if model.transparent:
            GL.glDepthMask(GL.GL_TRUE)
        if not model.lit:
            GL.glEnable(GL.GL_LIGHTING)
