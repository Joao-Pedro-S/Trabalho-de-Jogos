import math
import random

import pygame

import settings as S
from assets import ANCHOR


class Actor:
    def __init__(self, anims, x, y):
        self.anims = anims
        self.x, self.y = x, y
        self.facing = 1
        self.state = "idle"
        self.t = 0.0

    def set_state(self, state):
        self.state = state
        self.t = 0.0

    @property
    def done(self):
        return self.t >= self.anims[self.state].duration

    def pace(self, world):
        return S.MUD_SPEED if world.is_mud(self.x, self.y) else 1.0

    def shift(self, dx, dy, world):
        moved = False
        if dx and not world.blocked(self.x + dx, self.y):
            self.x += dx
            moved = True
        if dy and not world.blocked(self.x, self.y + dy):
            self.y += dy
            moved = True
        return moved

    def move(self, dx, dy, world):
        if self.shift(dx, dy, world) or (dx and dy):
            return
        step = abs(dx or dy)
        ahead_x, ahead_y = (math.copysign(3, dx), 0) if dx else (0, math.copysign(3, dy))
        for offset in (3, -3, 6, -6):
            side_x, side_y = (0, offset) if dx else (offset, 0)
            if not world.blocked(self.x + ahead_x + side_x, self.y + ahead_y + side_y):
                nudge = math.copysign(step, offset)
                self.shift(0 if dx else nudge, nudge if dx else 0, world)
                return

    def draw(self, screen, cam_x, cam_y):
        image = self.anims[self.state].frame(self.t, self.facing)
        screen.blit(image, (round(self.x) - cam_x - ANCHOR[0], round(self.y) - cam_y - ANCHOR[1]))


class Player(Actor):
    ATTACKS = ("spin", "cleave", "bow")

    def __init__(self, anims, x, y):
        super().__init__(anims, x, y)
        self.hp = S.PLAYER_HP
        self.invuln = 0.0
        self.melee_cd = 0.0
        self.bow_cd = 0.3
        self.next_melee = "spin"
        self.struck = False
        self.aim = (1.0, 0.0)

    @property
    def alive(self):
        return self.hp > 0

    def take_damage(self, amount):
        if not self.alive or self.invuln > 0:
            return False
        self.hp = max(0, self.hp - amount)
        self.invuln = S.PLAYER_INVULN
        if not self.alive:
            self.set_state("death")
        elif self.state not in self.ATTACKS:
            self.set_state("hurt")
        return True

    def update(self, dt, move, world, game):
        self.t += dt
        if not self.alive:
            return
        self.invuln = max(0.0, self.invuln - dt)
        self.melee_cd -= dt
        self.bow_cd -= dt
        self.hp = min(S.PLAYER_HP, self.hp + S.PLAYER_REGEN * dt)

        mx, my = move
        length = math.hypot(mx, my)
        if length:
            step = S.PLAYER_SPEED * self.pace(world) * dt
            self.move(mx / length * step, my / length * step, world)

        if self.state in self.ATTACKS:
            self._progress_attack(game)
        else:
            if mx:
                self.facing = 1 if mx > 0 else -1
            self._start_attack(game)

        if self.state in self.ATTACKS or (self.state == "hurt" and not self.done):
            return
        wanted = "walk" if length else "idle"
        if self.state != wanted:
            self.set_state(wanted)

    def _start_attack(self, game):
        target, dist = game.nearest_orc(self.x, self.y)
        if target is None:
            return
        dx, dy = target.x - self.x, target.y - self.y
        if dist <= S.MELEE_TRIGGER and self.melee_cd <= 0:
            attack = self.next_melee
            self.next_melee = "cleave" if attack == "spin" else "spin"
        elif dist <= S.BOW_RANGE and self.bow_cd <= 0:
            attack = "bow"
        else:
            return
        self.facing = 1 if dx >= 0 else -1
        self.aim = (dx / (dist or 1), dy / (dist or 1))
        self.struck = False
        self.set_state(attack)

    def _progress_attack(self, game):
        anim = self.anims[self.state]
        hit_frame = 7 if self.state == "bow" else 3
        if not self.struck and anim.index(self.t) >= hit_frame:
            self.struck = True
            if self.state == "bow":
                self._shoot(game)
            else:
                self._swing(game)
        if self.done:
            if self.state == "bow":
                self.bow_cd = S.BOW_COOLDOWN
            else:
                self.melee_cd = S.MELEE_COOLDOWN
            self.set_state("idle")

    def _swing(self, game):
        spin = self.state == "spin"
        radius = S.SPIN_RADIUS if spin else S.CLEAVE_RADIUS
        damage = S.SPIN_DAMAGE if spin else S.CLEAVE_DAMAGE
        for orc in game.orcs:
            dx, dy = orc.x - self.x, orc.y - self.y
            if not orc.alive or dx * dx + dy * dy > radius * radius:
                continue
            if not spin and dx * self.facing < -8:
                continue
            game.damage_orc(orc, damage, dx, dy, knockback=110)

    def _shoot(self, game):
        target, dist = game.nearest_orc(self.x, self.y)
        if target is not None and dist > 0:
            self.aim = ((target.x - self.x) / dist, (target.y - self.y) / dist)
            self.facing = 1 if self.aim[0] >= 0 else -1
        heading = math.atan2(self.aim[1], self.aim[0])
        for i in range(S.ARROW_COUNT):
            angle = heading + math.radians((i - (S.ARROW_COUNT - 1) / 2) * S.ARROW_SPREAD)
            game.arrows.append(Arrow(game.arrow_image, self.x, self.y - 7,
                                     math.cos(angle), math.sin(angle)))

    def draw(self, screen, cam_x, cam_y):
        if self.alive and self.invuln > 0 and self.state != "hurt" and int(self.invuln * 20) % 2:
            return
        super().draw(screen, cam_x, cam_y)


