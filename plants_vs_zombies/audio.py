"""Stream original game music; retain independently mixed synthesized effects."""
from pathlib import Path
import pygame


class Audio:
    def __init__(self, music=.35, effects=.7):
        self.music_volume = self._volume(music, .35)
        self.effects_volume = self._volume(effects, .7)
        self.ready = False
        self.sounds = {}
        self.music_tracks = {}
        self.cooldowns = {}
        self.scene = None
        self.paused = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.set_num_channels(16)
            root = Path(__file__).parent / 'assets' / 'audio'
            self.music_tracks = {path.stem.removeprefix('music_'): path for path in root.glob('music_*.ogg')}
            for path in root.glob('*.wav'):
                if path.stem.startswith('music_'):
                    continue
                self.sounds[path.stem] = pygame.mixer.Sound(str(path))
            self.ready = True
            self.set_volumes(self.music_volume, self.effects_volume)
        except (pygame.error, OSError):
            self.ready = False

    @staticmethod
    def _volume(value, fallback):
        try:
            return min(1., max(0., float(value)))
        except (ValueError, TypeError):
            return fallback

    def set_volumes(self, music, effects):
        self.music_volume = self._volume(music, self.music_volume)
        self.effects_volume = self._volume(effects, self.effects_volume)
        if self.ready:
            pygame.mixer.music.set_volume(self.music_volume)
            for name, sound in self.sounds.items():
                sound.set_volume(self.effects_volume)

    def play(self, name, interval=.06):
        if not self.ready or not self.effects_volume:
            return
        now = pygame.time.get_ticks() / 1000
        if now < self.cooldowns.get(name, 0):
            return
        self.cooldowns[name] = now + interval
        sound = self.sounds.get(name)
        if sound:
            sound.play()

    def update(self, state, night=False, paused=False):
        if not self.ready:
            return
        scene = ('night' if night else 'day') if state in ('playing', 'paused') else ('choose' if state == 'choosing' else 'garden')
        if scene != self.scene:
            self.scene = scene
            self.paused = None
            pygame.mixer.music.stop()
            path = self.music_tracks.get(scene)
            if path:
                pygame.mixer.music.load(str(path))
                pygame.mixer.music.set_volume(self.music_volume)
                pygame.mixer.music.play(loops=-1)
        if paused != self.paused:
            self.paused = paused
            if paused:
                pygame.mixer.pause()
                pygame.mixer.music.pause()
            else:
                pygame.mixer.unpause()
                pygame.mixer.music.unpause()
