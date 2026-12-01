"""Independent background music and short gameplay sounds."""
from pathlib import Path

import pygame


class Audio:
    def __init__(self):
        self.directory = Path(__file__).parent / 'assets' / 'audio'
        self.effects = {}
        self.last_played = {}
        self.scene = None
        self.paused = False
        self.enabled = pygame.mixer.get_init() is not None
        if not self.enabled:
            return
        pygame.mixer.set_num_channels(12)
        pygame.mixer.music.set_volume(.32)
        for path in self.directory.glob('sfx_*.wav'):
            try:
                sound = pygame.mixer.Sound(str(path))
            except (pygame.error, OSError):
                continue
            sound.set_volume(.42)
            self.effects[path.stem.removeprefix('sfx_')] = sound

    def play(self, effect, spacing_ms=0):
        sound = self.effects.get(effect)
        if sound is None:
            return
        now = pygame.time.get_ticks()
        if now - self.last_played.get(effect, -spacing_ms) >= spacing_ms:
            sound.play()
            self.last_played[effect] = now

    def update(self, state, theme, overlay_open):
        if not self.enabled:
            return
        battle = state in ('playing', 'paused')
        scene = f'theme_{theme}' if battle else ('silence' if state in ('won', 'lost', 'levelclear') else 'menu')
        paused = battle and (state == 'paused' or overlay_open)
        if scene != self.scene:
            self.scene = scene
            self.paused = False
            pygame.mixer.music.stop()
            if scene != 'silence':
                try:
                    pygame.mixer.music.load(str(self.directory / f'music_{scene}.mp3'))
                    pygame.mixer.music.play(-1)
                except (pygame.error, OSError):
                    pass
        if paused != self.paused:
            self.paused = paused
            if paused:
                pygame.mixer.music.pause()
                pygame.mixer.stop()
            else:
                pygame.mixer.music.unpause()
