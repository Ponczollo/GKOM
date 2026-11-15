from dataclasses import dataclass


Vertex = tuple[float, float, float]
Face = tuple[tuple[int, ...], float]


@dataclass(frozen=True)
class Model:

    vertices: tuple[Vertex, ...]
    faces: tuple[Face, ...]

    @classmethod
    def unit_cube(cls, size: int = 1, *, height: int = 1) -> "Model":
        """Return a cube centred on X/Y with its base at Z = 0."""
        return cls.cuboid(size, size, height)

    @classmethod
    def cuboid(cls, width: float, depth: float, height: float) -> "Model":
        """Return a cuboid centred on X/Y with its base at Z = 0."""
        half_width = width / 2
        half_depth = depth / 2
        return cls(
            vertices=(
                (-half_width, -half_depth, 0.0), (half_width, -half_depth, 0.0),
                (half_width, -half_depth, height), (-half_width, -half_depth, height),
                (-half_width, half_depth, 0.0), (half_width, half_depth, 0.0),
                (half_width, half_depth, height), (-half_width, half_depth, height),
            ),
            faces=(
                ((0, 3, 2, 1), 0.65), ((4, 5, 6, 7), 0.85),
                ((0, 4, 7, 3), 0.70), ((1, 2, 6, 5), 0.90),
                ((3, 7, 6, 2), 1.00), ((0, 1, 5, 4), 0.55),
            ),
        )
