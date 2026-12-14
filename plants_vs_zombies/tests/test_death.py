# -*- coding: utf-8 -*-
"""Verify the zombie death animation and head-pop effect actually run."""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402
import config as C  # noqa: E402
from entities import Zombie, ZombieHead, lane_baseline  # noqa: E402
from game import Game  # noqa: E402


def main():
    game = Game()
    # Compare each rendered silhouette to the full head, even at the field edges.
    frames = game.assets.head_frames
    assert len(frames) == 12
    canvas = pygame.Surface((C.SCREEN_W, C.SCREEN_H), pygame.SRCALPHA)
    for row, x in [(0, 55), (2, 400), (4, 795)]:
        head = ZombieHead(x, lane_baseline(row))
        for image, _ in frames:
            canvas.fill((0, 0, 0, 0))
            head.draw(canvas)
            bounds = canvas.get_bounding_rect()
            assert bounds.top >= C.BAR_H and bounds.height >= 45
            assert bounds.size == image.get_size()
            assert pygame.mask.from_surface(canvas).count() == pygame.mask.from_surface(image).count()
            head.update(head.FRAME_TIME, game)
        assert bounds.bottom == lane_baseline(row)
        head.update(head.FADE_TIME + 0.01, game)
        assert not head.alive
    game.start_level(0, "adventure")
    game.state = "playing"
    dt = 1.0 / C.FPS

    # Normal kill -> should play the "die" animation, not vanish instantly.
    z = Zombie(400, 2, "normal")
    game.zombies.append(z)
    z.take_damage(9999)
    assert z.dying, "zombie did not enter the dying state"
    frames = len(z._death_anim.frames)
    steps = 0
    seen = set()
    while z.alive and steps < int(5 / dt):
        game.update(dt)
        game.draw()
        seen.update(e for e in game.effects if isinstance(e, ZombieHead))
        assert len(seen) == 1
        steps += 1
    assert not z.alive
    print(f"normal kill: death frames={frames} gone after {steps * dt:.2f}s "
          f"heads spawned={len(seen)}")

    # Boom kill -> charred frames.
    game2 = Game()
    game2.state = "playing"
    z2 = Zombie(400, 1, "cone")
    game2.zombies.append(z2)
    z2.take_damage(9999, boom=True)
    boom_frames = len(z2._death_anim.frames)
    steps = 0
    while z2.alive and steps < int(5 / dt):
        game2.update(dt)
        game2.draw()
        assert not any(isinstance(e, ZombieHead) for e in game2.effects)
        steps += 1
    assert not z2.alive
    print(f"boom kill:   death frames={boom_frames} gone after {steps * dt:.2f}s")
    assert frames > 1 and boom_frames > 1, "death animations have no frames"
    print("PASS: zombie death animations play before the zombie is removed")


if __name__ == "__main__":
    main()
