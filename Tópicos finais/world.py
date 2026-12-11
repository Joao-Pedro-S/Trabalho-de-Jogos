#Geração de mundo usando Perlin Noise

import numpy as np
import pygame

import settings as S

CHUNK = 256
CELL = 2
CELLS = CHUNK // CELL
MAX_CACHED = 80
NAV = 8

ROCK_HALF_WIDTHS = (6, 7, 7, 7)
ROCK_DEPTH = 8

DEEP, WATER, FOAM, SAND, GRASS, FOREST, MUD, STONE = range(8)
PALETTE = np.array([
    (38, 66, 104),    #agua funda
    (52, 92, 128),    #agua
    (112, 156, 170),  #costa
    (170, 152, 108),  #areia
    (92, 124, 76),    #grama
    (68, 100, 70),    #grama 2
    (124, 104, 76),   #lama
    (112, 112, 112),  #pedra
], dtype=np.int16)


class Perlin:
    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        perm = rng.permutation(256)
        self.perm = np.concatenate([perm, perm])
        angles = rng.uniform(0, 2 * np.pi, 256)
        self.gx, self.gy = np.cos(angles), np.sin(angles)

    def noise(self, x, y):
        x0, y0 = np.floor(x), np.floor(y)
        xf, yf = x - x0, y - y0
        xi = x0.astype(np.int64) & 255
        yi = y0.astype(np.int64) & 255

        def corner(ox, oy):
            h = self.perm[self.perm[xi + ox] + yi + oy]
            return self.gx[h] * (xf - ox) + self.gy[h] * (yf - oy)

        u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
        v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
        top = corner(0, 0) + u * (corner(1, 0) - corner(0, 0))
        bottom = corner(0, 1) + u * (corner(1, 1) - corner(0, 1))
        return top + v * (bottom - top)

    def fbm(self, x, y, octaves):
        total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
        for i in range(octaves):
            total = total + amp * self.noise(x * freq + i * 17.3, y * freq + i * 31.7)
            norm += amp
            amp *= 0.5
            freq *= 2.0
        return total / norm


