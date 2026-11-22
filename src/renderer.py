"""VBO-based OpenGL 2.1 renderer for 3D entities with optional textures."""

from __future__ import annotations

import ctypes

from OpenGL import GL

from src.base_entity import BaseEntity
from src.model import NORMAL_OFFSET, POSITION_OFFSET, UV_OFFSET, VERTEX_STRIDE


class Renderer:
    def draw(
        self,
        entity: BaseEntity,
        color: tuple[float, float, float] = (1.0, 1.0, 1.0),
    ) -> None:
        model = entity.model
        if model is None:
            return

        mesh = model.mesh
        vbo_id = mesh.upload()
        texture = model.texture

        GL.glPushMatrix()
        GL.glTranslatef(entity.pos_x, entity.pos_y, entity.pos_z)
        GL.glRotatef(getattr(entity, "model_rotation", 0.0), 0.0, 0.0, 1.0)

        if texture is not None:
            GL.glEnable(GL.GL_TEXTURE_2D)
            texture.bind()
            GL.glColor3f(*color)
        else:
            GL.glDisable(GL.GL_TEXTURE_2D)
            GL.glColor3f(*color)

        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo_id)
        GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
        GL.glEnableClientState(GL.GL_NORMAL_ARRAY)
        GL.glVertexPointer(3, GL.GL_FLOAT, VERTEX_STRIDE, ctypes.c_void_p(POSITION_OFFSET))
        GL.glNormalPointer(GL.GL_FLOAT, VERTEX_STRIDE, ctypes.c_void_p(NORMAL_OFFSET))

        if texture is not None:
            GL.glEnableClientState(GL.GL_TEXTURE_COORD_ARRAY)
            GL.glTexCoordPointer(2, GL.GL_FLOAT, VERTEX_STRIDE, ctypes.c_void_p(UV_OFFSET))

        GL.glDrawArrays(GL.GL_TRIANGLES, 0, mesh.vertex_count)

        if texture is not None:
            GL.glDisableClientState(GL.GL_TEXTURE_COORD_ARRAY)
            texture.unbind()
            GL.glDisable(GL.GL_TEXTURE_2D)

        GL.glDisableClientState(GL.GL_NORMAL_ARRAY)
        GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        GL.glPopMatrix()
