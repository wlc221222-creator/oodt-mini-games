"""Entity hierarchy for the Plants vs Zombies port.

The class tree is the main object-oriented talking point of this project:

    Entity                     (abstract base: position, draw contract)
    ├── Plant                  (abstract: hp, grid cell, on_tick hook)
    │   ├── Sunflower          (economy behaviour)
    │   ├── Shooter            (abstract attacker, owns Projectile objects)
    │   │   ├── Peashooter
    │   │   └── SnowPea        (attacker + slow debuff: polymorphism)
    │   ├── WallNut            (pure tank, cracks as it is eaten)
    │   └── CherryBomb         (one-shot area damage)
    ├── Zombie                 (mover + eater + debuffable)
    ├── Projectile             (pea / snow pea)
    ├── Sun                    (collectable resource)
    └── Explosion              (short lived visual effect)

Every subclass overrides ``update`` and ``draw``; the game loop only ever
calls those two methods, so new plants or zombies can be added without
touching the loop itself. Rendering uses the original game's art pack through
the :mod:`assets` helper, and every entity degrades gracefully to a flat shape
if a sprite is missing.
"""

from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod
from typing import List, Optional, TYPE_CHECKING

import pygame

import config as C
from assets import Anim, get_assets

if TYPE_CHECKING:
    from game import Game


def lane_baseline(row: int) -> int:
    return C.LAWN_Y + row * C.CELL_H + C.PLANT_BASELINE


def cell_center(col: int, row: int):
    """Centre-x and stand-on baseline-y of a grid cell."""
    return C.LAWN_X + col * C.CELL_W + C.CELL_W // 2, lane_baseline(row)


def blit_bottom(surface: pygame.Surface, image: pygame.Surface,
                x: float, bottom: float) -> None:
    surface.blit(image, image.get_rect(midbottom=(int(x), int(bottom))))


class Entity(ABC):
    """Base class for everything that lives on the field."""

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
        self.alive = True

    @abstractmethod
    def update(self, dt: float, game: "Game") -> None:
        """Advance internal state by ``dt`` seconds."""

    @abstractmethod
    def draw(self, surface: pygame.Surface) -> None:
        """Render the entity onto ``surface``."""


# --------------------------------------------------------------------- plants
class Plant(Entity):
    """Abstract plant. Occupies one grid cell and has hit points."""

    ANIM_INTERVAL = 0.12

    def __init__(self, col: int, row: int, kind: str) -> None:
        cx, baseline = cell_center(col, row)
        super().__init__(cx, baseline)
        self.col = col
        self.row = row
        self.kind = kind
        self.spec = C.PLANTS[kind]
        self.hp = float(self.spec["hp"])
        self.max_hp = float(self.spec["hp"])
        self.color = self.spec["color"]
        self.label = self.spec["label"]
        self.cost = self.spec["cost"]
        self.baseline = baseline
        self._hit_flash = 0.0
        self.sleeping = False
        self._status_font = None
        self.visual_age = 0.0
        self.planted_age = 0.0
        self.visual_phase = (col * 1.7 + row * 2.3) % math.tau
        self.anim = Anim(get_assets().plant(self.spec["sprite"]),
                         self.ANIM_INTERVAL)

    def take_damage(self, amount: float) -> None:
        self.hp -= amount
        self._hit_flash = 0.12
        if self.hp <= 0:
            self.alive = False

    def update(self, dt: float, game: "Game") -> None:
        if not self.alive:
            return
        self._hit_flash = max(0.0, self._hit_flash - dt)
        asleep = bool(self.spec.get("mushroom") and game.level["bg"] == 0)
        if asleep != self.sleeping:
            self.sleeping = asleep
            name = self.spec["sprite"] + ("Sleep" if asleep else "")
            self.anim.set_frames(get_assets().plant(name), reset=True)
        self.anim.update(dt)
        self.visual_age += dt
        self.planted_age += dt
        if self.sleeping:
            return
        self.on_tick(dt, game)

    def on_tick(self, dt: float, game: "Game") -> None:
        """Hook for subclasses; the default plant does nothing."""

    def draw(self, surface: pygame.Surface) -> None:
        image = self.anim.smooth_image()
        if image is None:
            self._draw_fallback(surface)
        else:
            # Subtle continuous breathing between the original sprite frames.
            if self.kind == 'sunflower' and not self.sleeping:
                angle = math.sin(self.visual_age * 2.2 + self.visual_phase) * 1.1
                image = pygame.transform.rotozoom(image, angle, 1.0)
            if self.planted_age < 0.22:
                t = self.planted_age / 0.22
                bounce = 1 + 0.07 * math.sin(t * math.pi)
                image = pygame.transform.smoothscale(image, (image.get_width(), round(image.get_height() * bounce)))
            blit_bottom(surface, image, self.x, self.baseline)
            if self._hit_flash > 0:
                ghost = image.copy()
                ghost.fill((80, 80, 80, 0), special_flags=pygame.BLEND_RGBA_ADD)
                surface.blit(ghost, ghost.get_rect(
                    midbottom=(int(self.x), int(self.baseline))),
                    special_flags=pygame.BLEND_RGBA_ADD)
        self._draw_hp(surface)
        if self.sleeping:
            self.draw_status(surface, "Z z", (190, 220, 255))

    def draw_status(self, surface, text, color=(255, 230, 150)):
        if self._status_font is None:
            self._status_font = pygame.font.Font(None, 20)
        image = self._status_font.render(text, True, color)
        rect = image.get_rect(midbottom=(int(self.x), int(self.baseline) - 62))
        pygame.draw.rect(surface, (35, 35, 30), rect.inflate(6, 4), border_radius=3)
        surface.blit(image, rect)

    def _draw_fallback(self, surface: pygame.Surface) -> None:
        cx, cy = int(self.x), int(self.baseline) - 30
        col = (255, 255, 255) if self._hit_flash > 0 else self.color
        pygame.draw.circle(surface, col, (cx, cy), 26)
        pygame.draw.circle(surface, (30, 60, 30), (cx, cy), 26, 2)

    def _draw_hp(self, surface: pygame.Surface) -> None:
        if self.hp >= self.max_hp:
            return
        w = 46
        x, y = int(self.x) - w // 2, int(self.baseline) - 78
        pygame.draw.rect(surface, C.COL_HP_BG, (x, y, w, 5))
        pygame.draw.rect(surface, C.COL_HP_FG, (x, y, int(w * self.hp / self.max_hp), 5))


