"""Grappling hook input callback, raycasting, state, and rendering."""

import logging
from math import cos, hypot, inf, sin

import glfw
from OpenGL import GL, GLU

from src.base_entity import BaseEntity
from src.player import Player


logger = logging.getLogger(__name__)

HOOK_Z = 0.5
HOOK_SPEED = 40.0
SWING_ACCEL = 0.8
MAX_SWING_SPEED = 6.5
HOOK_COLOR = (1.0, 0.9, 0.2)
HOOK_ATTACHED_COLOR = (0.2, 1.0, 0.4)
HOOK_LINE_WIDTH = 3.0
HOOK_TIP_SIZE = 8.0


def _ray_aabb_intersect_3d(
    ox: float,
    oy: float,
    oz: float,
    dx: float,
    dy: float,
    dz: float,
    min_x: float,
    max_x: float,
    min_y: float,
    max_y: float,
    min_z: float,
    max_z: float,
) -> float | None:
    """Return the smallest t >= 0 where the 3D ray hits the AABB, or None."""
    tmin = 0.0
    tmax = inf

    for origin, direction, bmin, bmax in (
        (ox, dx, min_x, max_x),
        (oy, dy, min_y, max_y),
        (oz, dz, min_z, max_z),
    ):
        if abs(direction) < 1e-9:
            if origin < bmin or origin > bmax:
                return None
        else:
            t1 = (bmin - origin) / direction
            t2 = (bmax - origin) / direction
            if t1 > t2:
                t1, t2 = t2, t1
            tmin = max(tmin, t1)
            tmax = min(tmax, t2)
            if tmin > tmax:
                return None

    return tmin


def _cursor_ray(window, screen_x: float, screen_y: float) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
    """Return (near_point, far_point) in world space for the cursor position."""
    win_w, win_h = glfw.get_window_size(window)
    fb_w, fb_h = glfw.get_framebuffer_size(window)
    if win_w == 0 or win_h == 0 or fb_w == 0 or fb_h == 0:
        return None

    fb_x = screen_x * (fb_w / win_w)
    fb_y = fb_h - screen_y * (fb_h / win_h)

    modelview = GL.glGetDoublev(GL.GL_MODELVIEW_MATRIX)
    projection = GL.glGetDoublev(GL.GL_PROJECTION_MATRIX)
    viewport = GL.glGetIntegerv(GL.GL_VIEWPORT)

    near_pt = GLU.gluUnProject(fb_x, fb_y, 0.0, modelview, projection, viewport)
    far_pt = GLU.gluUnProject(fb_x, fb_y, 1.0, modelview, projection, viewport)
    return near_pt, far_pt


def screen_to_world(
    window,
    screen_x: float,
    screen_y: float,
    plane_z: float = HOOK_Z,
) -> tuple[float, float] | None:
    """Convert window cursor coordinates into world X/Y on the given Z plane."""
    ray = _cursor_ray(window, screen_x, screen_y)
    if ray is None:
        return None

    (near_x, near_y, near_z), (far_x, far_y, far_z) = ray
    dz = far_z - near_z
    if abs(dz) < 1e-9:
        return None

    t = (plane_z - near_z) / dz
    return (
        near_x + t * (far_x - near_x),
        near_y + t * (far_y - near_y),
    )


def _ray_aabb_intersect(
    ox: float,
    oy: float,
    dx: float,
    dy: float,
    max_t: float,
    min_x: float,
    max_x: float,
    min_y: float,
    max_y: float,
) -> float | None:
    """Return the smallest t in [0, max_t] where the ray hits the AABB, or None."""
    tmin = 0.0
    tmax = max_t

    if abs(dx) < 1e-9:
        if ox < min_x or ox > max_x:
            return None
    else:
        tx1 = (min_x - ox) / dx
        tx2 = (max_x - ox) / dx
        if tx1 > tx2:
            tx1, tx2 = tx2, tx1
        tmin = max(tmin, tx1)
        tmax = min(tmax, tx2)
        if tmin > tmax:
            return None

    if abs(dy) < 1e-9:
        if oy < min_y or oy > max_y:
            return None
    else:
        ty1 = (min_y - oy) / dy
        ty2 = (max_y - oy) / dy
        if ty1 > ty2:
            ty1, ty2 = ty2, ty1
        tmin = max(tmin, ty1)
        tmax = min(tmax, ty2)
        if tmin > tmax:
            return None

    return tmin


