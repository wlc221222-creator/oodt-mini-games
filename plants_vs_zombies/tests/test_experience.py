"""Behavioral checks for durable profiles, focus, loadouts, audio and mowers."""
import os
import sys
import tempfile
import json
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame
import save
import config as C
import selector
from game import Game
from entities import Zombie, Sun


def main():
    original = save.SAVE_PATH
    try:
        with tempfile.TemporaryDirectory(prefix='pvz_experience_') as temp:
            root = Path(temp)
            save.SAVE_PATH = str(root / 'durable.json')
            a = {'unlocked': 1, 'plants': C.START_PLANTS + ['wallnut'], 'custom': 'keep'}
            b = dict(a, unlocked=2, plants=C.START_PLANTS + ['wallnut', 'snowpea'])
            assert save.save(a) and save.save(b)
            assert json.loads(Path(save.SAVE_PATH + '.bak').read_text('utf-8')) == a
            real_replace = os.replace
            def fail_primary(src, dst):
                if str(dst) == save.SAVE_PATH:
                    raise OSError('simulated full disk')
                return real_replace(src, dst)
            with patch.object(save.os, 'replace', side_effect=fail_primary):
                assert not save.save(dict(b, unlocked=3)) and save.last_error
            assert save.load() == b and not list(root.glob('*.tmp'))
            Path(save.SAVE_PATH).write_text('{broken', encoding='utf-8')
            assert save.load() == b and save.last_notice
            assert save.save(b) and not save.last_error and not save.last_notice

            legacy = root / 'old-source'
            legacy.mkdir()
            (legacy / 'savegame.json').write_text(json.dumps(b), encoding='utf-8')
            with patch.dict(os.environ, {'LOCALAPPDATA': str(root / 'appdata')}), \
                 patch.object(save, '__file__', str(legacy / 'save.py')):
                save.SAVE_PATH = save.default_save_path()
                assert save.load() == b and Path(save.SAVE_PATH).is_file()
                shared = save.default_save_path()
                with patch.object(sys, 'frozen', True, create=True):
                    assert save.default_save_path() == shared
                assert (legacy / 'savegame.json').is_file()
            print('PASS: atomic failure preserves progress, last-good backup recovery, source/EXE shared profile and legacy migration')

            save.SAVE_PATH = str(root / 'game.json')
            g = Game()
            g.start_level(0, 'select')
            g.seeds = list(C.START_PLANTS)
            g._start_battle()
            g.zombies = [Zombie(650, 2, 'normal')]
            g.suns = [Sun(300, 300, 25, False)]
            g.cooldowns['peashooter'] = 4
            g.selected = 'sunflower'
            g.drag_kind = 'sunflower'
            before = (g.elapsed, g.zombies[0].x, g.suns[0].life, g.cooldowns['peashooter'])
            g.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
            assert g.state == 'paused' and g.drag_kind is None
            g.update(3)
            assert before == (g.elapsed, g.zombies[0].x, g.suns[0].life, g.cooldowns['peashooter'])
            g.handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
            assert g.state == 'paused'
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            g.update(.1)
            assert g.elapsed > before[0]
            g.handle_event(pygame.event.Event(pygame.WINDOWMINIMIZED))
            assert g.state == 'paused'
            print('PASS: focus loss/minimize freezes battle, drag cancelled, focus return requires explicit resume')

            g.unlocked = len(C.LEVELS)-1
            g.owned_plants = list(C.SHOP_ORDER)
            g.start_level(4, 'select')
            chosen = ['sunflower', 'snowpea', 'wallnut', 'chomper', 'squash', 'spikeweed', 'repeater', 'jalapeno']
            g.seeds = chosen[:]
            g._start_battle()
            resumed = Game()
            resumed.start_level(4, 'select')
            assert resumed.seeds == chosen
            resumed._on_choose_click((390, 520))
            assert not resumed.seeds
            resumed.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a))
            resumed.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c))
            assert not resumed.seeds
            resumed.start_level(5, 'select')
            resumed.seeds = ['sunshroom', 'puffshroom', 'snowpea', 'wallnut', 'chomper', 'squash', 'spikeweed', 'scaredyshroom']
            resumed._start_battle()
            again = Game()
            again.start_level(5, 'select')
            assert again.seeds == resumed.seeds
            again.start_level(4, 'select')
            assert again.seeds == chosen
            again.unlocked = 0
            again.owned_plants = list(C.START_PLANTS)
            again.start_level(0, 'select')
            assert set(again.seeds) <= set(C.START_PLANTS)
            print('PASS: day/night loadouts persist independently, clear click/C work and first-play locked plants stay unavailable')

            g = Game()
            assert g.audio.ready
            assert {'plant', 'sun', 'bite', 'boom', 'wave', 'win', 'mower'} <= g.audio.sounds.keys()
            assert {'garden', 'choose', 'day', 'night'} <= g.audio.music_tracks.keys()
            assert all(sound.get_length() > .02 for sound in g.audio.sounds.values())
            g.state = 'settings'
            g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                pos=(selector.VOLUME_TRACKS[0].x, selector.VOLUME_TRACKS[0].centery)))
            assert g.audio.music_volume == 0
            rect = selector.VOLUME_TRACKS[1]
            g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                pos=(rect.x+rect.w//2, rect.centery)))
            assert g.audio.effects_volume == .5
            g.audio.update('playing')
            assert g.audio.scene == 'day'
            g.audio.update('playing', True)
            assert g.audio.scene == 'night'
            reloaded = Game()
            assert reloaded.audio.music_volume == 0 and reloaded.audio.effects_volume == .5
            with patch('pygame.mixer.get_init', return_value=None), patch('pygame.mixer.init', side_effect=pygame.error('no device')):
                from audio import Audio
                silent = Audio()
                assert not silent.ready
                silent.play('plant')
                silent.update('playing')
            print('PASS: all audio assets decode, scene loops switch, independent music/effect settings persist and absent hardware is supported')

            g = Game()
            g.start_level(0, 'select')
            g.state = 'playing'
            near = Zombie(42, 1, 'normal')
            far = Zombie(400, 1, 'bucket')
            adjacent = Zombie(400, 2, 'normal')
            g.zombies = [near, far, adjacent]
            g.update(.05)
            assert near.dying and g.mowers[1].active and not adjacent.dying
            at = g.mowers[1].x
            g.state = 'paused'
            g.update(1)
            assert g.mowers[1].x == at
            g.state = 'playing'
            g.mowers[1].update(1.4, g)
            assert far.dying and not adjacent.dying
            g.mowers[1].update(2, g)
            assert g.mowers[1].spent
            g.zombies.append(Zombie(C.LAWN_X - 41, 1, 'normal'))
            g.update(.01)
            assert g.state == 'lost'
            g.start_level(0, 'select')
            assert len(g.mowers) == 5 and not any(m.active or m.spent for m in g.mowers)
            g.state = 'playing'
            g.zombies = [Zombie(80, 3, 'normal')]
            g.update(10)
            assert g.state == 'playing' and g.zombies[0].dying
            print('PASS: one mower per lane, swept collision, pause, spent-lane defeat, retry reset and large-frame emergency rescue')

            for index in range(len(C.LEVELS)):
                g.start_level(index, 'select')
                g.state = 'playing'
                for _ in range(6000):
                    g.update(.25)
                    if g.state != 'playing':
                        break
                assert g.state == 'lost', (index, g.state)
            print('PASS: all 14 empty lawns still lose; mowers provide a single recovery rather than automatic victory')

            g.start_level(0, 'select')
            g.unlocked = 0
            g.owned_plants = list(C.START_PLANTS)
            with patch.object(save, 'save', return_value=False):
                save.last_error = 'simulated full disk'
                g.state = 'playing'
                g.wave_index = len(g.waves)
                g.zombies = []
                g._check_victory()
                assert g.unlocked == 1 and 'wallnut' in g.owned_plants and g.storage_issue
                g.draw()
            g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(720, 570)))
            assert not g.storage_issue and save.load()['unlocked'] == 1
            print('PASS: failed win saves show a persistent retry action and retry keeps earned rewards')
    finally:
        save.SAVE_PATH = original
        pygame.quit()


if __name__ == '__main__':
    main()