class Sunflower(Plant):
    """Produces a sun every few seconds."""

    PRODUCE_INTERVAL = 9.0

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "sunflower")
        self.timer = self.PRODUCE_INTERVAL * 0.5

    def on_tick(self, dt: float, game: "Game") -> None:
        self.timer -= dt
        if self.timer <= 0:
            self.timer = self.PRODUCE_INTERVAL
            game.spawn_sun(self.x, self.baseline - 20, C.SKY_SUN_AMOUNT,
                           falls=False)


class Shooter(Plant):
    """Abstract attacker that fires projectiles down its lane."""

    FIRE_INTERVAL = C.PEA_INTERVAL
    SHOTS_PER_VOLLEY = 1
    PROJECTILE = "PeaNormal"

    def __init__(self, col: int, row: int, kind: str) -> None:
        super().__init__(col, row, kind)
        self.timer = 0.5

    def on_tick(self, dt: float, game: "Game") -> None:
        if not game.lane_has_zombie(self.row, self.x):
            return
        self.timer -= dt
        if self.timer <= 0:
            self.timer = self.FIRE_INTERVAL
            game.audio.play('shoot', .12)
            for _ in range(self.SHOTS_PER_VOLLEY):
                game.projectiles.append(self.make_projectile())

    @abstractmethod
    def make_projectile(self) -> "Projectile":
        """Create the projectile this shooter fires."""


class Peashooter(Shooter):
    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "peashooter")

    def make_projectile(self) -> "Projectile":
        return Projectile(self.x + 26, self.baseline - 46, C.PEA_DAMAGE,
                          "PeaNormal", self.row)


class Repeater(Shooter):
    """Fires two peas per volley -- a one-line subclass tweak."""

    SHOTS_PER_VOLLEY = 2
    FIRE_INTERVAL = C.PEA_INTERVAL * 1.5

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "repeater")

    def make_projectile(self) -> "Projectile":
        return Projectile(self.x + 26, self.baseline - 46, C.PEA_DAMAGE,
                          "PeaNormal", self.row)


