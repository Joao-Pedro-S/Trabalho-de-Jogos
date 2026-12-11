# Display
WIDTH, HEIGHT = 480, 270
FPS = 60

# Player
PLAYER_HP = 100
PLAYER_SPEED = 72
PLAYER_REGEN = 0.6            #HP por segundo
PLAYER_INVULN = 0.45

# Espada. Os golpes alternam
MELEE_TRIGGER = 32
MELEE_COOLDOWN = 0.60
SPIN_RADIUS, SPIN_DAMAGE = 32, 18
CLEAVE_RADIUS, CLEAVE_DAMAGE = 40, 30

# Arco
BOW_RANGE = 170
BOW_COOLDOWN = 0.85
ARROW_SPEED = 260
ARROW_DAMAGE = 18
ARROW_COUNT = 3               #flechas por tiro
ARROW_SPREAD = 11             #em graus
ARROW_PIERCE = 2

# Orcs
ORC_HP = 34
ORC_SPEED = (28, 42)
ORC_SPEED_GROWTH = 0.18
ORC_SPEED_BONUS_MAX = 0.70
ORC_HP_PER_MINUTE = 5
ORC_DAMAGE = 8
ORC_ATTACK_RANGE = 17
ORC_ATTACK_REACH = 23
ORC_ATTACK_COOLDOWN = 1.1

# Dificuldade
SPAWN_INTERVAL = (1.10, 0.35)  #(inicial, mínimo)
RAMP_SECONDS = 240             #tempo até a velocidade máxima de spawn
MAX_ORCS = 160

# Lama
MUD_SPEED = 0.55               #multiplicador da lama

# Pathfinding
PATH_CELLS_PER_FRAME = 2000

# Pedras
ROCK_ATTEMPTS = 60             #maior = mais
