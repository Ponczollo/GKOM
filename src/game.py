"""Main game loop and OpenGL scene setup."""

import logging
from pathlib import Path
import random
import signal
import time

import glfw
from OpenGL import GL, GLU

from src.base_entity import BaseEntity
from src.enemy import BaseEnemy, LargeEnemy, SmallEnemy
from src.environment import EnvironmentElement, RoadElement, ScrollingSurface
from src.grappling_hook import GrapplingHook
from src.interactable import Interactable
from src.interactable_spawner import InteractableSpawner
from src.model import Model
from src.player import Player
from src.renderer import Renderer
from src.texture import Texture
from src.utils import Vector2


logger = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
WIDTH, HEIGHT = 1000, 700
FORWARD_SPEED = 3.0
HIT_SPEED_FACTOR = 0.5
TURN_SPEED = 120.0  # degrees per second
VIEW_HALF_HEIGHT = 9.0
CAMERA_DISTANCE = 12.0
CAMERA_HEIGHT = 12.5
OBSTACLE_POSITIONS = [(-3, 4), (2, 7), (-4, 11), (3, 15), (-2, 19)]
WALL_X = 7.0
WALL_HALF_X = 0.5
WALL_HEIGHT = 1.5
WALL_HALF_LENGTH = 30.0
WALL_COLOR = (0.45, 0.45, 0.48)
ROAD_WIDTH = (WALL_X - WALL_HALF_X) * 2
ROAD_LENGTH = 70.0
GROUND_Z = -0.02
ROAD_ELEMENT_Z = GROUND_Z + 0.005
ROAD_ELEMENT_COUNT = 6
ROAD_ELEMENT_Y_SPAN = 48.0
ROAD_ELEMENT_X_HALF_RANGE = ROAD_WIDTH / 2.0 - 1.8
INTERACTABLE_X_HALF_RANGE = ROAD_WIDTH / 2.0 - 1.5
ROAD_ELEMENT_SPECS = (
    ("crack_fork.png", 3.2),
    ("crack_zigzag.png", 2.6),
    ("tire_marks.png", 3.4),
    ("oil_stain.png", 2.2),
)
WASTELAND_COLOR = (0.32, 0.30, 0.27)
GAME_OVER_DELAY = 1.0