class Threepeater(Shooter):
    """Fires into its own lane plus the two adjacent lanes."""

    FIRE_INTERVAL = C.PEA_INTERVAL * 1.4

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "threepeater")

    def on_tick(self, dt: float, game: "Game") -> None:
        rows = [self.row - 1, self.row, self.row + 1]
        rows = [r for r in rows if 0 <= r < game.rows]
        if not any(game.lane_has_zombie(r, self.x) for r in rows):
            return
        self.timer -= dt
        if self.timer <= 0:
            self.timer = self.FIRE_INTERVAL
            game.audio.play('shoot', .12)
            for r in rows:
                game.projectiles.append(
                    Projectile(self.x + 26, lane_baseline(r) - 46, C.PEA_DAMAGE,
                               "PeaNormal", r))

    def make_projectile(self) -> "Projectile":
        return Projectile(self.x + 26, self.baseline - 46, C.PEA_DAMAGE,
                          "PeaNormal", self.row)


class SnowPea(Shooter):
    """Same firing contract as Peashooter but applies a slow effect."""

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "snowpea")

    def make_projectile(self) -> "Projectile":
        return Projectile(self.x + 26, self.baseline - 46, C.PEA_DAMAGE,
                          "PeaIce", self.row, slow=True)


class WallNut(Plant):
    """Tank that visibly cracks as it takes damage (three art states)."""

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "wallnut")
        self._stage = 0

    def on_tick(self, dt: float, game: "Game") -> None:
        ratio = self.hp / self.max_hp
        stage = 0 if ratio > 0.66 else (1 if ratio > 0.33 else 2)
        if stage != self._stage:
            self._stage = stage
            name = "WallNut" + (f"_cracked{stage}" if stage else "")
            self.anim.set_frames(get_assets().plant(name), reset=True)


class CherryBomb(Plant):
    """One-shot area damage. Detonates shortly after being placed."""

    FUSE = 1.2

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "cherrybomb")
        self.timer = self.FUSE

    def on_tick(self, dt: float, game: "Game") -> None:
        self.timer -= dt
        if self.timer <= 0:
            game.explosions.append(Explosion(self.x, self.baseline - 40,
                                             C.CHERRY_RADIUS))
            for z in game.zombies:
                if math.hypot(z.x - self.x, z.y - self.baseline) <= C.CHERRY_RADIUS:
                    z.take_damage(C.CHERRY_DAMAGE, boom=True)
            self.alive = False


class PotatoMine(Plant):
    """Cheap one-shot mine: arms after a delay, then explodes on contact."""

    ARM_TIME = 6.0

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "potatomine")
        self.armed = False
        self.timer = self.ARM_TIME
        self.anim.set_frames(get_assets().plant("PotatoMineInit"), reset=True)

    def on_tick(self, dt: float, game: "Game") -> None:
        if not self.armed:
            self.timer -= dt
            if self.timer <= 0:
                self.armed = True
                self.anim.set_frames(get_assets().plant("PotatoMine"), reset=True)
            return
        for z in game.zombies:
            if z.alive and z.row == self.row and abs(z.x - self.x) < C.CELL_W * 0.6:
                game.explosions.append(
                    Explosion(self.x, self.baseline - 30, C.CELL_W))
                z.take_damage(C.CHERRY_DAMAGE, boom=True)
                self.alive = False
                return


class Jalapeno(Plant):
    """One-shot that torches its entire lane with a fire sweep."""

    FUSE = 1.0

    def __init__(self, col: int, row: int) -> None:
        super().__init__(col, row, "jalapeno")
        self.timer = self.FUSE

    def on_tick(self, dt: float, game: "Game") -> None:
        self.timer -= dt
        if self.timer > 0:
            return
        # Kill every zombie in the lane and play the original's full-width
        # fire-sweep animation across that lane.
        for z in game.zombies:
            if z.row == self.row:
                z.take_damage(C.CHERRY_DAMAGE, boom=True)
        game.effects.append(LaneFire(self.row))
        self.alive = False


