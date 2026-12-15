"""3D mesh, Wavefront OBJ loader, VBO management, and Model container."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from OpenGL import GL

from src.texture import Texture

# Interleaved vertex layout: [x, y, z, nx, ny, nz, u, v]
VERTEX_FLOATS = 8
FLOAT_SIZE = 4
VERTEX_STRIDE = VERTEX_FLOATS * FLOAT_SIZE  # 32 bytes
POSITION_OFFSET = 0
NORMAL_OFFSET = 3 * FLOAT_SIZE  # 12 bytes
UV_OFFSET = 6 * FLOAT_SIZE  # 24 bytes

Vec3 = tuple[float, float, float]
Vec2 = tuple[float, float]


def _resolve_obj_index(raw: str, count: int) -> int | None:
    """Convert a 1-based (or negative) OBJ index string to a 0-based Python index."""
    if not raw:
        return None
    idx = int(raw)
    return idx - 1 if idx > 0 else count + idx


def _compute_normal(p0: Vec3, p1: Vec3, p2: Vec3) -> Vec3:
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length < 1e-8:
        return (0.0, 0.0, 1.0)
    return (nx / length, ny / length, nz / length)


def _y_up_to_z_up(v: Vec3) -> Vec3:
    """Rotate +90 degrees around X to convert Y-up coordinates into Z-up."""
    return (v[0], -v[2], v[1])


class Mesh:
    """Triangulated 3D mesh stored as an interleaved float32 array with a lazy VBO."""

    def __init__(self, vertex_data: np.ndarray) -> None:
        arr = np.ascontiguousarray(vertex_data, dtype=np.float32).reshape(-1)
        if arr.size % VERTEX_FLOATS != 0:
            raise ValueError(f"Vertex buffer length ({arr.size}) must be a multiple of {VERTEX_FLOATS}.")
        self.vertex_data: np.ndarray = arr
        self.vertex_count: int = arr.size // VERTEX_FLOATS
        self.vbo_id: int | None = None

    def upload(self) -> int:
        """Upload vertex data to a GPU VBO once and return the buffer ID."""
        if self.vbo_id is not None:
            return self.vbo_id

        vbo_id = int(GL.glGenBuffers(1))
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo_id)
        GL.glBufferData(
            GL.GL_ARRAY_BUFFER,
            self.vertex_data.nbytes,
            self.vertex_data,
            GL.GL_STATIC_DRAW,
        )
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        self.vbo_id = vbo_id
        return vbo_id

    def delete(self) -> None:
        """Free the GPU VBO if it has been uploaded."""
        if self.vbo_id is not None:
            GL.glDeleteBuffers(1, [self.vbo_id])
            self.vbo_id = None

    @classmethod
    def from_obj(
        cls,
        path: str | Path,
        *,
        scale: float = 1.0,
        y_up: bool = False,
        center_xy: bool = False,
        ground_z: bool = False,
    ) -> Mesh:
        """Load a Wavefront .obj file into a triangulated Mesh.

        Supports `v`, `vt`, `vn`, `f` (v, v/vt, v//vn, v/vt/vn, negative indices),
        fan-triangulation of quads/n-gons, and automatic flat normal generation
        when vertex normals are absent.
        """
        positions: list[Vec3] = []
        uvs: list[Vec2] = []
        normals: list[Vec3] = []
        raw_triangles: list[tuple[tuple[int, int | None, int | None], ...]] = []

        file_path = Path(path)
        with file_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                parts = stripped.split()
                tag = parts[0]

                if tag == "v" and len(parts) >= 4:
                    pos = (float(parts[1]), float(parts[2]), float(parts[3]))
                    positions.append(_y_up_to_z_up(pos) if y_up else pos)
                elif tag == "vt" and len(parts) >= 3:
                    uvs.append((float(parts[1]), float(parts[2])))
                elif tag == "vn" and len(parts) >= 4:
                    norm = (float(parts[1]), float(parts[2]), float(parts[3]))
                    normals.append(_y_up_to_z_up(norm) if y_up else norm)
                elif tag == "f" and len(parts) >= 4:
                    face_verts: list[tuple[int, int | None, int | None]] = []
                    for token in parts[1:]:
                        comps = token.split("/")
                        v_idx = _resolve_obj_index(comps[0], len(positions))
                        if v_idx is None:
                            raise ValueError(f"Malformed face token {token!r} in {file_path}")
                        vt_idx = _resolve_obj_index(comps[1], len(uvs)) if len(comps) > 1 else None
                        vn_idx = _resolve_obj_index(comps[2], len(normals)) if len(comps) > 2 else None
                        face_verts.append((v_idx, vt_idx, vn_idx))

                    # Fan-triangulate polygon: (0, 1, 2), (0, 2, 3), ...
                    for i in range(1, len(face_verts) - 1):
                        raw_triangles.append((face_verts[0], face_verts[i], face_verts[i + 1]))

        if not positions or not raw_triangles:
            raise ValueError(f"OBJ file {file_path} contains no renderable geometry.")

        # Optional spatial normalization before packing
        offset_x = 0.0
        offset_y = 0.0
        offset_z = 0.0
        if center_xy or ground_z:
            xs = [p[0] for p in positions]
            ys = [p[1] for p in positions]
            zs = [p[2] for p in positions]
            if center_xy:
                offset_x = -0.5 * (min(xs) + max(xs))
                offset_y = -0.5 * (min(ys) + max(ys))
            if ground_z:
                offset_z = -min(zs)

        if offset_x != 0.0 or offset_y != 0.0 or offset_z != 0.0 or scale != 1.0:
            positions = [
                (
                    (x + offset_x) * scale,
                    (y + offset_y) * scale,
                    (z + offset_z) * scale,
                )
                for x, y, z in positions
            ]

        interleaved = np.empty(len(raw_triangles) * 3 * VERTEX_FLOATS, dtype=np.float32)
        cursor = 0
        for tri in raw_triangles:
            p0 = positions[tri[0][0]]
            p1 = positions[tri[1][0]]
            p2 = positions[tri[2][0]]
            fallback_normal: Vec3 | None = None

            for v_idx, vt_idx, vn_idx in tri:
                px, py, pz = positions[v_idx]
                if vn_idx is not None:
                    nx, ny, nz = normals[vn_idx]
                else:
                    if fallback_normal is None:
                        fallback_normal = _compute_normal(p0, p1, p2)
                    nx, ny, nz = fallback_normal
                u, v = uvs[vt_idx] if vt_idx is not None else (0.0, 0.0)

                interleaved[cursor : cursor + VERTEX_FLOATS] = (px, py, pz, nx, ny, nz, u, v)
                cursor += VERTEX_FLOATS

        return cls(interleaved)

    @classmethod
    def box(cls, size_x: float, size_y: float, size_z: float) -> Mesh:
        """Return a box mesh centred on X/Y with its base at Z = 0."""
        hx = size_x / 2.0
        hy = size_y / 2.0
        corners = (
            (-hx, -hy, 0.0),     # 0
            (hx, -hy, 0.0),      # 1
            (hx, -hy, size_z),   # 2
            (-hx, -hy, size_z),  # 3
            (-hx, hy, 0.0),      # 4
            (hx, hy, 0.0),       # 5
            (hx, hy, size_z),    # 6
            (-hx, hy, size_z),   # 7
        )
        # Quads in CCW outward winding with matching normals
        quads: tuple[tuple[tuple[int, int, int, int], Vec3], ...] = (
            ((0, 1, 2, 3), (0.0, -1.0, 0.0)),  # front (-Y)
            ((5, 4, 7, 6), (0.0, 1.0, 0.0)),   # back (+Y)
            ((4, 0, 3, 7), (-1.0, 0.0, 0.0)),  # left (-X)
            ((1, 5, 6, 2), (1.0, 0.0, 0.0)),   # right (+X)
            ((3, 2, 6, 7), (0.0, 0.0, 1.0)),   # top (+Z)
            ((4, 5, 1, 0), (0.0, 0.0, -1.0)),  # bottom (-Z)
        )
        quad_uvs = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))

        data: list[float] = []
        for (i0, i1, i2, i3), (nx, ny, nz) in quads:
            for tri in ((i0, i1, i2), (i0, i2, i3)):
                uv_indices = (0, 1, 2) if tri == (i0, i1, i2) else (0, 2, 3)
                for corner_idx, uv_idx in zip(tri, uv_indices):
                    px, py, pz = corners[corner_idx]
                    u, v = quad_uvs[uv_idx]
                    data.extend((px, py, pz, nx, ny, nz, u, v))

        return cls(np.array(data, dtype=np.float32))

    @classmethod
    def plane(
        cls,
        size_x: float,
        size_y: float,
        *,
        tile_x: float | None = None,
        tile_y: float | None = None,
    ) -> Mesh:
        """Return a horizontal plane mesh centred on X/Y at Z = 0, facing +Z."""
        hx = size_x / 2.0
        hy = size_y / 2.0
        u0, u1 = (-hx / tile_x, hx / tile_x) if tile_x else (0.0, 1.0)
        v0, v1 = (-hy / tile_y, hy / tile_y) if tile_y else (0.0, 1.0)
        corners = (
            (-hx, -hy, 0.0, 0.0, 0.0, 1.0, u0, v0),
            (hx, -hy, 0.0, 0.0, 0.0, 1.0, u1, v0),
            (hx, hy, 0.0, 0.0, 0.0, 1.0, u1, v1),
            (-hx, hy, 0.0, 0.0, 0.0, 1.0, u0, v1),
        )
        data: list[float] = []
        for idx in (0, 1, 2, 0, 2, 3):
            data.extend(corners[idx])
        return cls(np.array(data, dtype=np.float32))

    @classmethod
    def unit_cube(cls) -> Mesh:
        """Return a 1x1x1 cube mesh centred on X/Y with its base at Z = 0."""
        return cls.box(1.0, 1.0, 1.0)


class Model:
    """Renderable 3D model combining a Mesh (geometry) and material properties."""

    def __init__(
        self,
        mesh: Mesh,
        texture: Texture | None = None,
        color: tuple[float, float, float] = (1.0, 1.0, 1.0),
        lit: bool = True,
        transparent: bool = False,
    ) -> None:
        self.mesh = mesh
        self.texture = texture
        self.color = color
        self.lit = lit
        self.transparent = transparent

    @classmethod
    def from_obj(
        cls,
        path: str | Path,
        texture_path: str | Path | None = None,
        *,
        texture: Texture | None = None,
        color: tuple[float, float, float] = (1.0, 1.0, 1.0),
        lit: bool = True,
        transparent: bool = False,
        scale: float = 1.0,
        y_up: bool = False,
        center_xy: bool = False,
        ground_z: bool = False,
    ) -> Model:
        """Load a Model from an .obj file and an optional texture image."""
        mesh = Mesh.from_obj(
            path,
            scale=scale,
            y_up=y_up,
            center_xy=center_xy,
            ground_z=ground_z,
        )
        resolved_texture = texture
        if resolved_texture is None and texture_path is not None:
            resolved_texture = Texture.from_file(texture_path)
        return cls(mesh=mesh, texture=resolved_texture, color=color, lit=lit, transparent=transparent)

    @classmethod
    def box(
        cls,
        size_x: float,
        size_y: float,
        size_z: float,
        texture: Texture | None = None,
        *,
        color: tuple[float, float, float] = (1.0, 1.0, 1.0),
        lit: bool = True,
        transparent: bool = False,
    ) -> Model:
        """Return a box Model centred on X/Y with its base at Z = 0."""
        return cls(
            mesh=Mesh.box(size_x, size_y, size_z),
            texture=texture,
            color=color,
            lit=lit,
            transparent=transparent,
        )

    @classmethod
    def plane(
        cls,
        size_x: float,
        size_y: float,
        *,
        texture: Texture | None = None,
        color: tuple[float, float, float] = (1.0, 1.0, 1.0),
        lit: bool = True,
        transparent: bool = False,
        tile_x: float | None = None,
        tile_y: float | None = None,
    ) -> Model:
        """Return a horizontal plane Model centred on X/Y at Z = 0, facing +Z."""
        return cls(
            mesh=Mesh.plane(size_x, size_y, tile_x=tile_x, tile_y=tile_y),
            texture=texture,
            color=color,
            lit=lit,
            transparent=transparent,
        )

    @classmethod
    def unit_cube(
        cls,
        texture: Texture | None = None,
        *,
        color: tuple[float, float, float] = (1.0, 1.0, 1.0),
        lit: bool = True,
        transparent: bool = False,
    ) -> Model:
        """Return a unit cube Model centred on X/Y with its base at Z = 0."""
        return cls.box(1.0, 1.0, 1.0, texture=texture, color=color, lit=lit, transparent=transparent)

    def delete(self) -> None:
        """Release GPU resources owned by this model."""
        self.mesh.delete()
        if self.texture is not None:
            self.texture.delete()
