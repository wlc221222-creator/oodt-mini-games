"""Regression checks for lane rendering and bite durability."""
import os
from pathlib import Path
import sys
import tempfile

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame
import config as C
import save
from entities import CherryBomb, Threepeater, WallNut, Zombie, lane_baseline
from game import Game


def main():
    old_save = save.SAVE_PATH
    try:
        with tempfile.TemporaryDirectory() as temp:
            save.SAVE_PATH = str(Path(temp) / 'progress.json')
            game = Game()
            for row, lanes, trigger in ((0, [0, 1], 1), (2, [1, 2, 3], 3), (4, [3, 4], 3)):
                shooter = Threepeater(2, row)
                game.projectiles = []
                game.zombies = [Zombie(shooter.x + 100, trigger, 'normal')]
                shooter.update(.5, game)
                assert [pea.row for pea in game.projectiles] == lanes
                assert [pea.y for pea in game.projectiles] == [lane_baseline(lane) - 46 for lane in lanes]
                enemies = [Zombie(shooter.x + 100, lane, 'normal') for lane in lanes]
                game.zombies = enemies + [Zombie(shooter.x + 100, (row + 2) % 5, 'normal')]
                for _ in range(30):
                    for pea in game.projectiles:
                        if pea.alive:
                            pea.update(1 / 60, game)
                assert all(z.hp == z.max_hp - C.PEA_DAMAGE for z in enemies)
                assert game.zombies[-1].hp == game.zombies[-1].max_hp

            cherry = CherryBomb(2, 2)
            attackers = [Zombie(cherry.x + 10, cherry.row, 'bucket') for _ in range(4)]
            game.plants = [cherry]
            game.zombies = attackers
            game.explosions = []
            for _ in range(60):
                cherry.update(1 / 60, game)
                for zombie in attackers:
                    zombie.update(1 / 60, game)
            assert 0 < cherry.hp < cherry.max_hp and cherry.alive
            cherry.update(.25, game)
            assert not cherry.alive and len(game.explosions) == 1
            assert all(z.dying for z in attackers)

            wall = WallNut(2, 2)
            attacker = Zombie(wall.x + 10, wall.row, 'normal')
            game.plants = [wall]
            for _ in range(19):
                attacker.update(C.EAT_INTERVAL, game)
                wall.update(0, game)
            assert wall.alive and wall._stage == 2
            attacker.update(C.EAT_INTERVAL, game)
            assert not wall.alive
    finally:
        save.SAVE_PATH = old_save
        pygame.quit()
    print('PASS: visible lanes and lane damage, cherry fuse under bites, wall-nut durability')


if __name__ == '__main__':
    main()