# -------------------------------------------------------------------- zombie
class Zombie(Entity):
    """Walks left, eats plants, and can be slowed by snow peas."""

    WALK_INTERVAL = 0.15
    DIE_INTERVAL = 0.1

    def __init__(self, x: float, row: int, kind: str) -> None:
        super().__init__(x, lane_baseline(row))
        self.row = row
        self.kind = kind
        self.spec = C.ZOMBIES[kind]
        self.hp = float(self.spec["hp"])
        self.max_hp = float(self.spec["hp"])
        self.speed = float(self.spec["speed"])
        self.color = self.spec["color"]
        self.label = self.spec["label"]
        self.slow_timer = 0.0
        self.freeze_timer = 0.0
        self.paper_hp = float(self.spec.get("paper_hp", 0))
        self.rage_timer = 0.0
        self.eat_timer = 0.0
        self.target: Optional[Plant] = None
        self._hit_flash = 0.0
        self._sets = get_assets().zombie(kind)
        self.anim = Anim(self._sets["walk"], self.WALK_INTERVAL)
        self.dying = False
        self._death_anim: Optional[Anim] = None
        self._pending_head = None
        self._death_offset = 0

    def take_damage(self, amount: float, boom: bool = False, bypass_paper: bool = False) -> None:
        if self.dying or not self.alive:
            return
        if self.paper_hp > 0 and not bypass_paper:
            absorbed = min(amount, self.paper_hp)
            self.paper_hp -= absorbed
            amount -= absorbed
            if self.paper_hp <= 0:
                self.rage_timer = 0.8
                self.anim.set_frames(self._sets["rage_walk"], reset=True)
        self.hp -= amount
        self._hit_flash = 0.1
        if self.hp <= 0:
            self.start_dying(boom=boom)

    def start_dying(self, boom: bool = False) -> None:
        """Enter the death animation instead of vanishing instantly.

        A cherry-bomb / jalapeno kill uses the charred ``BoomDie`` frames,
        an ordinary kill uses the falling-apart ``ZombieDie`` frames -- both
        taken from the original art pack.
        """
        if self.dying:
            return
        self.dying = True
        self.target = None
        frames = self._sets["boom"] if boom else self._sets["die"]
        self._death_anim = Anim(frames, self.DIE_INTERVAL, loop=False)
        self.anim = self._death_anim
        # The falling bodies have extra canvas space on the left. Keep the
        # feet in place at the transition. BoomDie already has its own head.
        if not boom:
            self._death_offset = -20 if self.kind == "newspaper" else -46
            self._pending_head = ZombieHead(self.x, self.y, self.kind)

    def apply_slow(self) -> None:
        # The newspaper shields its holder from the pea's chilling effect.
        if self.paper_hp > 0:
            return
        self.slow_timer = C.SNOW_SLOW_TIME

    def freeze(self, seconds=3.0, slow_seconds=12.0):
        if self.alive and not self.dying:
            self.freeze_timer = max(self.freeze_timer, seconds)
            self.slow_timer = max(self.slow_timer, slow_seconds)

    @property
    def current_speed(self) -> float:
        if self.freeze_timer > 0 or self.rage_timer > 0:
            return 0.0
        rage = self.spec.get("rage_multiplier", 1.0) if self.paper_hp <= 0 else 1.0
        return self.speed * rage * (C.SNOW_SLOW_FACTOR if self.slow_timer > 0 else 1.0)

    def update(self, dt: float, game: "Game") -> None:
        if not self.alive:
            return
        self._hit_flash = max(0.0, self._hit_flash - dt)

        if self.dying:
            self._death_anim.update(dt)
            # The very first falling frame is already headless.
            if self._pending_head is not None:
                game.effects.append(self._pending_head)
                self._pending_head = None
            if self._death_anim.done:
                self.alive = False
            return

        if self.freeze_timer > 0:
            self.freeze_timer = max(0.0, self.freeze_timer - dt)
            return
        if self.rage_timer > 0:
            self.rage_timer = max(0.0, self.rage_timer - dt)
            return
        if self.slow_timer > 0:
            self.slow_timer -= dt

        if self.target is None or not self.target.alive or not getattr(self.target, "edible", True):
            self.target = game.plant_in_front(self.row, self.x)
            self.eat_timer = 0.0

        if self.target is not None:
            state = "rage_attack" if self.kind == "newspaper" and self.paper_hp <= 0 else "attack"
            self.anim.set_frames(self._sets[state])
            self.eat_timer -= dt
            if self.eat_timer <= 0:
                self.eat_timer = C.EAT_INTERVAL
                self.target.take_damage(self.spec["damage"])
                game.audio.play('bite', .18)
        else:
            state = "rage_walk" if self.kind == "newspaper" and self.paper_hp <= 0 else "walk"
            self.anim.set_frames(self._sets[state])
            self.x -= self.current_speed * dt

        if self.x < C.LAWN_X - 40:
            if game.on_zombie_reached_house(self.row):
                self.start_dying()
            else:
                self.alive = False
        self.anim.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        image = self.anim.image()
        if image is None:
            self._draw_fallback(surface)
        else:
            if self._hit_flash > 0 and not self.dying:
                # Brighten RGB only; keep the sprite's alpha and blit normally.
                # Additive blending onto the lawn also brightens transparent
                # pixels, producing the old white rectangle around the zombie.
                image = image.copy()
                image.fill((95, 95, 95), special_flags=pygame.BLEND_RGB_ADD)
            blit_bottom(surface, image, self.x + self._death_offset, self.y)
        # A projectile may kill us after this tick's zombie update.
        if self._pending_head is not None:
            self._pending_head.draw(surface)
        if self.slow_timer > 0 and not self.dying:
            pygame.draw.circle(surface, (150, 220, 255),
                               (int(self.x), int(self.y) - 50), 32, 2)
        if self.freeze_timer > 0 and not self.dying:
            frost = pygame.Surface((60, 90), pygame.SRCALPHA)
            frost.fill((145, 215, 255, 100))
            surface.blit(frost, (int(self.x) - 30, int(self.y) - 90))
            pygame.draw.rect(surface, (210, 245, 255), (int(self.x) - 30, int(self.y) - 90, 60, 90), 2)
        if self.paper_hp > 0:
            rect = pygame.Rect(int(self.x) - 20, int(self.y) - 111, 40, 4)
            pygame.draw.rect(surface, (60, 60, 60), rect)
            pygame.draw.rect(surface, (225, 214, 170), (rect.x, rect.y,
                             round(40 * self.paper_hp / self.spec["paper_hp"]), 4))
        if not self.dying:
            self._draw_hp(surface)

    def _draw_fallback(self, surface: pygame.Surface) -> None:
        cx, cy = int(self.x), int(self.y)
        body = (200, 220, 255) if self._hit_flash > 0 else self.color
        pygame.draw.rect(surface, body, (cx - 18, cy - 60, 36, 52),
                         border_radius=8)
        pygame.draw.circle(surface, (225, 220, 205), (cx, cy - 64), 14)

    def _draw_hp(self, surface: pygame.Surface) -> None:
        if self.hp >= self.max_hp:
            return
        w = 40
        x, y = int(self.x) - w // 2, int(self.y) - 104
        pygame.draw.rect(surface, C.COL_HP_BG, (x, y, w, 5))
        pygame.draw.rect(surface, C.COL_HP_FG, (x, y, int(w * self.hp / self.max_hp), 5))


