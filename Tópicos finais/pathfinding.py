#Dijkstra

import math
from heapq import heappop, heappush

import settings as S
from world import NAV

RADIUS = 48
WALL = -1
UNSET = 1 << 30
STRAIGHT, DIAGONAL = 5, 7

INDEX_BITS = 14
INDEX_MASK = (1 << INDEX_BITS) - 1


class FlowField:
    def __init__(self, world):
        self.world = world
        self.stride = 2 * RADIUS + 3
        assert self.stride ** 2 <= INDEX_MASK
        s = self.stride
        self.straight = (-1, 1, -s, s)
        self.diagonal = ((-s - 1, -s, -1), (-s + 1, -s, 1), (s - 1, s, -1), (s + 1, s, 1))
        self.goal = None
        self.left = self.top = 0
        self.dist = []
        self.toward = []
        self.reached = 0
        self._search = None

    def update(self, x, y, budget=None):
        goal = (int(x // NAV), int(y // NAV))
        if budget is None:
            if goal != self.goal:
                self._search = None
                for _ in self._dijkstra(goal, None):
                    pass
            return
        if self._search is None:
            if goal == self.goal:
                return
            self._search = self._dijkstra(goal, budget)
        if next(self._search, "done") == "done":
            self._search = None

    def _dijkstra(self, goal, budget):
        s = self.stride
        left, top = goal[0] - RADIUS - 1, goal[1] - RADIUS - 1
        walkable, mud = self.world.nav_area(left + 1, top + 1, s - 2)

        slowdown = 1 + mud * (1 / S.MUD_SPEED - 1)
        straight_rows = (STRAIGHT * slowdown).round().astype(int).tolist()
        diagonal_rows = (DIAGONAL * slowdown).round().astype(int).tolist()

        dist = [WALL] * (s * s)
        toward = [0] * (s * s)
        straight = [0] * (s * s)
        diagonal = [0] * (s * s)
        for row, cells in enumerate(walkable.tolist(), start=1):
            span = slice(row * s + 1, row * s + s - 1)
            dist[span] = [UNSET if c else WALL for c in cells]
            straight[span] = straight_rows[row - 1]
            diagonal[span] = diagonal_rows[row - 1]

        #Começa da posição do jogador
        centre = (RADIUS + 1) * s + RADIUS + 1
        queue = []
        for ring in range(4):
            for dy in range(-ring, ring + 1):
                for dx in range(-ring, ring + 1):
                    i = centre + dy * s + dx
                    if dist[i] == UNSET:
                        dist[i] = ring * 2 * STRAIGHT
                        heappush(queue, (dist[i] << INDEX_BITS) | i)
            if queue:
                break

        reached = 0
        while queue:
            entry = heappop(queue)
            cost, i = entry >> INDEX_BITS, entry & INDEX_MASK
            if cost > dist[i]:
                continue

            for offset in self.straight:
                j = i + offset
                new = cost + straight[i] + straight[j]
                if new < dist[j]:
                    dist[j] = new
                    toward[j] = i
                    heappush(queue, (new << INDEX_BITS) | j)
            for offset, side_a, side_b in self.diagonal:
                j = i + offset
                new = cost + diagonal[i] + diagonal[j]
                if new < dist[j] and dist[i + side_a] != WALL and dist[i + side_b] != WALL:
                    dist[j] = new
                    toward[j] = i
                    heappush(queue, (new << INDEX_BITS) | j)

            reached += 1
            if budget and reached % budget == 0:
                yield

        self.dist, self.toward, self.reached = dist, toward, reached
        self.left, self.top, self.goal = left, top, goal

    def _index(self, x, y):
        cx = int(x // NAV) - self.left
        cy = int(y // NAV) - self.top
        if 0 < cx < self.stride - 1 and 0 < cy < self.stride - 1:
            return cy * self.stride + cx
        return None

    def reachable(self, x, y):
        i = self._index(x, y)
        return i is not None and 0 <= self.dist[i] < UNSET

    def direction(self, x, y):
        i = self._index(x, y)
        if i is None:
            return None
        target = self.toward[i]
        if not target and self.dist[i] == WALL:
            best = UNSET
            for offset in self.straight + tuple(d[0] for d in self.diagonal):
                if 0 <= self.dist[i + offset] < best:
                    best, target = self.dist[i + offset], i + offset
        if not target:
            return None
        row, col = divmod(target, self.stride)
        dx = (self.left + col + 0.5) * NAV - x
        dy = (self.top + row + 0.5) * NAV - y
        length = math.hypot(dx, dy)
        return (dx / length, dy / length) if length else None

    def clear_line(self, x0, y0, x1, y1):
        #checa pedras/lama
        dx, dy = x1 - x0, y1 - y0
        steps = int(math.hypot(dx, dy) / 3) + 1
        blocked, mud = self.world.blocked, self.world.is_mud
        for i in range(1, steps + 1):
            x, y = x0 + dx * i / steps, y0 + dy * i / steps
            if blocked(x, y) or mud(x, y):
                return False
        return True
