"""Chinese typography and menu/pause/result screens for the fruit defense game."""
import os
import math
from functools import lru_cache

import pygame

import config as C
from art import (BATTLE_UI, RANGE_ATLAS, CARROT_HEALTH_FRAMES, character_image,
                 fruit_image, load_image, sprite_image, tower_shop_icon)
from entities import tile_center
from scenery import field_image
from presentation import INK, PAPER, MUTED, GOLD, panel, button, scene, motes, leaves, star, lock


def load_font(size):
    for path in (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf',
                 '/System/Library/Fonts/PingFang.ttc',
                 '/System/Library/Fonts/STHeiti Medium.ttc',
                 '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'):
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size)
            except (OSError, pygame.error):
                continue
    return pygame.font.Font(None, size)


@lru_cache(maxsize=8)
def panel_background(size, dark=False):
    image = pygame.Surface(size)
    top, bottom = ((48, 80, 57), (27, 54, 40)) if dark else ((249, 242, 215), (220, 206, 163))
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        color = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
        pygame.draw.line(image, color, (0, y), (size[0], y))
    pygame.draw.line(image, (181, 159, 93), (0, 0), (size[0], 0), 2)
    return image


@lru_cache(maxsize=16)
def menu_image(name, width):
    image = load_image(f'original/MenuScene/{name}.png')
    height = round(width * image.get_height() / image.get_width())
    return pygame.transform.smoothscale(image, (width, height))