# ---------------------------------------------------------------- projectile
class Projectile(Entity):
    def __init__(self, x: float, y: float, damage: int, sprite: str,
                 row: int, slow: bool = False, max_x: float | None = None) -> None:
        super().__init__(x, y)
        self.damage = damage
        self.sprite = sprite
        self.row = row
        self.slow = slow
        self.max_x = C.SCREEN_W if max_x is None else min(max_x, C.SCREEN_W)
        self.image = get_assets().bullet(sprite)

    def update(self, dt: float, game: "Game") -> None:
        self.x += C.PEA_SPEED * dt
        if self.x > self.max_x:
            self.alive = False
            return
        for z in game.zombies:
            if z.alive and not z.dying and z.row == self.row and abs(z.x - self.x) < 26:
                z.take_damage(self.damage)
                game.audio.play('hit', .1)
                if self.slow:
                    z.apply_slow()
                self.alive = False
                return

    def draw(self, surface: pygame.Surface) -> None:
        if self.image is not None:
            surface.blit(self.image,
                         self.image.get_rect(center=(int(self.x), int(self.y))))
        else:
            col = (150, 220, 255) if self.slow else (110, 220, 110)
            pygame.draw.circle(surface, col, (int(self.x), int(self.y)), 8)


# ----------------------------------------------------------------------- sun
class Sun(Entity):
    """Collectable sun. Falls from the sky or pops out of a sunflower."""

    RADIUS = 24
    LIFE = 9.0
    FALL_SPEED = 60.0

    def __init__(self, x: float, y: float, amount: int, falls: bool = True) -> None:
        super().__init__(x, y)
        self.amount = amount
        self.falls = falls
        self.life = self.LIFE
        # Falling suns must reach the lawn instead of stopping behind the HUD.
        self.target_y = random.uniform(C.LAWN_Y + 60, C.SCREEN_H - 50) if falls else y
        self.anim = Anim(get_assets().sun_frames, 0.1)

    def update(self, dt: float, game: "Game") -> None:
        if self.falls and self.y < self.target_y:
            self.y = min(self.target_y, self.y + self.FALL_SPEED * dt)
        self.life -= dt
        if self.life <= 0:
            self.alive = False
        self.anim.update(dt)

    def contains(self, pos) -> bool:
        return math.hypot(pos[0] - self.x, pos[1] - self.y) <= self.RADIUS + 8

    def draw(self, surface: pygame.Surface) -> None:
        image = self.anim.image()
        if image is None:
            pygame.draw.circle(surface, C.COL_SUN, (int(self.x), int(self.y)),
                               self.RADIUS)
            return
        if self.life < 1.5:
            image = image.copy()
            image.set_alpha(int(255 * max(0.2, self.life / 1.5)))
        surface.blit(image, image.get_rect(center=(int(self.x), int(self.y))))


