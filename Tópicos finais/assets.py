from pathlib import Path

import pygame

ASSET_DIR = Path(__file__).resolve().parent / "assets"
FRAME = 100
ANCHOR = (50, 58)


class Animation:
    def __init__(self, filename, fps, loop=False):
        sheet = pygame.image.load(ASSET_DIR / filename).convert_alpha()
        self.right = [sheet.subsurface((i * FRAME, 0, FRAME, FRAME))
                      for i in range(sheet.get_width() // FRAME)]
        self.left = [pygame.transform.flip(f, True, False) for f in self.right]
        self.fps = fps
        self.loop = loop
        self.duration = len(self.right) / fps

    def index(self, t):
        i = int(t * self.fps)
        return i % len(self.right) if self.loop else min(i, len(self.right) - 1)

    def frame(self, t, facing):
        return (self.right if facing >= 0 else self.left)[self.index(t)]


def load_soldier():
    return {
        "idle": Animation("Soldier_Idle.png", 8, loop=True),
        "walk": Animation("Soldier_Walk.png", 12, loop=True),
        "spin": Animation("Soldier_Attack01.png", 15),
        "cleave": Animation("Soldier_Attack02.png", 14),
        "bow": Animation("Soldier_Attack03.png", 18),
        "hurt": Animation("Soldier_Hurt.png", 14),
        "death": Animation("Soldier_Death.png", 6),
    }


def load_orc():
    return {
        "idle": Animation("Orc_Idle.png", 8, loop=True),
        "walk": Animation("Orc_Walk.png", 10, loop=True),
        "attack1": Animation("Orc_Attack01.png", 10),
        "attack2": Animation("Orc_Attack02.png", 10),
        "hurt": Animation("Orc_Hurt.png", 16),
        "death": Animation("Orc_Death.png", 9),
    }


#fonte. Padrão era minúscula e horrível
DIGITS = ("111101101101111", "010110010010111", "111001111100111", "111001111001111",
          "101101111001001", "111100111001111", "111100111101111", "111001001001001",
          "111101111101111", "111101111001111")


def render_number(value, color=(255, 236, 170), outline=(30, 20, 28)):
    text = str(value)
    surface = pygame.Surface((len(text) * 4 + 1, 7), pygame.SRCALPHA)
    pixels = [(1 + n * 4 + i % 3, 1 + i // 3)
              for n, char in enumerate(text)
              for i, bit in enumerate(DIGITS[int(char)]) if bit == "1"]
    for x, y in pixels:
        surface.fill(outline, (x - 1, y - 1, 3, 3))
    for x, y in pixels:
        surface.fill(color, (x, y, 1, 1))
    return surface


def load_rocks():
    sheet = pygame.image.load(ASSET_DIR / "rocks.png").convert_alpha()
    tiles = [sheet.subsurface((0, i * 16, 16, 16)) for i in range(sheet.get_height() // 16)]
    return [tile.subsurface(tile.get_bounding_rect()) for tile in tiles]


def load_arrow():
    return pygame.image.load(ASSET_DIR / "Arrow0132x32.png").convert_alpha()