class Orc(Actor):
    def __init__(self, anims, x, y, hp, speed_scale=1.0):
        super().__init__(anims, x, y)
        self.hp = hp
        self.speed = random.uniform(*S.ORC_SPEED) * speed_scale
        self.cooldown = random.uniform(0.0, 0.5)
        self.struck = False
        self.knock_x = self.knock_y = 0.0
        self.sees_player = False
        self.look_timer = 0.0
        self.stranded = 0.0       #fora da tela sem caminho
        self.set_state("walk")
        self.t = random.random()

    @property
    def alive(self):
        return self.hp > 0

    @property
    def finished(self):
        return self.state == "death" and self.t > self.anims["death"].duration + 1.2

    def take_damage(self, amount, dx, dy, knockback):
        self.hp -= amount
        length = math.hypot(dx, dy) or 1
        self.knock_x = dx / length * knockback
        self.knock_y = dy / length * knockback
        if not self.alive:
            self.set_state("death")
        elif not self.state.startswith("attack"):
            self.set_state("hurt")

    def steer(self, dt, player, paths):
        dx, dy = player.x - self.x, player.y - self.y
        dist = math.hypot(dx, dy) or 1
        self.look_timer -= dt
        if self.look_timer <= 0:
            self.look_timer = random.uniform(0.15, 0.3)
            self.sees_player = dist < 420 and paths.clear_line(self.x, self.y, player.x, player.y)
        if not self.sees_player:
            way = paths.direction(self.x, self.y)
            if way:
                return way
        return dx / dist, dy / dist

    def update(self, dt, world, player, paths):
        self.t += dt
        self.cooldown -= dt

        if self.knock_x or self.knock_y:
            self.shift(self.knock_x * dt, self.knock_y * dt, world)
            decay = max(0.0, 1.0 - 10.0 * dt)
            self.knock_x *= decay
            self.knock_y *= decay
            if abs(self.knock_x) + abs(self.knock_y) < 2:
                self.knock_x = self.knock_y = 0.0

        if not self.alive:
            return

        dx, dy = player.x - self.x, player.y - self.y
        dist = math.hypot(dx, dy)

        if self.state.startswith("attack"):
            if not self.struck and self.anims[self.state].index(self.t) >= 3:
                self.struck = True
                if dist <= S.ORC_ATTACK_REACH:
                    player.take_damage(S.ORC_DAMAGE)
            if self.done:
                self.cooldown = S.ORC_ATTACK_COOLDOWN
                self.set_state("idle")
            return
        if self.state == "hurt" and not self.done:
            return

        if abs(dx) > 2:
            self.facing = 1 if dx > 0 else -1

        if not player.alive:
            wanted = "idle"
        elif dist <= S.ORC_ATTACK_RANGE:
            if self.cooldown <= 0:
                self.struck = False
                self.set_state(random.choice(("attack1", "attack2")))
                return
            wanted = "idle"
        else:
            wanted = "walk"
            way_x, way_y = self.steer(dt, player, paths)
            if abs(way_x) > 0.4:
                self.facing = 1 if way_x > 0 else -1
            step = self.speed * self.pace(world) * dt
            if not self.shift(way_x * step, way_y * step, world):
                self.look_timer = 0.0

        if self.state != wanted:
            self.set_state(wanted)


class Rock:

    def __init__(self, image, x, base):
        self.image = image
        self.x, self.base = x, base
        self.y = base - 4  # sort line: middle of the solid area

    def draw(self, screen, cam_x, cam_y):
        screen.blit(self.image, self.image.get_rect(midbottom=(self.x - cam_x, self.base - cam_y)))


class Arrow:
    def __init__(self, image, x, y, dx, dy):
        self.x, self.y = x, y
        self.vx, self.vy = dx * S.ARROW_SPEED, dy * S.ARROW_SPEED
        self.image = pygame.transform.rotate(image, -math.degrees(math.atan2(dy, dx)))
        self.life = 1.0
        self.pierce = S.ARROW_PIERCE
        self.hit = set()

    @property
    def alive(self):
        return self.life > 0 and self.pierce > 0

    def update(self, dt, game):
        self.life -= dt
        steps = max(1, int(S.ARROW_SPEED * dt / 5) + 1)
        for _ in range(steps):
            self.x += self.vx * dt / steps
            self.y += self.vy * dt / steps
            for orc in game.orcs:
                if not orc.alive or orc in self.hit:
                    continue
                dx, dy = orc.x - self.x, (orc.y - 7) - self.y
                if dx * dx + dy * dy < 81:
                    self.hit.add(orc)
                    game.damage_orc(orc, S.ARROW_DAMAGE, self.vx, self.vy, knockback=70)
                    self.pierce -= 1
                    if self.pierce <= 0:
                        return

    def draw(self, screen, cam_x, cam_y):
        screen.blit(self.image, self.image.get_rect(center=(round(self.x) - cam_x, round(self.y) - cam_y)))