class Explosion(Entity):
    """Purely visual, fades out over a fraction of a second."""

    LIFE = 0.4

    def __init__(self, x: float, y: float, radius: float) -> None:
        super().__init__(x, y)
        self.radius = radius
        self.life = self.LIFE
        self.image = get_assets().misc("boom")
        self.sound_played = False

    def update(self, dt: float, game: "Game") -> None:
        if not self.sound_played:
            game.audio.play('boom', .15)
            self.sound_played = True
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        t = max(0.0, self.life / self.LIFE)
        size = max(1, int(self.radius * 2 * (1.1 - t * 0.4)))
        if self.image is not None:
            img = pygame.transform.smoothscale(self.image, (size, size))
            img = img.copy()
            img.set_alpha(int(255 * t))
            surface.blit(img, img.get_rect(center=(int(self.x), int(self.y))))
        else:
            s = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 120, 60, int(180 * t)),
                               (size // 2, size // 2), size // 2)
            surface.blit(s, (int(self.x) - size // 2, int(self.y) - size // 2))


class ZombieHead(Entity):
    """Play the detached head's rotation and bounce relative to the lawn."""

    FRAME_TIME = 0.06
    FADE_TIME = 0.22

    def __init__(self, x: float, baseline: float, kind: str = "normal") -> None:
        super().__init__(x, baseline)
        self.frames = get_assets().head_frames
        self.age = 0.0
        self.duration = len(self.frames) * self.FRAME_TIME
        self.alive = bool(self.frames)
        self.start_x = x - (46 if kind == "newspaper" else 25)
        # The seed bank covers the upper part of the first lane.
        self.start_y = max(C.BAR_H + 30, baseline - (116 if kind == "newspaper" else 99))

    def update(self, dt: float, game: "Game") -> None:
        self.age += dt
        self.alive = bool(self.frames) and self.age < self.duration + self.FADE_TIME

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive:
            return
        last = len(self.frames) - 1
        phase = min(self.age / self.FRAME_TIME, last)
        index = int(phase)
        image, center = self.frames[index]
        next_center = self.frames[min(index + 1, last)][1]
        pos = pygame.Vector2(center).lerp(next_center, phase - index)
        # Match the taller head canvas to the body's neck and foot positions
        # without scaling the artwork or letting the bounce cross into another lane.
        first_x, first_y = self.frames[0][1]
        end_y = self.frames[-1][1][1]
        fall = (pos.y - first_y) / max(1, end_y - first_y)
        x = self.start_x + pos.x - first_x
        ground_y = self.y - self.frames[-1][0].get_height() / 2
        y = self.start_y + fall * (ground_y - self.start_y)
        rect = image.get_rect(center=(round(x), round(y)))
        rect.clamp_ip(pygame.Rect(0, C.BAR_H, C.SCREEN_W, C.SCREEN_H - C.BAR_H))
        if self.age > self.duration:
            image = image.copy()
            image.set_alpha(round(255 * (1 - (self.age - self.duration) / self.FADE_TIME)))
        surface.blit(image, rect)


class LaneFire(Entity):
    """The jalapeno's fire sweep: one long animation covering a whole lane.

    Uses the original's 755-px ``JalapenoExplode`` frames, scaled to span the
    lawn and drawn along the lane's baseline.
    """

    FRAME_INTERVAL = 0.06

    def __init__(self, row: int) -> None:
        super().__init__(C.LAWN_X, lane_baseline(row))
        self.row = row
        self.anim = Anim(get_assets().plant("JalapenoExplode"),
                         self.FRAME_INTERVAL, loop=False)

    def update(self, dt: float, game: "Game") -> None:
        self.anim.update(dt)
        if self.anim.done or not self.anim.frames:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        image = self.anim.image()
        if image is None:
            return
        w, h = image.get_size()
        target_w = int(C.LAWN_W * 1.05)
        scale = target_w / w
        img = pygame.transform.smoothscale(image, (target_w, max(1, int(h * scale))))
        rect = img.get_rect(midleft=(int(C.LAWN_X - 10), int(self.y - 20)))
        surface.blit(img, rect)