class GrapplingHook:

    def __init__(
        self,
        player: Player,
        objects: list[BaseEntity] | None = None,
        walls: list[BaseEntity] | None = None,
        speed: float = HOOK_SPEED,
    ) -> None:
        self.player = player
        self.objects = objects if objects is not None else []
        self.walls = walls if walls is not None else []
        self.speed = speed

        self.active = False
        self.attached = False
        self.swinging = False
        self.returning = False
        self.attached_entity: BaseEntity | None = None
        self.rope_length = 0.0
        self._swing_dir = 0.0
        self.target: tuple[float, float] | None = None
        self.tip_x = 0.0
        self.tip_y = 0.0
        self._origin_x = 0.0
        self._origin_y = 0.0
        self._end_x = 0.0
        self._end_y = 0.0
        self._dir_x = 0.0
        self._dir_y = 0.0
        self._current_length = 0.0
        self._target_length = 0.0

    def _pick_clicked_world_point(
        self,
        window,
        screen_x: float,
        screen_y: float,
    ) -> tuple[float, float] | None:
        """Pick the clicked 3D object/wall point under the cursor, or fall back to plane_z."""
        ray = _cursor_ray(window, screen_x, screen_y)
        if ray is None:
            return None

        (ox, oy, oz), (fx, fy, fz) = ray
        dx, dy, dz = fx - ox, fy - oy, fz - oz

        closest_t: float | None = None
        for obj in self.objects:
            t = _ray_aabb_intersect_3d(
                ox, oy, oz, dx, dy, dz,
                obj.pos_x - obj.half_x, obj.pos_x + obj.half_x,
                obj.pos_y - obj.half_y, obj.pos_y + obj.half_y,
                obj.pos_z, obj.pos_z + 1.0,
            )
            if t is not None and (closest_t is None or t < closest_t):
                closest_t = t

        for wall in self.walls:
            t = _ray_aabb_intersect_3d(
                ox, oy, oz, dx, dy, dz,
                wall.pos_x - wall.half_x, wall.pos_x + wall.half_x,
                -inf, inf,
                wall.pos_z, wall.pos_z + 1.5,
            )
            if t is not None and (closest_t is None or t < closest_t):
                closest_t = t

        if closest_t is not None:
            return ox + closest_t * dx, oy + closest_t * dy

        if abs(dz) < 1e-9:
            return None
        t_plane = (HOOK_Z - oz) / dz
        return ox + t_plane * dx, oy + t_plane * dy

    def on_left_click(self, window, screen_x: float, screen_y: float) -> None:
        """Left-click callback: release if anchored, otherwise fire toward the clicked point."""
        if self.attached:
            self.reset()
            return

        world_pos = self._pick_clicked_world_point(window, screen_x, screen_y)
        if world_pos is None:
            return
        self.fire(world_pos[0], world_pos[1])

    def _find_first_hit(
        self,
        ox: float,
        oy: float,
        dx: float,
        dy: float,
        max_t: float,
    ) -> tuple[float, BaseEntity] | None:
        closest_t: float | None = None
        closest_entity: BaseEntity | None = None

        for obj in self.objects:
            t = _ray_aabb_intersect(
                ox, oy, dx, dy, max_t,
                obj.pos_x - obj.half_x, obj.pos_x + obj.half_x,
                obj.pos_y - obj.half_y, obj.pos_y + obj.half_y,
            )
            if t is not None and (closest_t is None or t < closest_t):
                closest_t = t
                closest_entity = obj

        for wall in self.walls:
            t = _ray_aabb_intersect(
                ox, oy, dx, dy, max_t,
                wall.pos_x - wall.half_x, wall.pos_x + wall.half_x,
                -inf, inf,
            )
            if t is not None and (closest_t is None or t < closest_t):
                closest_t = t
                closest_entity = wall

        if closest_t is None or closest_entity is None:
            return None
        return closest_t, closest_entity

    def fire(self, target_x: float, target_y: float) -> None:
        """Fire toward target_x, target_y, sticking to the first object or wall in the way."""
        self.target = (target_x, target_y)

        ox, oy = self.player.pos_x, self.player.pos_y
        dx = target_x - ox
        dy = target_y - oy
        distance = hypot(dx, dy)
        if distance < 1e-6:
            self.reset()
            return

        dir_x = dx / distance
        dir_y = dy / distance

        hit = self._find_first_hit(ox, oy, dir_x, dir_y, distance)
        if hit is not None:
            hit_t, hit_entity = hit
            self._target_length = hit_t
            self.attached_entity = hit_entity
        else:
            self._target_length = distance
            self.attached_entity = None

        self._origin_x = ox
        self._origin_y = oy
        self._dir_x = dir_x
        self._dir_y = dir_y
        self._end_x = ox + dir_x * self._target_length
        self._end_y = oy + dir_y * self._target_length
        self._current_length = 0.0
        self.tip_x = ox
        self.tip_y = oy
        self.attached = False
        self.swinging = False
        self.returning = False
        self.rope_length = 0.0
        self._swing_dir = 0.0
        self.active = True

        logger.debug(
            f"Grappling hook fired toward ({target_x:.2f}, {target_y:.2f}) -> "
            f"end ({self._end_x:.2f}, {self._end_y:.2f}), hit={self.attached_entity is not None}"
        )

    def update(self, frametime: float) -> None:
        """Advance the hook tip until it hits a target, or retract it back to the player."""
        if not self.active:
            return

        if self.returning:
            dx = self.player.pos_x - self.tip_x
            dy = self.player.pos_y - self.tip_y
            dist = hypot(dx, dy)
            step = self.speed * frametime
            if dist <= step or dist < 1e-6:
                self.reset()
            else:
                self.tip_x += (dx / dist) * step
                self.tip_y += (dy / dist) * step
            return

        if self._current_length >= self._target_length:
            return

        self._current_length = min(
            self._current_length + self.speed * frametime,
            self._target_length,
        )
        if self._current_length >= self._target_length:
            self.tip_x = self._end_x
            self.tip_y = self._end_y
            if self.attached_entity is not None:
                self.attached = True
                self.swinging = False
                self.rope_length = hypot(
                    self.player.pos_x - self.tip_x,
                    self.player.pos_y - self.tip_y,
                )
            else:
                self.returning = True
        else:
            self.tip_x = self._origin_x + self._dir_x * self._current_length
            self.tip_y = self._origin_y + self._dir_y * self._current_length

    def compute_swing_step(
        self,
        frametime: float,
    ) -> tuple[float, float, float, float] | None:
        """Return (next_x, next_y, next_vx, next_vy) along a constant-radius arc once >= 90 deg past anchor."""
        if not self.attached:
            return None

        rx = self.player.pos_x - self.tip_x
        ry = self.player.pos_y - self.tip_y
        dist = hypot(rx, ry)
        if dist < 1e-6:
            return None

        vx = self.player.move_vector.x
        vy = self.player.move_vector.y
        ux = rx / dist
        uy = ry / dist

        if not self.swinging:
            if vx * rx + vy * ry < 0.0:
                return None
            self.swinging = True
            self.rope_length = dist
            if abs(ux) > 1e-6:
                self._swing_dir = 1.0 if ux > 0.0 else -1.0
            else:
                v_tan = vx * (-uy) + vy * ux
                self._swing_dir = 1.0 if v_tan >= 0.0 else -1.0

        if self.rope_length < 1e-6:
            return None

        speed = hypot(vx, vy)
        if speed < 1e-6:
            return None

        boosted_speed = min(MAX_SWING_SPEED, speed + SWING_ACCEL * frametime)
        swing_speed = self._swing_dir * boosted_speed
        d_theta = (swing_speed / self.rope_length) * frametime
        cos_d = cos(d_theta)
        sin_d = sin(d_theta)

        new_ux = ux * cos_d - uy * sin_d
        new_uy = ux * sin_d + uy * cos_d
        next_x = self.tip_x + new_ux * self.rope_length
        next_y = self.tip_y + new_uy * self.rope_length

        new_tx = -new_uy
        new_ty = new_ux
        next_vx = swing_speed * new_tx
        next_vy = swing_speed * new_ty
        if next_vy < 0.0:
            return None
        return next_x, next_y, next_vx, next_vy

    def reset(self) -> None:
        self.active = False
        self.attached = False
        self.swinging = False
        self.returning = False
        self.attached_entity = None
        self.rope_length = 0.0
        self._swing_dir = 0.0
        self.target = None

    def draw(self) -> None:
        """Draw the line connecting the player to the hook tip."""
        if not self.active:
            return

        color = HOOK_ATTACHED_COLOR if self.attached else HOOK_COLOR
        GL.glColor3f(*color)

        GL.glLineWidth(HOOK_LINE_WIDTH)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex3f(self.player.pos_x, self.player.pos_y, HOOK_Z)
        GL.glVertex3f(self.tip_x, self.tip_y, HOOK_Z)
        GL.glEnd()
        GL.glLineWidth(1.0)

        GL.glPointSize(HOOK_TIP_SIZE)
        GL.glBegin(GL.GL_POINTS)
        GL.glVertex3f(self.tip_x, self.tip_y, HOOK_Z)
        GL.glEnd()
        GL.glPointSize(1.0)