class MainGame:

    player: Player
    objects: list[BaseEntity]
    walls: list[BaseEntity]
    environment: list[EnvironmentElement]
    interactables: list[Interactable]
    interactable_spawner: InteractableSpawner
    grappling_hook: GrapplingHook

    def __init__(self) -> None:
        self.window = None
        self.renderer = Renderer()
        self.models: list[Model] = []
        self.environment = []
        self.interactables = []
        self._left_mouse_pressed = False
        self._stop_requested = False
        self._game_over_timer: float | None = None

    def _handle_stop_signal(self, signum: int, frame: object) -> None:
        if self._stop_requested:
            raise SystemExit(0)
        self._stop_requested = True
        if self.window is not None:
            glfw.set_window_should_close(self.window, True)

    def run(self) -> None:
        self._stop_requested = False
        signal.signal(signal.SIGINT, self._handle_stop_signal)
        signal.signal(signal.SIGTERM, self._handle_stop_signal)

        self.initialize()
        assert self.window is not None
        previous_time = glfw.get_time()
        frame_number = 1

        try:
            while not self._stop_requested and not glfw.window_should_close(self.window):
                now = glfw.get_time()
                frametime = now - previous_time
                previous_time = now

                glfw.poll_events()
                if self._game_over_timer is None:
                    self.handle_movement(frametime)
                    self.handle_mouse_input()
                    self.grappling_hook.update(frametime)
                    self.handle_interactions(frametime)
                    self._update_game_over(frametime)
                else:
                    if glfw.get_key(self.window, glfw.KEY_ESCAPE) == glfw.PRESS:
                        glfw.set_window_should_close(self.window, True)
                    self._update_game_over(frametime)
                render_start = time.monotonic()
                self.render()
                render_time = time.monotonic() - render_start
                # logger.debug(f"Frame {frame_number} rendered in {round(render_time * 1000, 2)}ms | {1 // render_time} fps")
                frame_number += 1
        finally:
            for model in self.models:
                model.delete()
            self.models.clear()
            glfw.terminate()

    def initialize(self) -> None:
        if not glfw.init():
            raise RuntimeError("Could not initialize GLFW; a graphical display is required.")

        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 2)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 1)
        glfw.window_hint(glfw.SAMPLES, 4)
        self.window = glfw.create_window(
            WIDTH,
            HEIGHT,
            "MonkeySwing | A/D: steer | L mouse: grapple | R: reset | Esc: quit",
            None,
            None,
        )
        if not self.window:
            glfw.terminate()
            raise RuntimeError("Could not create an OpenGL window.")

        glfw.make_context_current(self.window)
        glfw.swap_interval(1)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_MULTISAMPLE)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glEnable(GL.GL_NORMALIZE)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_LIGHT0)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_AMBIENT, (0.35, 0.35, 0.38, 1.0))
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_DIFFUSE, (0.90, 0.88, 0.84, 1.0))
        GL.glClearColor(*WASTELAND_COLOR, 1.0)

        player_model = Model.from_obj(
            ASSETS_DIR / "models" / "monkey_skateboard.obj",
            texture_path=ASSETS_DIR / "textures" / "monkey.png",
        )
        obstacle_model = Model.from_obj(
            ASSETS_DIR / "models" / "car_wreck.obj",
            texture_path=ASSETS_DIR / "textures" / "car_wreck.png",
        )
        wall_model = Model.box(
            WALL_HALF_X * 2,
            WALL_HALF_LENGTH * 2,
            WALL_HEIGHT,
            color=WALL_COLOR,
        )
        street_texture = Texture.from_file(ASSETS_DIR / "textures" / "street.png", mipmaps=True)
        road_tile_length = ROAD_WIDTH * (street_texture.height / street_texture.width)
        road_model = Model.plane(
            ROAD_WIDTH,
            ROAD_LENGTH,
            texture=street_texture,
            lit=False,
            tile_y=road_tile_length,
        )
        road_element_models = [
            Model.plane(
                size,
                size,
                texture=Texture.from_file(
                    ASSETS_DIR / "textures" / "road_elements" / filename,
                    mipmaps=True,
                    clamp=True,
                ),
                lit=False,
                transparent=True,
            )
            for filename, size in ROAD_ELEMENT_SPECS
        ]
        enemy_models = {
            enemy_cls: Model.box(
                enemy_cls.HALF_X * 2,
                enemy_cls.HALF_Y * 2,
                enemy_cls.HEIGHT,
                color=enemy_cls.COLOR,
            )
            for enemy_cls in (SmallEnemy, BaseEnemy, LargeEnemy)
        }
        self.models = [
            player_model,
            obstacle_model,
            wall_model,
            road_model,
            *road_element_models,
            *enemy_models.values(),
        ]

        self.player = Player(move_vector=Vector2(0.0, FORWARD_SPEED), model=player_model)
        road_element_step = ROAD_ELEMENT_Y_SPAN / ROAD_ELEMENT_COUNT
        road_elements = [
            RoadElement(
                models=road_element_models,
                x_half_range=ROAD_ELEMENT_X_HALF_RANGE,
                y_span=ROAD_ELEMENT_Y_SPAN,
                pos_y=-ROAD_ELEMENT_Y_SPAN / 2.0 + (i + random.uniform(0.15, 0.85)) * road_element_step,
                pos_z=ROAD_ELEMENT_Z,
            )
            for i in range(ROAD_ELEMENT_COUNT)
        ]
        self.environment = [
            ScrollingSurface(
                model=road_model,
                pos_z=GROUND_Z,
                tile_length=road_tile_length,
            ),
            *road_elements,
        ]
        self.objects = [
            BaseEntity(
                pos_x=x,
                pos_y=y,
                model=obstacle_model,
                model_rotation=random.uniform(0.0, 360.0),
            )
            for x, y in OBSTACLE_POSITIONS
        ]
        self.walls = [
            BaseEntity(pos_x=-WALL_X, pos_y=0.0, model=wall_model, half_x=WALL_HALF_X, half_y=WALL_HALF_LENGTH),
            BaseEntity(pos_x=WALL_X, pos_y=0.0, model=wall_model, half_x=WALL_HALF_X, half_y=WALL_HALF_LENGTH),
        ]
        self.interactables = []
        self.interactable_spawner = InteractableSpawner(
            x_half_range=INTERACTABLE_X_HALF_RANGE,
        )
        for enemy_cls, enemy_model in enemy_models.items():
            self.interactable_spawner.register(
                lambda x, y, cls=enemy_cls, model=enemy_model: cls(pos_x=x, pos_y=y, model=model),
                weight=1.0,
            )
        self.grappling_hook = GrapplingHook(
            player=self.player,
            objects=self.objects,
            walls=self.walls,
        )
        self._game_over_timer = None
        self.render_setup()

    def handle_movement(self, frametime: float) -> None:
        """ Also handles inputs """
        assert self.window is not None

        # QUIT
        if glfw.get_key(self.window, glfw.KEY_ESCAPE) == glfw.PRESS:
            glfw.set_window_should_close(self.window, True)

        # STEERING
        if glfw.get_key(self.window, glfw.KEY_A) == glfw.PRESS:
            self.player.move_vector.turn(TURN_SPEED * frametime)
        elif glfw.get_key(self.window, glfw.KEY_D) == glfw.PRESS:
            self.player.move_vector.turn(-TURN_SPEED * frametime)

        self.movement_calculation(frametime)

        if glfw.get_key(self.window, glfw.KEY_R) == glfw.PRESS:
            self.player.pos_x = 0.0
            self.player.pos_y = 0.0
            self.player.move_vector = Vector2(0.0, FORWARD_SPEED)
            self.player.health = self.player.max_health
            self._game_over_timer = None
            self.grappling_hook.reset()
            self.interactables.clear()
            self.interactable_spawner.reset(self.player.pos_y)

    def movement_calculation(self, frametime: float) -> None:
        swing_step = self.grappling_hook.compute_swing_step(frametime)
        if swing_step is not None:
            next_x, next_y, next_vx, next_vy = swing_step
            if self.position_is_clear(next_x, next_y):
                self.player.pos_x = next_x
                self.player.pos_y = next_y
                self.player.move_vector.x = next_vx
                self.player.move_vector.y = next_vy
                return
            self.grappling_hook.reset()

        next_x = self.player.pos_x + self.player.move_vector.x * frametime
        x_clear = self.position_is_clear(next_x, self.player.pos_y)
        if x_clear:
            self.player.pos_x = next_x
        else:
            self.player.move_vector.x = 0.0
            self.player.move_vector.y *= HIT_SPEED_FACTOR

        next_y = self.player.pos_y + self.player.move_vector.y * frametime
        y_clear = self.position_is_clear(self.player.pos_x, next_y)
        if y_clear:
            self.player.pos_y = next_y
        else:
            self.player.move_vector.y = 0.0
            self.player.move_vector.x *= HIT_SPEED_FACTOR

        if not x_clear or not y_clear:
            self.grappling_hook.reset()

        # Recover northward motion only when stopped or blocked by a side wall
        if (not x_clear or self.player.move_vector.length < 1e-6) and self.player.move_vector.y < FORWARD_SPEED:
            self.player.move_vector.y = FORWARD_SPEED

    def position_is_clear(self, pos_x: float, pos_y: float) -> bool:
        """ Check if player/other entity doesnt collide with game objects or walls """
        if any(
            abs(pos_x - wall.pos_x) < self.player.half_x + wall.half_x
            for wall in self.walls
        ):
            return False
        return not any(
            abs(pos_x - game_object.pos_x) < self.player.half_x + game_object.half_x
            and abs(pos_y - game_object.pos_y) < self.player.half_y + game_object.half_y
            for game_object in self.objects
        )

    def handle_mouse_input(self) -> None:
        assert self.window is not None

        left_pressed = glfw.get_mouse_button(self.window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS
        if left_pressed and not self._left_mouse_pressed:
            x, y = glfw.get_cursor_pos(self.window)
            width, height = glfw.get_window_size(self.window)
            if 0 <= x <= width and 0 <= y <= height:
                self.grappling_hook.on_left_click(self.window, x, y)
        self._left_mouse_pressed = left_pressed

    def movement_calculation(self, frametime: float) -> None:
        swing_step = self.grappling_hook.compute_swing_step(frametime)
        if swing_step is not None:
            next_x, next_y, next_vx, next_vy = swing_step
            if self.position_is_clear(next_x, next_y):
                self.player.pos_x = next_x
                self.player.pos_y = next_y
                self.player.move_vector.x = next_vx
                self.player.move_vector.y = next_vy
                return
            self.grappling_hook.reset()

        next_x = self.player.pos_x + self.player.move_vector.x * frametime
        x_clear = self.position_is_clear(next_x, self.player.pos_y)
        if x_clear:
            self.player.pos_x = next_x
        else:
            self.player.move_vector.x = 0.0
            self.player.move_vector.y *= HIT_SPEED_FACTOR

        next_y = self.player.pos_y + self.player.move_vector.y * frametime
        y_clear = self.position_is_clear(self.player.pos_x, next_y)
        if y_clear:
            self.player.pos_y = next_y
        else:
            self.player.move_vector.y = 0.0
            self.player.move_vector.x *= HIT_SPEED_FACTOR

        if not x_clear or not y_clear:
            self.grappling_hook.reset()

        # Recover northward motion only when stopped or blocked by a side wall
        if (not x_clear or self.player.move_vector.length < 1e-6) and self.player.move_vector.y < FORWARD_SPEED:
            self.player.move_vector.y = FORWARD_SPEED

    def position_is_clear(self, pos_x: float, pos_y: float) -> bool:
        """ Check if player/other entity doesnt collide with game objects or walls """
        if any(
            abs(pos_x - wall.pos_x) < self.player.half_x + wall.half_x
            for wall in self.walls
        ):
            return False
        return not any(
            abs(pos_x - game_object.pos_x) < self.player.half_x + game_object.half_x
            and abs(pos_y - game_object.pos_y) < self.player.half_y + game_object.half_y
            for game_object in self.objects
        )

    def handle_mouse_input(self) -> None:
        assert self.window is not None

        left_pressed = glfw.get_mouse_button(self.window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS
        if left_pressed and not self._left_mouse_pressed:
            x, y = glfw.get_cursor_pos(self.window)
            width, height = glfw.get_window_size(self.window)
            if 0 <= x <= width and 0 <= y <= height:
                self.grappling_hook.on_left_click(self.window, x, y)
        self._left_mouse_pressed = left_pressed

    def _update_game_over(self, frametime: float) -> bool:
        if self._game_over_timer is None:
            if self.player.health <= 0.0:
                self._game_over_timer = GAME_OVER_DELAY
                self.grappling_hook.reset()
                print("Game over!")
                return True
            return False

        self._game_over_timer -= frametime
        if self._game_over_timer <= 0.0 and self.window is not None:
            glfw.set_window_should_close(self.window, True)
        return True

    def handle_interactions(self, frametime: float) -> None:
        self.interactable_spawner.update(
            self.player.pos_y,
            self.interactables,
            is_position_valid=self.position_is_clear,
        )
        for interactable in self.interactables:
            if interactable.active:
                interactable.update(frametime, self)
                interactable.check_interaction(self)
        self.interactables[:] = [item for item in self.interactables if item.active]

    def render_setup(self) -> None:
        
        assert self.window is not None
        width, height = glfw.get_framebuffer_size(self.window)
        if width == 0 or height == 0:
            return
        
        GL.glViewport(0, 0, width, height)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        half_width = VIEW_HALF_HEIGHT * width / height
        GL.glOrtho(-half_width, half_width, -VIEW_HALF_HEIGHT, VIEW_HALF_HEIGHT, 0.1, 100)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GLU.gluLookAt(
            self.player.pos_x,
            self.player.pos_y - CAMERA_DISTANCE,
            CAMERA_HEIGHT,
            self.player.pos_x,
            self.player.pos_y,
            0.5,
            0,
            0,
            1,
        )
        # World-space directional sun light (w = 0.0 -> directional)
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, (0.4, -0.6, 1.0, 0.0))


    def render(self) -> None:
        """ Single frame render """
        self.render_setup()

        for element in self.environment:
            element.update(self.player.pos_y)
            self.renderer.draw(element)
        for wall in self.walls:
            wall.pos_y = self.player.pos_y
            self.renderer.draw(wall)
        for game_object in self.objects:
            self.renderer.draw(game_object)
        for interactable in self.interactables:
            if interactable.active:
                self.renderer.draw(interactable)
        self.renderer.draw(self.player)
        GL.glDisable(GL.GL_LIGHTING)
        self.grappling_hook.draw()
        GL.glEnable(GL.GL_LIGHTING)
        glfw.swap_buffers(self.window)