class Chunk:
    def __init__(self, surface, terrain, rocks):
        self.surface = surface
        self.rocks = rocks
        solid = terrain <= FOAM
        for x, base, variant in rocks:
            half = ROCK_HALF_WIDTHS[variant]
            lx, ly = x % CHUNK, base % CHUNK
            solid[(ly - ROCK_DEPTH) // CELL:ly // CELL, (lx - half) // CELL:(lx + half) // CELL] = True
        self.solid = solid.tobytes()
        side, per = CHUNK // NAV, NAV // CELL
        self.walkable = ~solid.reshape(side, per, side, per).any(axis=(1, 3))
        mud = terrain == MUD
        self.mud = mud.tobytes()
        self.mud_share = mud.reshape(side, per, side, per).mean(axis=(1, 3))  # 0..1


class World:
    def __init__(self, seed):
        self.seed = seed
        self.elevation = Perlin(seed)
        self.moisture = Perlin(seed + 1)
        self.chunks = {}

    #geração
    def _classify(self, px, py):
        e = self.elevation.fbm(px / 260.0, py / 260.0, 4)
        m = self.moisture.fbm(px / 190.0, py / 190.0, 3)
        t = np.full(e.shape, GRASS, dtype=np.uint8)
        t[m > 0.07] = FOREST
        t[m < -0.16] = MUD
        t[e > 0.25] = STONE
        t[e < -0.13] = SAND
        t[e < -0.17] = FOAM
        t[e < -0.185] = WATER
        t[e < -0.30] = DEEP
        return t

    def _generate(self, cx, cy):
        rng = np.random.default_rng([self.seed, cx & 0xFFFFFFFF, cy & 0xFFFFFFFF])
        offs = np.arange(CELLS) * CELL + CELL / 2
        px, py = np.meshgrid(cx * CHUNK + offs, cy * CHUNK + offs)
        terrain = self._classify(px, py)
        rgb = PALETTE[terrain].repeat(CELL, axis=0).repeat(CELL, axis=1)
        grain = rng.choice(np.array([-7, 0, 0, 0, 0, 6], dtype=np.int16), (CHUNK, CHUNK))
        rgb = np.clip(rgb + grain[..., None], 0, 255).astype(np.uint8)

        surface = pygame.surfarray.make_surface(rgb.swapaxes(0, 1)).convert()
        return Chunk(surface, terrain, self._place_rocks(cx, cy, terrain, rng))

    def _place_rocks(self, cx, cy, terrain, rng):
        placed = []
        for _ in range(S.ROCK_ATTEMPTS):
            x = int(rng.integers(8, (CHUNK - 16) // 2 + 1)) * 2
            y = int(rng.integers(8, (CHUNK - 8) // 2 + 1)) * 2
            ground = terrain[(y - 16) // CELL:y // CELL, (x - 8) // CELL:(x + 8) // CELL]
            if not (ground == STONE).all():
                continue
            if any(abs(x - px) < 30 and abs(y - py) < 24 for px, py in placed):
                continue
            placed.append((x, y))
        return [(cx * CHUNK + x, cy * CHUNK + y, int(rng.integers(len(ROCK_HALF_WIDTHS))))
                for x, y in placed]

    def chunk(self, cx, cy):
        c = self.chunks.get((cx, cy))
        if c is None:
            c = self.chunks[(cx, cy)] = self._generate(cx, cy)
        return c

    def is_solid(self, x, y):
        ix, iy = int(x // 1), int(y // 1)
        c = self.chunk(ix // CHUNK, iy // CHUNK)
        return c.solid[(iy % CHUNK) // CELL * CELLS + (ix % CHUNK) // CELL]

    def is_mud(self, x, y):
        ix, iy = int(x // 1), int(y // 1)
        c = self.chunk(ix // CHUNK, iy // CHUNK)
        return c.mud[(iy % CHUNK) // CELL * CELLS + (ix % CHUNK) // CELL]

    def blocked(self, x, y):
        x0, x1 = int((x - 3.5) // CELL), int((x + 3.5) // CELL)
        y0, y1 = int((y - 2) // CELL), int((y + 1.5) // CELL)
        cx, cy = x0 // CELLS, y0 // CELLS
        if x1 // CELLS == cx and y1 // CELLS == cy:  # fast path: one chunk
            solid = self.chunk(cx, cy).solid
            left, right = x0 - cx * CELLS, x1 - cx * CELLS + 1
            for row in range((y0 - cy * CELLS) * CELLS, (y1 - cy * CELLS) * CELLS + 1, CELLS):
                if solid.find(1, row + left, row + right) >= 0:
                    return True
            return False
        return any(self.is_solid(tx * CELL, ty * CELL)
                   for ty in range(y0, y1 + 1) for tx in range(x0, x1 + 1))

    def nav_area(self, left, top, size):
        side = CHUNK // NAV
        walkable = np.empty((size, size), dtype=bool)
        mud = np.empty((size, size))
        for cy in range(top // side, (top + size - 1) // side + 1):
            for cx in range(left // side, (left + size - 1) // side + 1):
                x0, y0 = max(left, cx * side), max(top, cy * side)
                x1, y1 = min(left + size, (cx + 1) * side), min(top + size, (cy + 1) * side)
                chunk = self.chunk(cx, cy)
                into = (slice(y0 - top, y1 - top), slice(x0 - left, x1 - left))
                part = (slice(y0 - cy * side, y1 - cy * side), slice(x0 - cx * side, x1 - cx * side))
                walkable[into] = chunk.walkable[part]
                mud[into] = chunk.mud_share[part]
        return walkable, mud

    def land_candidates(self):
        for radius in range(0, 4000, 24):
            for angle in np.linspace(0, 2 * np.pi, 16, endpoint=False):
                x, y = radius * np.cos(angle), radius * np.sin(angle)
                pts_x = x + np.array([0, -40, 40, 0, 0])
                pts_y = y + np.array([0, 0, 0, -40, 40])
                if (self._classify(pts_x, pts_y) > FOAM).all():
                    yield float(x), float(y)

    #draw
    def rocks_in_view(self, cam_x, cam_y, width, height):
        for cy in range(cam_y // CHUNK, (cam_y + height + 16) // CHUNK + 1):
            for cx in range((cam_x - 8) // CHUNK, (cam_x + width + 8) // CHUNK + 1):
                for rock in self.chunk(cx, cy).rocks:
                    x, base, _ = rock
                    if -8 < x - cam_x < width + 8 and 0 < base - cam_y < height + 16:
                        yield rock

    def draw(self, screen, cam_x, cam_y):
        w, h = screen.get_size()
        for cy in range(cam_y // CHUNK, (cam_y + h) // CHUNK + 1):
            for cx in range(cam_x // CHUNK, (cam_x + w) // CHUNK + 1):
                screen.blit(self.chunk(cx, cy).surface, (cx * CHUNK - cam_x, cy * CHUNK - cam_y))
        self._prefetch(cam_x + w // 2, cam_y + h // 2)

    def _prefetch(self, x, y):
        #1 chunk por vez
        ccx, ccy = x // CHUNK, y // CHUNK
        for dy in (0, -1, 1, -2, 2):
            for dx in (0, -1, 1, -2, 2):
                if (ccx + dx, ccy + dy) not in self.chunks:
                    self.chunk(ccx + dx, ccy + dy)
                    return
        if len(self.chunks) > MAX_CACHED:
            far = max(self.chunks, key=lambda k: abs(k[0] - ccx) + abs(k[1] - ccy))
            del self.chunks[far]
