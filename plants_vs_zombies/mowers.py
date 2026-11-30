"""One emergency mower per lane with a swept collision path."""
import math
import pygame
import config as C


class LawnMower:
    SPEED = 340.
    TRIGGER_X = C.LAWN_X + 8

    def __init__(self, row):
        self.row = row
        self.x = C.LAWN_X - 14.
        self.active = self.spent = False
        self.age = 0.

    def trigger(self, game):
        if not self.active and not self.spent:
            self.active = True
            game.audio.play('mower', .2)
            game.show_notice(f'第 {self.row + 1} 行小推车启动！本关仅此一次')

    def update(self, dt, game):
        if self.spent:
            return
        live = [z for z in game.zombies if z.alive and not z.dying and z.row == self.row]
        if not self.active and any(z.x <= self.TRIGGER_X for z in live):
            self.trigger(game)
        if not self.active:
            return
        old = self.x
        self.x += self.SPEED * dt
        self.age += dt
        for zombie in live:
            if old - 38 <= zombie.x <= self.x + 38:
                zombie.start_dying()
        if self.x > C.SCREEN_W + 65:
            self.active = False
            self.spent = True

    def draw(self, canvas):
        if self.spent:
            return
        x = round(self.x)
        y = C.LAWN_Y + self.row * C.CELL_H + C.PLANT_BASELINE - 5
        pygame.draw.ellipse(canvas, (39, 44, 25), (x - 23, y - 3, 48, 10))
        pygame.draw.lines(canvas, (45, 48, 45), False,
                          [(x - 10, y - 15), (x - 22, y - 42), (x - 32, y - 42)], 4)
        pygame.draw.rect(canvas, (59, 27, 18), (x - 24, y - 18, 48, 17), border_radius=6)
        pygame.draw.rect(canvas, (173, 51, 35), (x - 22, y - 21, 45, 17), border_radius=5)
        pygame.draw.line(canvas, (231, 111, 64), (x - 17, y - 19), (x + 15, y - 19), 2)
        pygame.draw.rect(canvas, (48, 53, 47), (x - 9, y - 32, 23, 16), border_radius=4)
        for dx in (-15, 16):
            pygame.draw.circle(canvas, (28, 28, 26), (x + dx, y), 8)
            pygame.draw.circle(canvas, (157, 155, 132), (x + dx, y), 4)
            pygame.draw.line(canvas, (65, 65, 57), (x + dx, y),
                (x + dx + round(math.cos(self.age * 25) * 4), y + round(math.sin(self.age * 25) * 4)), 2)
