"""Original scene music and exactly-once three-second pre-wave warning."""
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame
import save
import config as C
from game import Game


def main():
    old = save.SAVE_PATH
    try:
        with tempfile.TemporaryDirectory(prefix='pvz_original_music_') as temp:
            save.SAVE_PATH = str(Path(temp) / 'save.json')
            g = Game()
            assert set(g.audio.music_tracks) == {'garden', 'choose', 'day', 'night'}
            for path in g.audio.music_tracks.values():
                assert path.suffix == '.ogg'
                sound = pygame.mixer.Sound(str(path))
                assert sound.get_length() > 20
            with patch('pygame.mixer.music.play', wraps=pygame.mixer.music.play) as play:
                g.audio.update('menu')
                g.audio.update('menu')
                assert play.call_count == 1 and g.audio.scene == 'garden'
                g.audio.update('choosing')
                assert play.call_count == 2 and g.audio.scene == 'choose'
                g.audio.update('playing')
                assert play.call_count == 3 and g.audio.scene == 'day'
                g.audio.update('paused', paused=True)
                g.audio.update('playing')
                assert play.call_count == 3, 'pause/resume must not restart the song'
                g.audio.update('playing', night=True)
                assert play.call_count == 4 and g.audio.scene == 'night'
            g.audio.set_volumes(.2, .65)
            assert abs(pygame.mixer.music.get_volume() - .2) < .01
            assert abs(g.audio.sounds['plant'].get_volume() - .65) < .01
            print('PASS: original OGGs decode, four scenes stream and loop, pause retains position and music/effects keep separate volumes')

            checked = 0
            for index, level in enumerate(C.LEVELS):
                for wave_index, wave in enumerate(level['waves']):
                    g.start_level(index, 'select')
                    g.state = 'playing'
                    g.wave_index = wave_index
                    g._load_wave(wave_index)
                    first = min(spawn[1] for spawn in wave)
                    g.wave_timer = first - 3.1
                    with patch.object(g.audio, 'play') as sound:
                        g._update_waves(.05)
                        assert not g.wave_announced and not g.zombies
                        g._update_waves(.06)
                        assert g.wave_warning_timer == 3 and g.wave_announced and not g.zombies
                        assert sound.call_count == 1 and sound.call_args.args[0] == 'wave'
                        g.draw()
                        before = g.wave_warning_timer
                        g.state = 'paused'
                        g.update(5)
                        assert g.wave_warning_timer == before and not g.zombies
                        g.state = 'playing'
                        g._update_waves(2.98)
                        assert not g.zombies and g.wave_warning_timer > 0
                        g._update_waves(.03)
                        assert g.zombies and g.wave_warning_timer == 0
                        g._update_waves(.1)
                        assert sound.call_count == 1, 'each wave warns only once'
                    checked += 1
            g.start_level(0, 'select')
            g.state = 'playing'
            g._update_waves(1000)
            assert g.wave_warning_timer == 3 and not g.zombies
            g._update_waves(3)
            assert g.zombies
            g.start_level(0, 'select')
            assert not g.wave_announced and g.wave_warning_timer == 0
            print(f'PASS: all {checked} waves across 14 levels warn before spawning, pause freezes warning, large dt cannot skip it and retries reset it')
    finally:
        save.SAVE_PATH = old
        pygame.quit()


if __name__ == '__main__':
    main()