class GameUI:
    @property
    def primary_rect(self):
        if self.game.state == 'menu':
            return pygame.Rect(256, 564, 288, 87)
        return pygame.Rect(245, 365, 310, 48)

    @property
    def secondary_rect(self):
        if self.game.state == 'menu':
            return pygame.Rect(698, 22, 84, 84)
        return pygame.Rect(245, 425, 310, 42)

    level_button_rect = pygame.Rect(318, 666, 164, 40)
    pause_rect = pygame.Rect(520, C.HUD_H + C.FIELD_H + 4, 120, 28)
    speed_rect = pygame.Rect(650, C.HUD_H + C.FIELD_H + 40, 130, 28)
    upgrade_rect = pygame.Rect(520, C.HUD_H + C.FIELD_H + 128, 125, 32)
    sell_rect = pygame.Rect(655, C.HUD_H + C.FIELD_H + 128, 125, 32)
    back_rect = pygame.Rect(24, 24, 120, 34)

    def __init__(self, game):
        self.game = game
        self.fonts = {size: load_font(size) for size in (13, 15, 18, 22, 28, 32, 38)}
        for size in (28, 32, 38):
            self.fonts[size].set_bold(True)
        self.time = 0.0

    def update(self, dt):
        # Presentation keeps breathing in menus, while the simulation stays paused.
        self.time = (self.time + max(0.0, dt)) % 3600

    def text(self, value, center, size=18, color=(245, 235, 204)):
        image = self.fonts[size].render(value, True, color)
        self.game.screen.blit(image, image.get_rect(center=center))

    def button(self, rect, label, tone='green', enabled=True):
        button(self.game.screen, rect, label, self.fonts[15 if rect.h < 40 else 22], tone, enabled)

    def draw_shop(self):
        g = self.game
        base = C.SCREEN_H - C.SHOP_H
        g.screen.blit(panel_background((C.SCREEN_W, C.SHOP_H)), (0, base))
        panel(g.screen, (514, base + 34, 274, 132), fill=(238, 233, 195), radius=10, shadow=2)
        for i, kind in enumerate(C.SHOP_ORDER):
            spec, rect = C.FRUITS[kind], g._card_rect(i)
            opened = kind in g.available_towers
            selected = g.selected == kind
            affordable = opened and g.coins >= spec['cost']
            color = (255, 243, 184) if selected else (255, 251, 232) if affordable else (218, 218, 201)
            hovered = rect.collidepoint(pygame.mouse.get_pos())
            panel(g.screen, rect, color, GOLD if selected or hovered and opened else (153, 155, 109),
                  radius=8, shadow=2)
            sprite = tower_shop_icon(kind, 46, affordable)
            g.screen.blit(sprite, sprite.get_rect(center=(rect.x + 26, rect.centery)))
            self.text(str(i + 1), (rect.x + 7, rect.y + 7), 13, INK)
            detail = spec['role'] if opened else f'第{spec["unlock"]}关开放'
            for value, y in ((spec['label'], 10), (detail, 31)):
                text = self.fonts[13].render(value, True, INK if opened else MUTED)
                g.screen.blit(text, (rect.x + 48, rect.y + y))
        self.button(self.speed_rect, f'速度 {g.speed_multiplier}倍 [Tab]')
        tower = g.inspected if g.inspected and g.inspected.alive else None
        if tower:
            self.text(f'{tower.label}  {tower.level}级', (580, base + 54), 15, (44, 70, 40))
            self.text(f'伤害{tower.damage:g}  射程{tower.rng / C.TILE:.1f}格', (650, base + 87), 15, (64, 80, 46))
            self.text(f'每{tower.interval:.2f}秒攻击', (650, base + 109), 13, (94, 103, 65))
            self.button(self.upgrade_rect, f'升级 {tower.upgrade_cost} [U]' if tower.upgrade_cost else '已满三级',
                        enabled=bool(tower.upgrade_cost and g.coins >= tower.upgrade_cost))
            self.button(self.sell_rect, f'出售 {tower.sell_value}', 'cream')
        else:
            self.text(f'本关开放 {len(g.available_towers)} / 8 种塔', (580, base + 54), 13, (44, 70, 40))
            self.text('点空地建塔，点炮塔升级或出售', (650, base + 99), 15, (64, 80, 46))
            self.text(C.LEVELS[g.level_index]['hint'], (650, base + 132), 15, (120, 95, 37))

    def draw_hud(self):
        g = self.game
        g.screen.blit(panel_background((C.SCREEN_W, C.HUD_H), True), (0, 0))
        pygame.draw.rect(g.screen, (31, 57, 40), (9, 7, 155, 42), border_radius=10)
        pygame.draw.circle(g.screen, (165, 113, 34), (32, 28), 14)
        pygame.draw.circle(g.screen, (244, 198, 72), (32, 26), 12)
        pygame.draw.circle(g.screen, (255, 228, 135), (32, 26), 8, 2)
        self.text('金币', (82, 17), 13, (225, 224, 177))
        self.text(str(g.coins), (90, 35), 22, (255, 225, 131))
        level = C.LEVELS[g.level_index]
        image = self.fonts[18].render(level['name'], True, (247, 242, 209))
        g.screen.blit(image, (183, 5))
        self.text(f"第 {min(g.wave_index + 1, len(level['waves']))}/{len(level['waves'])} 波", (534, 19), 15)
        detail = self.fonts[13].render(f'击杀 {g.kills}    积分 {g.score}', True, (196, 216, 173))
        g.screen.blit(detail, (184, 33))
        self.text(f'萝卜生命 {max(0, g.carrot.hp):g}/{C.CARROT_HP}', (693, 13), 13)
        rect = pygame.Rect(605, 28, 176, 15)
        pygame.draw.rect(g.screen, (20, 38, 28), rect.inflate(4, 4), border_radius=8)
        color = ((160, 203, 101) if g.carrot.hp == 3 else
                 (239, 187, 75) if g.carrot.hp == 2 else (237, 117, 94))
        for i in range(C.CARROT_HP):
            left = rect.x + round(i * rect.w / C.CARROT_HP)
            right = rect.x + round((i + 1) * rect.w / C.CARROT_HP)
            slot = pygame.Rect(left + 1, rect.y, right - left - 3, rect.h)
            filled = i < g.carrot.hp
            pygame.draw.rect(g.screen, color if filled else (59, 77, 55), slot, border_radius=4)
            if filled:
                pygame.draw.line(g.screen, (255, 235, 174),
                                 (slot.x + 3, slot.y + 3), (slot.right - 4, slot.y + 3), 2)

    def field_actions(self):
        g = self.game
        if g.selected or g.state != 'playing' or g.guide_open:
            return []
        if g.inspected and g.inspected.alive:
            cell = g.inspected.col, g.inspected.row
            actions = ['upgrade', 'sell']
        elif g.build_cell:
            cell = g.build_cell
            actions = g.available_towers
        else:
            return []
        x, y = tile_center(*cell)
        width, height, gap = 52, 52, 2
        cols = min(4, len(actions))
        rows = (len(actions) + cols - 1) // cols
        left = max(gap, min(x - (cols * (width + gap) - gap) // 2,
                            C.FIELD_W - cols * (width + gap)))
        top = y - C.TILE // 2 - rows * (height + gap)
        if top < C.HUD_H + gap:
            top = y + C.TILE // 2 + gap
        return [(action, pygame.Rect(left + (i % cols) * (width + gap),
                                     top + (i // cols) * (height + gap), width, height))
                for i, action in enumerate(actions)]

    def draw_field_actions(self):
        g = self.game
        for action, rect in self.field_actions():
            size = min(rect.size)
            if action == 'upgrade':
                price = g.inspected.upgrade_cost
                frame = 'upgrade_0_CN' if price is None else f'upgrade_{price if price <= g.coins else -price}'
                image = sprite_image(BATTLE_UI, frame + '.png', size)
            elif action == 'sell':
                image = sprite_image(BATTLE_UI, f'sell_{g.inspected.sell_value}.png', size)
            else:
                image = tower_shop_icon(action, size, g.coins >= C.FRUITS[action]['cost'])
            g.screen.blit(image, image.get_rect(center=rect.center))
        if g.build_cell:
            frame = f'select_0{1 + int(self.time * 8) % 4}.png'
            marker = sprite_image(BATTLE_UI, frame, C.TILE)
            g.screen.blit(marker, marker.get_rect(center=tile_center(*g.build_cell)))

    def draw_placement(self, pos=None):
        g = self.game
        cell = g.field_cell(pygame.mouse.get_pos() if pos is None else pos)
        tower = g.inspected if g.inspected and g.inspected.alive else (g.fruit_at(*cell) if cell else None)
        if g.selected and cell is None or not g.selected and tower is None:
            return
        if not g.selected:
            cell = tower.col, tower.row
        col, row = cell
        kind = g.selected or tower.kind
        x, y = tile_center(col, row)
        y -= C.HUD_H
        overlay = pygame.Surface((C.FIELD_W, C.FIELD_H), pygame.SRCALPHA)
        radius = round(C.FRUITS[kind]['rng'] * C.TILE if g.selected else tower.rng)
        ring = sprite_image(RANGE_ATLAS, 'range_200.png', 2 * radius)
        overlay.blit(ring, ring.get_rect(center=(x, y)))
        rect = pygame.Rect(col * C.TILE, row * C.TILE, C.TILE, C.TILE)
        if g.selected:
            marker = 'forbidden.png' if g.building_error(cell) else 'select_01.png'
            overlay.blit(sprite_image(BATTLE_UI, marker, C.TILE), rect)
            ghost = fruit_image(kind, C.TOWER_SPRITE_SIZE).copy()
            ghost.set_alpha(150)
            overlay.blit(ghost, ghost.get_rect(center=(x, y)))
        g.screen.blit(overlay, (0, C.HUD_H))

    def draw_battle_info(self, pos=None):
        g = self.game
        if g.notice_timer > 0:
            message = g.notice
        elif g.selected:
            cell = g.field_cell(pygame.mouse.get_pos() if pos is None else pos)
            reason = g.building_error(cell) if cell else "移动到草地查看射程，右键取消"
            message = f"{C.FRUITS[g.selected]['label']} · {reason or '可建造，左键确认'}"
        elif g.wave_timer < 0:
            message = f"下一波还有 {math.ceil(-g.wave_timer)} 秒 · 提前布置防线"
        else:
            message = f"{C.LEVELS[g.level_index]['wave_labels'][g.wave_index]} · 场上 {len(g.monsters)} 只 · 点击炮塔升级"
        # The last map row remains unobstructed; feedback sits above the cards.
        strip = pygame.Rect(10, C.SCREEN_H - C.SHOP_H + 4, 500, 27)
        pygame.draw.rect(g.screen, (44, 68, 45), strip, border_radius=8)
        self.text(message, (260, C.SCREEN_H - C.SHOP_H + 16), 13,
                  (255, 218, 145) if g.notice_timer > 0 else (235, 244, 211))

    def draw_menu(self):
        g = self.game
        t = self.time

        def layer(name, width, center, angle=0):
            image = menu_image(name, width)
            if angle:
                image = pygame.transform.rotate(image, angle)
            g.screen.blit(image, image.get_rect(center=center))

        # Cover the taller play window while preserving the island and logo proportions.
        layer('MainBG', round(C.SCREEN_H * 1.5), (400, C.SCREEN_H // 2))
        layer('Cloud', 190, (round((t * 19 + 64) % 1040) - 100, 107))
        layer('Cloud2', 77, (870 - round((t * 12 + 172) % 960), 152))
        layer('FlyMonster', 127, (132, 184 + round(8 * math.sin(t * 2.5))))

        sway = 3 * math.sin(t * 2)
        layer('Leaf1', 107, (342, 211), sway)
        layer('leaf2', 102, (459, 203), -sway)
        layer('Leaf3', 110, (400, 186), sway)
        layer('CarrotBody', 191, (399, 283))
        layer('MainTitle', 450, (420, 384))

        start = self.primary_rect
        bright = start.collidepoint(pygame.mouse.get_pos())
        layer('Btn_NormalModleLight' if bright else 'Btn_NormalModle', start.w, start.center)
        layer('Btn_Help', 78, (self.secondary_rect.centerx, 52))
        self.menu_caption('图鉴 [I]', (self.secondary_rect.centerx, 86), 15)
        self.menu_caption(f'第 {g.progress["unlocked"]} 关  ·  Enter 开始', (400, 535), 18)
        self.menu_caption('选择关卡 [L]  ›', self.level_button_rect.center, 22)

    def menu_caption(self, value, center, size):
        font = self.fonts[size]
        ink = font.render(value, True, (21, 90, 130))
        text = font.render(value, True, (255, 254, 237))
        rect = text.get_rect(center=center)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 2)):
            self.game.screen.blit(ink, rect.move(dx, dy))
        self.game.screen.blit(text, rect)

    def draw_overlay(self):
        g = self.game
        overlay = pygame.Surface(g.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((17, 40, 29, 172))
        g.screen.blit(overlay, (0, 0))
        panel(g.screen, (100, 123, 600, 435), radius=25, border=(185, 159, 86), shadow=8)
        banner = pygame.Rect(151, 143, 498, 63)
        pygame.draw.polygon(g.screen, (65, 103, 55), [(131, 155), (161, 155), (161, 207), (131, 207), (143, 181)])
        pygame.draw.polygon(g.screen, (65, 103, 55), [(639, 155), (669, 155), (657, 181), (669, 207), (639, 207)])
        panel(g.screen, banner, (91, 143, 72) if g.state != 'lost' else (147, 112, 82),
              (73, 107, 58), radius=12, shadow=3)
        titles = {'paused': '休息一下，再出发', 'levelclear': '本关守住了！',
                  'won': '八关通关，守护成功！', 'lost': '再试一次，守住萝卜'}
        self.text(titles[g.state], (400, 174), 32)
        sprite = character_image('carrot', 140, frame=CARROT_HEALTH_FRAMES[max(0, min(3, int(g.carrot.hp)))])
        g.screen.blit(sprite, sprite.get_rect(center=(207, 278)))
        self.text(C.LEVELS[g.level_index]['name'], (463, 231), 18, INK)
        for x, value, label in ((330, g.score, '累计积分'), (440, g.kills, '击败怪物'),
                                 (550, f'{max(0, g.carrot.hp):g} / 3', '萝卜生命')):
            panel(g.screen, (x - 46, 257, 96, 65), (239, 235, 197), (200, 192, 134), radius=10, shadow=2)
            self.text(str(value), (x + 2, 278), 22, INK)
            self.text(label, (x + 2, 305), 13, MUTED)
        self.text(f'防守用时 {g.elapsed:.1f} 秒  ·  剩余 {g.coins} 金币', (400, 344), 15, MUTED)
        if g.state in ('levelclear', 'won'):
            for i in range(3):
                star(g.screen, (177 + i * 28, 332), 12,
                     (255, 208, 71) if i < g.carrot.hp else (194, 197, 165))
        primary = ('继续防守  [P / Enter]' if g.state == 'paused' else
                   f'前往第 {g.level_index + 2} 关  [Enter]' if g.state == 'levelclear' else '重新挑战  [R / Enter]')
        self.button(self.primary_rect, primary, 'orange')
        self.button(self.secondary_rect, '返回主菜单  [Esc]', 'cream')
        tip = ('下一关恢复三血，重新分配开局金币' if g.state == 'levelclear' else
               '八关全部守住啦！可以在冒险地图挑战满血通关' if g.state == 'won' else
               '搭配减速与范围攻击，拐弯处更适合集中火力' if g.state == 'lost' else
               '喝口水，想一想下一座塔要放在哪里')
        self.text(tip, (400, 499), 15, INK)
        leaves(g.screen, (122, 538), 30)
        leaves(g.screen, (678, 538), 30)
        footnote = ('通关进度暂未写入，请检查存档目录权限' if g.save_error and g.state in ('levelclear', 'won')
                    else '通关进度已保存' if g.state in ('levelclear', 'won') else '按 I 查看防守手册')
        self.text(footnote, (400, 533), 13, (160, 96, 54) if g.save_error else MUTED)

    @staticmethod
    def level_rect(index):
        return pygame.Rect(25 + index % 4 * 190, 190 + index // 4 * 210, 175, 185)

    def draw_level_select(self):
        g = self.game
        g.screen.blit(scene(2), (0, 0))
        motes(g.screen, self.time)
        self.button(self.back_rect, '‹ 返回 [L]', 'cream')
        self.text('冒险地图', (400, 83), 38, (255, 248, 206))
        self.text('冒险地图', (400, 80), 38, INK)
        panel(g.screen, (204, 120, 392, 37), (255, 248, 213), radius=16, shadow=2)
        self.text('跨过云海，穿过丛林，守到沙海尽头', (400, 138), 18, INK)
        self.text(f"已开放 {g.progress['unlocked']} / 8", (695, 41), 15, INK)
        # A light dotted trail sits behind the cards, leaving their content clear.
        centers = [self.level_rect(i).center for i in range(8)]
        for start, end in zip(centers, centers[1:]):
            distance = math.dist(start, end)
            for step in range(0, round(distance), 15):
                t = step / distance
                pos = (round(start[0] + (end[0] - start[0]) * t),
                       round(start[1] + (end[1] - start[1]) * t))
                pygame.draw.circle(g.screen, (247, 238, 183), pos, 3)
        for i, level in enumerate(C.LEVELS):
            rect = self.level_rect(i)
            opened = i < g.progress['unlocked']
            best = g.progress['best'].get(str(i))
            hover = opened and rect.collidepoint(pygame.mouse.get_pos())
            panel(g.screen, rect, PAPER if opened else (219, 224, 187),
                  GOLD if best == 3 or hover else (114, 144, 79), shadow=7 if hover else 4)
            g.screen.blit(level_thumbnail(i, not opened), (rect.x + 5, rect.y + 5))
            pygame.draw.circle(g.screen, (63, 100, 60), (rect.x + 22, rect.y + 21), 15)
            self.text(str(i + 1).zfill(2), (rect.x + 22, rect.y + 21), 15)
            if not opened:
                lock(g.screen, (rect.centerx, rect.y + 48), 26)
            elif best:
                for n in range(3):
                    star(g.screen, (rect.right - 65 + n * 21, rect.y + 77), 9,
                         (255, 211, 75) if n < best else (198, 206, 173))
            else:
                pygame.draw.rect(g.screen, (78, 128, 67), (rect.right - 66, rect.y + 65, 56, 24), border_radius=9)
                self.text('出发 ›', (rect.right - 38, rect.y + 77), 13)
            self.text(level['name'].split(' · ')[-1], (rect.centerx, rect.y + 115), 18, INK)
            self.text(f"{len(level['waves'])} 波  ·  {len(level['towers'])} 种塔", (rect.centerx, rect.y + 143), 15, MUTED)
            label = f'最佳剩余 {best}/3 血' if best else f"开局 {level['start_coins']} 金币" if opened else '通关前一关解锁'
            self.text(label, (rect.centerx, rect.y + 168), 13, (135, 109, 47))
        panel(g.screen, (135, 619, 530, 70), border=(154, 161, 102), shadow=4)
        star(g.screen, (167, 644), 13)
        self.text('点选已开放关卡，开始守护萝卜', (413, 640), 18, INK)
        self.text('金色边框代表满血通关  ·  Esc / L 返回', (400, 671), 15, MUTED)


@lru_cache(maxsize=16)
def level_thumbnail(index, locked=False):
    image = pygame.transform.smoothscale(field_image(index), (165, 90))
    if locked:
        image = pygame.transform.grayscale(image)
        tint = pygame.Surface(image.get_size(), pygame.SRCALPHA)
        tint.fill((66, 83, 54, 82))
        image.blit(tint, (0, 0))
    rounded = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    pygame.draw.rect(rounded, (255, 255, 255), rounded.get_rect(), border_radius=11)
    image = image.convert_alpha()
    image.blit(rounded, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return image
