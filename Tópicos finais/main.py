"""Orc Survivors
créditos:
Sprites das pedras: https://goblin-mode-games.itch.io/16x16-rocks
Outros sprites: https://zerie.itch.io/tiny-rpg-character-asset-pack

python main.py            (mapa random)
python main.py --seed [seed]  (mapa repetível pra testes)
"""

import argparse
import math
import random
import sys

import pygame

import settings as S
from assets import load_arrow, load_orc, load_rocks, load_soldier, render_number
from entities import Orc, Player, Rock
from pathfinding import FlowField
from world import NAV, World


class Game:
    def __init__(self, screen, seed=None):
        self.screen = screen
        self.fixed_seed = seed
        self.soldier_anims = load_soldier()
        self.orc_anims = load_orc()
        self.arrow_image = load_arrow()
        self.rock_images = load_rocks()
        self.font = pygame.font.Font(None, 18)
        self.big_font = pygame.font.Font(None, 40)
        self.shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        self.shade.fill((10, 8, 14, 165))
        self.reset()

    def reset(self):
        seed = self.fixed_seed if self.fixed_seed is not None else random.randrange(1_000_000)
        self.world = World(seed)
        self.paths = FlowField(self.world)
        for start in self.world.land_candidates():
            if self.world.blocked(*start):
                continue
            self.paths.update(*start)
            if self.paths.reached > 4500:
                break
        self.player = Player(self.soldier_anims, *start)
        self.orcs = []
        self.arrows = []
        self.numbers = []  #dano: [x, y, age, surface]
        self.time = 0.0
        self.kills = 0
        self.spawn_timer = 0.8
        self.heading = (0, 0)  #direção
        self.paused = False

    def nearest_orc(self, x, y):
        best, best_d = None, float("inf")
        for orc in self.orcs:
            if orc.alive:
                d = (orc.x - x) ** 2 + (orc.y - y) ** 2
                if d < best_d:
                    best, best_d = orc, d
        return best, math.sqrt(best_d)

    def damage_orc(self, orc, amount, dx, dy, knockback):
        orc.take_damage(amount, dx, dy, knockback)
        if not orc.alive:
            self.kills += 1
        self.numbers.append([orc.x, orc.y - 20, 0.0, render_number(amount)])

    def spawn_point(self):
        radius = math.hypot(S.WIDTH, S.HEIGHT) / 2 + 24
        hx, hy = self.heading
        for _ in range(16):
            if (hx or hy) and random.random() < 0.45:
                angle = math.atan2(hy, hx) + random.uniform(-0.9, 0.9)
            else:
                angle = random.uniform(0, math.tau)
            x = self.player.x + math.cos(angle) * radius
            y = self.player.y + math.sin(angle) * radius
            if self.paths.reachable(x, y):
                return (x // NAV + 0.5) * NAV, (y // NAV + 0.5) * NAV  # cell centre
        return None

    def spawn(self, dt):
        self.spawn_timer -= dt
        if self.spawn_timer > 0:
            return
        ramp = min(1.0, self.time / S.RAMP_SECONDS)
        start, fastest = S.SPAWN_INTERVAL
        self.spawn_timer = start + (fastest - start) * ramp
        wave = 1 + int(self.time // 75)
        hp = S.ORC_HP + int(self.time // 60) * S.ORC_HP_PER_MINUTE
        speed = 1 + min(S.ORC_SPEED_BONUS_MAX, self.time / 60 * S.ORC_SPEED_GROWTH)
        for _ in range(wave):
            point = self.spawn_point()
            if point is None or len(self.orcs) >= S.MAX_ORCS:
                break
            self.orcs.append(Orc(self.orc_anims, *point, hp, speed))

    def separate_orcs(self):
        #cria volume ao invés de largar todos um em cima do outro
        size, min_dist = 12, 11.0
        grid = {}
        for orc in self.orcs:
            if not orc.alive:
                continue
            gx, gy = int(orc.x // size), int(orc.y // size)
            for nx in (gx - 1, gx, gx + 1):
                for ny in (gy - 1, gy, gy + 1):
                    for other in grid.get((nx, ny), ()):
                        dx, dy = orc.x - other.x, orc.y - other.y
                        d2 = dx * dx + dy * dy
                        if d2 < min_dist * min_dist:
                            d = math.sqrt(d2) or 0.01
                            push = (min_dist - d) * 0.25
                            px, py = (dx / d) * push if d2 else push, (dy / d) * push
                            orc.shift(px, py, self.world)
                            other.shift(-px, -py, self.world)
            grid.setdefault((gx, gy), []).append(orc)

        #afasta orcs de cima do player.
        p = self.player
        for orc in self.orcs:
            if orc.alive:
                dx, dy = orc.x - p.x, orc.y - p.y
                d = math.hypot(dx, dy)
                if 0 < d < 12:
                    orc.shift(dx / d * (12 - d), dy / d * (12 - d), self.world)

    def recycle(self, orc, dt):
        #respawn de orcs presos fora da tela
        off_screen = (abs(orc.x - self.player.x) > S.WIDTH / 2 + 20
                      or abs(orc.y - self.player.y) > S.HEIGHT / 2 + 30)
        if not off_screen or self.paths.direction(orc.x, orc.y):
            orc.stranded = 0.0
            return
        orc.stranded += dt
        if orc.stranded > 2.0:
            point = self.spawn_point()
            if point:
                orc.x, orc.y = point
                orc.stranded = 0.0

    def update(self, dt, move):
        if self.paused:
            return
        self.heading = move
        if self.player.alive:
            self.time += dt
            self.spawn(dt)
        self.player.update(dt, move, self.world, self)
        self.paths.update(self.player.x, self.player.y, S.PATH_CELLS_PER_FRAME)

        for orc in self.orcs:
            orc.update(dt, self.world, self.player, self.paths)
            if orc.alive:
                self.recycle(orc, dt)
        self.separate_orcs()

        for arrow in self.arrows:
            arrow.update(dt, self)
        self.arrows = [a for a in self.arrows if a.alive]
        self.orcs = [o for o in self.orcs if not o.finished]

        for n in self.numbers:
            n[1] -= 18 * dt
            n[2] += dt
        self.numbers = [n for n in self.numbers if n[2] < 0.55]

    #draw
    def draw(self):
        screen = self.screen
        cam_x = round(self.player.x) - S.WIDTH // 2
        cam_y = round(self.player.y) - S.HEIGHT // 2
        self.world.draw(screen, cam_x, cam_y)

        visible = [o for o in self.orcs
                   if -60 < o.x - cam_x < S.WIDTH + 60 and -60 < o.y - cam_y < S.HEIGHT + 60]
        for orc in visible:
            if not orc.alive:
                orc.draw(screen, cam_x, cam_y)
        standing = [o for o in visible if o.alive] + [self.player]
        standing += [Rock(self.rock_images[variant], x, base) for x, base, variant
                     in self.world.rocks_in_view(cam_x, cam_y, S.WIDTH, S.HEIGHT)]
        for thing in sorted(standing, key=lambda a: a.y):
            thing.draw(screen, cam_x, cam_y)
        for arrow in self.arrows:
            arrow.draw(screen, cam_x, cam_y)
        for x, y, _, surface in self.numbers:
            screen.blit(surface, surface.get_rect(center=(x - cam_x, y - cam_y)))

        self.draw_hud()

    def text(self, string, font, color, **anchor):
        shadow = font.render(string, False, (20, 16, 24))
        surface = font.render(string, False, color)
        rect = surface.get_rect(**anchor)
        self.screen.blit(shadow, rect.move(1, 1))
        self.screen.blit(surface, rect)

    def draw_hud(self):
        screen = self.screen
        ratio = self.player.hp / S.PLAYER_HP
        pygame.draw.rect(screen, (20, 16, 24), (6, 6, 104, 10))
        pygame.draw.rect(screen, (70, 34, 40), (8, 8, 100, 6))
        pygame.draw.rect(screen, (206, 60, 64), (8, 8, math.ceil(100 * ratio), 6))
        self.text(f"HP {math.ceil(self.player.hp)}", self.font, (240, 236, 230), topleft=(8, 19))

        clock = f"{int(self.time) // 60:02d}:{int(self.time) % 60:02d}"
        self.text(clock, self.big_font, (240, 236, 230), midtop=(S.WIDTH // 2, 5))
        self.text(f"Abates {self.kills}", self.font, (240, 236, 230), topright=(S.WIDTH - 8, 8))

        center = (S.WIDTH // 2, S.HEIGHT // 2)
        if self.time < 5 and self.player.alive and not self.paused:
            self.text("WASD / setas para se mover", self.font,
                      (240, 236, 230), midbottom=(center[0], S.HEIGHT - 10))

        if not self.player.alive and self.player.t > 1.2:
            screen.blit(self.shade, (0, 0))
            self.text("VOCÊ MORREU", self.big_font, (226, 84, 84), center=(center[0], center[1] - 26))
            self.text(f"Sobreviveu: {clock}  -  {self.kills} orcs abatidos", self.font,
                      (240, 236, 230), center=(center[0], center[1] + 4))
            self.text("R para reiniciar  -  Esc para sair", self.font,
                      (180, 176, 190), center=(center[0], center[1] + 24))
        elif self.paused:
            screen.blit(self.shade, (0, 0))
            self.text("PAUSADO", self.big_font, (240, 236, 230), center=(center[0], center[1] - 12))
            self.text("P / Esc para voltar  -  Q ou feche a janela para sair", self.font,
                      (180, 176, 190), center=(center[0], center[1] + 16))


def read_movement():
    keys = pygame.key.get_pressed()
    x = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
    y = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
    return x, y


def main():
    parser = argparse.ArgumentParser(description="Orc Survivors")
    parser.add_argument("--seed", type=int, help="map seed")
    args = parser.parse_args()
    if args.seed is not None and args.seed < 0:
        parser.error("--seed deve ser 0 ou maior")

    pygame.init()
    pygame.display.set_caption("Orc Survivors")
    screen = pygame.display.set_mode((S.WIDTH, S.HEIGHT), pygame.SCALED | pygame.RESIZABLE)
    clock = pygame.time.Clock()
    game = Game(screen, args.seed)

    running = True
    while running:
        dt = min(clock.tick(S.FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.WINDOWFOCUSLOST and game.player.alive:
                game.paused = True
            elif event.type == pygame.KEYDOWN:
                dead = not game.player.alive
                if event.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                elif dead and event.key == pygame.K_r:
                    game.reset()
                elif dead and event.key == pygame.K_ESCAPE:
                    running = False
                elif not dead and event.key in (pygame.K_p, pygame.K_ESCAPE):
                    game.paused = not game.paused
                elif game.paused and event.key == pygame.K_q:
                    running = False

        game.update(dt, read_movement())
        game.draw()
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
