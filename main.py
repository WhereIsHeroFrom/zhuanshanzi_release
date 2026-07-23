import pygame
import random
import math
import os
from data import obstacle_grid_list
from level_config import LEVEL_CONFIG

pygame.init()
pygame.mixer.init()
screen = pygame.display.set_mode((1280, 720))
win_w, win_h = screen.get_size()
size = 100
current_level = 2
game_won = False
game_over = False
lives = 5
invincible_active = False
invincible_remaining = 0
popup_font = pygame.font.Font(None, 80)
button_font = pygame.font.Font(None, 50)

hit_monster_snd = pygame.mixer.Sound("./snd/hit_monster.mp3")
hit_player_snd = pygame.mixer.Sound("./snd/hit_player.mp3")
hp_recover_snd = pygame.mixer.Sound("./snd/hp_recover.mp3")
step_snd = pygame.mixer.Sound("./snd/step.mp3")
wudi_snd = pygame.mixer.Sound("./snd/wudi.mp3")

sheet = pygame.image.load("zgl.png").convert_alpha()
frame_width = sheet.get_width() // 3
frame_height = sheet.get_height() // 4
frames = []
for dir_row in range(4):
    dir_frames = []
    for frame_col in range(3):
        rect = pygame.Rect(frame_col * frame_width, dir_row * frame_height, frame_width, frame_height)
        frame_img = sheet.subsurface(rect).copy()
        frame_img = pygame.transform.scale(frame_img, (size, size))
        dir_frames.append(frame_img)
    frames.append(dir_frames)

tile_size = 32
tile_sheet = pygame.image.load("tile1.png").convert_alpha()
cfg = LEVEL_CONFIG[current_level]
grass_pos = cfg["grass_pos"]
grass_tile = tile_sheet.subsurface(pygame.Rect(grass_pos[0], grass_pos[1], 32, 32)).copy()

obs_pos = cfg["obstacle_pos"]
obs_w, obs_h = cfg["obstacle_size"]
obs_origin_img = tile_sheet.subsurface(pygame.Rect(obs_pos[0], obs_pos[1], obs_w, obs_h)).copy()

obstacles = []
for gx, gy, gw, gh in obstacle_grid_list:
    px = gx * tile_size
    py = gy * tile_size
    rect = pygame.Rect(px, py, obs_w, obs_h)
    obstacles.append({"img": obs_origin_img, "rect": rect})

monster_size = 100
monster_sheet = pygame.image.load(cfg["monster_sheet"]).convert_alpha()
monster_frame_w = monster_sheet.get_width() // 4
monster_frame_h = monster_sheet.get_height() // 4
monster_frames = []
for dir_row in range(4):
    dir_frames = []
    for frame_col in range(4):
        rect = pygame.Rect(frame_col * monster_frame_w, dir_row * monster_frame_h, monster_frame_w, monster_frame_h)
        frame_img = monster_sheet.subsurface(rect).copy()
        frame_img = pygame.transform.scale(frame_img, (monster_size, monster_size))
        dir_frames.append(frame_img)
    monster_frames.append(dir_frames)

monster_speed = 2.5
ATTACK_STOP_DIST = size * 0.8
ATTACK_LUNGE_RANGE = 25
ATTACK_TIMER_MAX = 25
MONSTER_COLLIDE_SCALE = 0.35
MONSTER_COLLIDE_RADIUS = monster_size * MONSTER_COLLIDE_SCALE
PLAYER_OBSTACLE_SCALE = 0.6
PLAYER_MONSTER_SCALE = 0.35
PLAYER_MONSTER_RADIUS = size * PLAYER_MONSTER_SCALE
DAMAGE_CD = 300
DAMAGE_SHAKE_AMT = 5
DEATH_SHAKE_AMT = 12
PLAYER_HURT_CD = 400
SPAWN_RADIUS = 600
SPAWN_INTERVAL = 600

kill_count = 0
current_progress = 0.0
progress_smooth_factor = 0.08
target_kill = cfg["target_kill"]

aim_back_origin = pygame.image.load("aimback.png").convert_alpha()
aim_scale = win_w * 0.95 / aim_back_origin.get_width()
aim_back_img = pygame.transform.scale(aim_back_origin, (int(aim_back_origin.get_width() * aim_scale), int(aim_back_origin.get_height() * aim_scale)))
aim_back_rect = aim_back_img.get_rect(midbottom=(win_w//2, win_h - 10))
aim_src_progress = pygame.Rect(619, 340, 4821, 98)
aim_progress_x = aim_back_rect.x + aim_src_progress.x * aim_scale
aim_progress_y = aim_back_rect.y + aim_src_progress.y * aim_scale
aim_progress_w = aim_src_progress.w * aim_scale
aim_progress_h = aim_src_progress.h * aim_scale
soul_target_x = aim_back_rect.x + 340 * aim_scale
soul_target_y = aim_back_rect.y + 398 * aim_scale

item_sheet = pygame.image.load("item.png").convert_alpha()
ITEM_CONFIG = {
    "health": {"x": 164, "y": 0, "w": 82, "h": 82, "bounce_amp": 8, "bounce_speed": 3},
    "fan": {"x": 0, "y": 82, "w": 82, "h": 82, "bounce_amp": 10, "bounce_speed": 2.5},
    "lives": {"x": 0, "y": 0, "w": 82, "h": 82, "bounce_amp": 8, "bounce_speed": 3},
    "invincible": {"x": 246, "y": 0, "w": 82, "h": 82, "bounce_amp": 8, "bounce_speed": 3}
}
item_imgs = {}
ITEM_SIZE = 82
ITEM_HALF = ITEM_SIZE / 2
for key, cfg_item in ITEM_CONFIG.items():
    rect = pygame.Rect(cfg_item["x"], cfg_item["y"], cfg_item["w"], cfg_item["h"])
    img = item_sheet.subsurface(rect).copy()
    img = pygame.transform.scale(img, (ITEM_SIZE, ITEM_SIZE))
    item_imgs[key] = img

def init_game():
    fan_count = LEVEL_CONFIG[current_level]["start_fans"]
    fans = []
    step = 360 / fan_count
    for i in range(fan_count):
        fans.append({"angle": i * step})
    return {
        "hp":200,"max_hp":200,"atk":120,"def":40,"hit":95,"dodge":5,"crit":30,"crit_def":10,
        "display_hp":200,"last_hurt":0,"fixed_line_x":0,"damage_bar_end":0
    },[],580,400,[], fans

player_attr,monsters,player_world_x,player_world_y,drop_items, fans = init_game()

speed = 5
step_timer = 0
step_cd = 15
running = True
current_dir = 0
frame_idx = 0
anim_timer = 0
anim_speed = 8
clock = pygame.time.Clock()
last_spawn_time = 0

cam_x = 0
cam_y = 0

fan_origin_img = pygame.image.load("sz.png").convert_alpha()
fan_scale = 0.2
fan_w = int(fan_origin_img.get_width() * fan_scale)
fan_h = int(fan_origin_img.get_height() * fan_scale)
fan_origin_img = pygame.transform.scale(fan_origin_img, (fan_w, fan_h))

fan_orbit_radius = 90
fan_orbit_speed = 5
fan_self_rotate_speed = 4.5
FAN_COLLIDE_RADIUS = 35

shake_amt = 0
shake_decay = 0.7
hit_stop = 0
particles = []
soul_particles = []

def calc_damage(attacker,defender):
    hit_chance=attacker["hit"]-defender["dodge"]
    hit_chance=max(5,min(95,hit_chance))
    if random.randint(1,100)>hit_chance:
        return 0,False
    crit_chance=attacker["crit"]-defender["crit_def"]
    crit_chance=max(0,crit_chance)
    is_crit=False
    mul=1.0
    if random.randint(1,100)<=crit_chance:
        is_crit=True
        mul=1.5
    raw=attacker["atk"]*mul
    dmg=raw-defender["def"]
    final=max(1,int(dmg))
    return final,is_crit

def spawn_explode(x,y):
    for _ in range(12):
        ang=random.random()*math.pi*2
        spd=random.uniform(3,7)
        particles.append({
            "x":x,"y":y,
            "vx":math.cos(ang)*spd,
            "vy":math.sin(ang)*spd,
            "life":25,
            "size":random.randint(3,7),
            "col":(255,130,30)
        })

def resolve_monster_collision(m1, m2):
    dx = m2["x"] - m1["x"]
    dy = m2["y"] - m1["y"]
    dist = math.hypot(dx, dy)
    min_dist = MONSTER_COLLIDE_RADIUS * 2
    if dist < min_dist and dist > 0.01:
        overlap = min_dist - dist
        nx = dx / dist
        ny = dy / dist
        m1["x"] -= nx * overlap * 0.5
        m1["y"] -= ny * overlap * 0.5
        m2["x"] += nx * overlap * 0.5
        m2["y"] += ny * overlap * 0.5

def push_monster_away_from_player(monster):
    if not monster["alive"]:
        return
    mx = monster["x"]
    my = monster["y"]
    dx = mx - player_world_x
    dy = my - player_world_y
    dist = math.hypot(dx, dy)
    total_r = PLAYER_MONSTER_RADIUS + MONSTER_COLLIDE_RADIUS
    if dist < total_r and dist > 0.01:
        overlap = total_r - dist
        nx = dx / dist
        ny = dy / dist
        monster["x"] += nx * overlap
        monster["y"] += ny * overlap

def monster_fly_to_player(monster):
    if not monster["alive"]:
        return
    dx = player_world_x - monster["x"]
    dy = player_world_y - monster["y"]
    dist = math.hypot(dx, dy)

    if abs(dx) > abs(dy):
        monster["dir"] = 2 if dx > 0 else 1
    else:
        monster["dir"] = 0 if dy > 0 else 3

    if dist <= ATTACK_STOP_DIST and dist > 0.1:
        monster["attack_timer"] += 1
        t = monster["attack_timer"]
        cycle = ATTACK_TIMER_MAX
        half_cycle = cycle / 2

        if t <= half_cycle:
            ratio = t / half_cycle
            off = ATTACK_LUNGE_RANGE * ratio
        else:
            ratio = (cycle - t) / half_cycle
            off = ATTACK_LUNGE_RANGE * ratio

        nx = dx / dist
        ny = dy / dist
        monster["attack_offset_x"] = nx * off
        monster["attack_offset_y"] = ny * off

        if monster["attack_timer"] >= cycle:
            monster["attack_timer"] = 0
        return

    monster["attack_offset_x"] = 0
    monster["attack_offset_y"] = 0
    monster["attack_timer"] = 0

    if dist < 1:
        return
    move_x = (dx / dist) * monster_speed
    move_y = (dy / dist) * monster_speed
    monster["x"] += move_x
    monster["y"] += move_y

def check_player_monster_collision(px, py, monster):
    if not monster["alive"]:
        return False
    dx = monster["x"] - px
    dy = monster["y"] - py
    dist = math.hypot(dx, dy)
    total_radius = PLAYER_MONSTER_RADIUS + MONSTER_COLLIDE_RADIUS
    return dist < total_radius

def fan_kill_monster(fan_x, fan_y, monster, cur_ms):
    if not monster["alive"]:
        return False

    mx = monster["x"] + monster["attack_offset_x"] + monster_size / 2
    my = monster["y"] + monster["attack_offset_y"] + monster_size / 2
    dist = math.hypot(fan_x - mx, fan_y - my)

    if dist < FAN_COLLIDE_RADIUS + MONSTER_COLLIDE_RADIUS:
        if cur_ms - monster["last_hurt_time"] < DAMAGE_CD:
            return False

        dmg, is_crit = calc_damage(player_attr, monster["attr"])

        if dmg > 0:
            hit_monster_snd.play()
            monster["attr"]["hp"] -= dmg
            monster["last_hurt_time"] = cur_ms

            global shake_amt, hit_stop
            shake_amt = DAMAGE_SHAKE_AMT
            hit_stop = 2

            monster["flash_timer"] = 6
            monster["flash_frame"] = monster["frame_idx"]
            monster["flash_dir"] = monster["dir"]

            for _ in range(6):
                ang = random.random() * math.pi * 2
                spd = random.uniform(2, 5)
                particles.append({
                    "x": mx,
                    "y": my,
                    "vx": math.cos(ang) * spd,
                    "vy": math.sin(ang) * spd,
                    "life": 18,
                    "size": random.randint(2, 5),
                    "col": (255, 80, 80)
                })

        if monster["attr"]["hp"] <= 0:
            dx = mx - fan_x
            dy = my - fan_y
            d = math.hypot(dx, dy)

            if d < 0.01:
                dx = random.uniform(-1, 1)
                dy = random.uniform(-1, 1)
                d = math.hypot(dx, dy)

            speed_out = 9
            monster["death_vx"] = (dx / d) * speed_out
            monster["death_vy"] = (dy / d) * speed_out
            monster["alive"] = False
            monster["death_alpha"] = 255
            monster["death_anim_time"] = 0
            monster["flash_timer"] = 6
            monster["flash_frame"] = monster["frame_idx"]
            monster["flash_dir"] = monster["dir"]

            shake_amt = DEATH_SHAKE_AMT
            hit_stop = 5

            spawn_explode(mx, my)
            global kill_count
            kill_count += 1
            soul_particles.append({
                "x": mx,
                "y": my,
                "tx": soul_target_x,
                "ty": soul_target_y,
                "alpha": 255,
                "size": random.randint(4,8),
                "speed": random.uniform(6,10)
            })

            random_drop = random.random()
            drop_type = None
            if random_drop < 0.03:
                drop_type = "invincible"
            elif random_drop < 0.08:
                drop_type = "lives"
            elif random_drop < 0.13:
                drop_type = "fan"
            elif random_drop < 0.33:
                drop_type = "health"
            if drop_type:
                drop_items.append({
                    "type": drop_type,
                    "x": mx - ITEM_HALF,
                    "y": my - ITEM_HALF,
                    "target_y": my + 20,
                    "fall_speed": 0,
                    "falling": True,
                    "timer": 0,
                    "bounce_offset": 0
                })

        return True

    return False

def update_death_animation(monster):
    if monster["alive"]:
        return
    monster["death_anim_time"] += 1
    monster["x"] += monster["death_vx"]
    monster["y"] += monster["death_vy"]
    fade_speed = 4
    monster["death_alpha"] = max(0, monster["death_alpha"] - fade_speed)

def get_hp_color(hp_ratio):
    if hp_ratio >= 0.5:
        t = (hp_ratio - 0.5) / 0.5
        r = int(255 * (1 - t))
        g = 255
    else:
        t = hp_ratio / 0.5
        r = 255
        g = int(255 * t)
    r = max(40, min(200, r))
    g = max(40, min(200, g))
    return (r, g, 0)

def pick_up_item(item):
    global invincible_active, invincible_remaining
    if item["type"] == "health":
        hp_recover_snd.play()
        heal = int(player_attr["max_hp"] * 0.2)
        player_attr["hp"] = min(player_attr["max_hp"], player_attr["hp"] + heal)
    elif item["type"] == "fan":
        total = len(fans) + 1
        step = 360 / total
        for i in range(total):
            new_angle = i * step
            if i < len(fans):
                fans[i]["angle"] = new_angle
            else:
                fans.append({"angle": new_angle})
    elif item["type"] == "lives":
        global lives
        lives += 1
    elif item["type"] == "invincible":
        wudi_snd.play()
        invincible_active = True
        invincible_remaining = 10000

def check_item_pickup():
    px = player_world_x + size // 2
    py = player_world_y + size // 2
    r = 50
    for item in drop_items[:]:
        ix = item["x"] + ITEM_HALF
        iy = item["y"] + ITEM_HALF
        dx = px - ix
        dy = py - iy
        if math.hypot(dx, dy) < r:
            pick_up_item(item)
            drop_items.remove(item)

def load_level_resources():
    global grass_tile, obs_origin_img, monster_sheet, monster_frames, target_kill, obstacles
    cfg = LEVEL_CONFIG[current_level]
    grass_tile = tile_sheet.subsurface(pygame.Rect(cfg["grass_pos"][0], cfg["grass_pos"][1], 32, 32)).copy()
    obs_origin_img = tile_sheet.subsurface(pygame.Rect(cfg["obstacle_pos"][0], cfg["obstacle_pos"][1], cfg["obstacle_size"][0], cfg["obstacle_size"][1])).copy()
    obstacles = []
    for gx, gy, gw, gh in obstacle_grid_list:
        px = gx * tile_size
        py = gy * tile_size
        rect = pygame.Rect(px, py, cfg["obstacle_size"][0], cfg["obstacle_size"][1])
        obstacles.append({"img": obs_origin_img, "rect": rect})
    monster_sheet = pygame.image.load(cfg["monster_sheet"]).convert_alpha()
    mfw = monster_sheet.get_width() // 4
    mfh = monster_sheet.get_height() // 4
    monster_frames.clear()
    for dr in range(4):
        df = []
        for fc in range(4):
            r = pygame.Rect(fc * mfw, dr * mfh, mfw, mfh)
            fi = monster_sheet.subsurface(r).copy()
            fi = pygame.transform.scale(fi, (monster_size, monster_size))
            df.append(fi)
        monster_frames.append(df)
    target_kill = cfg["target_kill"]

def draw_win_popup():
    overlay = pygame.Surface((win_w, win_h), pygame.SRCALPHA)
    overlay.fill((0,0,0,180))
    screen.blit(overlay, (0,0))
    
    popup_rect = pygame.Rect(win_w//2 - 240, win_h//2 - 180, 480, 360)
    pygame.draw.rect(screen, (40,40,40), popup_rect, border_radius=30)
    pygame.draw.rect(screen, (100,100,100), popup_rect, 5, border_radius=30)
    
    text = popup_font.render("Success", True, (255,215,0))
    screen.blit(text, text.get_rect(center=(win_w//2, popup_rect.y + 80)))
    
    restart_rect = pygame.Rect(win_w//2 - 150, popup_rect.y + 180, 120, 60)
    next_rect = pygame.Rect(win_w//2 + 30, popup_rect.y + 180, 120, 60)
    
    pygame.draw.rect(screen, (80,80,220), restart_rect, border_radius=15)
    pygame.draw.rect(screen, (120,120,255), restart_rect, 3, border_radius=15)
    pygame.draw.rect(screen, (80,200,80), next_rect, border_radius=15)
    pygame.draw.rect(screen, (120,255,120), next_rect, 3, border_radius=15)
    
    r_text = button_font.render("Restart", True, (255,255,255))
    n_text = button_font.render("Next", True, (255,255,255))
    screen.blit(r_text, r_text.get_rect(center=restart_rect.center))
    screen.blit(n_text, n_text.get_rect(center=next_rect.center))
    
    return restart_rect, next_rect

while running:
    screen.fill((0, 0, 0))
    if hit_stop>0:
        hit_stop-=1
        dt=0
    else:
        dt = clock.tick(60)
    cur_time=pygame.time.get_ticks()

    if invincible_active:
        invincible_remaining -= dt
        if invincible_remaining <= 0:
            invincible_active = False

    if kill_count >= target_kill and not game_won:
        game_won = True

    if game_over:
        overlay = pygame.Surface((win_w, win_h), pygame.SRCALPHA)
        overlay.fill((0,0,0,200))
        screen.blit(overlay, (0,0))
        text = popup_font.render("Game Over", True, (255,0,0))
        screen.blit(text, text.get_rect(center=(win_w//2, win_h//2 - 50)))
        restart_rect = pygame.Rect(win_w//2 - 100, win_h//2 + 20, 200, 60)
        pygame.draw.rect(screen, (80,80,220), restart_rect, border_radius=15)
        pygame.draw.rect(screen, (120,120,255), restart_rect, 3, border_radius=15)
        r_text = button_font.render("Restart", True, (255,255,255))
        screen.blit(r_text, r_text.get_rect(center=restart_rect.center))
        pygame.display.flip()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.MOUSEBUTTONDOWN:
                if restart_rect.collidepoint(event.pos):
                    game_over = False
                    lives = 5
                    invincible_active = False
                    invincible_remaining = 0
                    player_attr,monsters,player_world_x,player_world_y,drop_items, fans = init_game()
                    load_level_resources()
                    cam_x=cam_y=0
                    particles.clear()
                    soul_particles.clear()
                    last_spawn_time = 0
                    kill_count = 0
                    current_progress = 0.0
        continue

    if game_won:
        restart_btn, next_btn = draw_win_popup()
        pygame.display.flip()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.MOUSEBUTTONDOWN:
                if restart_btn.collidepoint(event.pos):
                    game_won = False
                    kill_count = 0
                    current_progress = 0.0
                    lives = 5
                    invincible_active = False
                    invincible_remaining = 0
                    player_attr,monsters,player_world_x,player_world_y,drop_items, fans = init_game()
                    load_level_resources()
                    cam_x=cam_y=0
                    particles.clear()
                    soul_particles.clear()
                    last_spawn_time = 0
                if next_btn.collidepoint(event.pos):
                    if current_level + 1 in LEVEL_CONFIG:
                        current_level +=1
                        game_won = False
                        kill_count =0
                        current_progress = 0.0
                        lives =5
                        invincible_active = False
                        invincible_remaining = 0
                        player_attr,monsters,player_world_x,player_world_y,drop_items, fans = init_game()
                        load_level_resources()
                        cam_x=cam_y=0
                        particles.clear()
                        soul_particles.clear()
                        last_spawn_time =0
        continue

    target_cam_x = player_world_x - win_w // 2 + size // 2
    target_cam_y = player_world_y - win_h // 2 + size // 2
    cam_smooth = 25
    cam_x += (target_cam_x - cam_x) / cam_smooth
    cam_y += (target_cam_y - cam_y) / cam_smooth
    if shake_amt > 0:
        cam_x += random.uniform(-shake_amt, shake_amt)
        cam_y += random.uniform(-shake_amt, shake_amt)
        shake_amt *= shake_decay

    moving = False
    keys = pygame.key.get_pressed()
    new_px = player_world_x
    new_py = player_world_y

    if keys[pygame.K_UP]:
        new_py -= speed
        current_dir = 3
        moving = True
    if keys[pygame.K_DOWN]:
        new_py += speed
        current_dir = 0
        moving = True
    if keys[pygame.K_LEFT]:
        new_px -= speed
        current_dir = 1
        moving = True
    if keys[pygame.K_RIGHT]:
        new_px += speed
        current_dir = 2
        moving = True

    if moving:
        step_timer += 1
        if step_timer >= step_cd:
            #step_snd.play()
            step_timer = 0

    collide_w_ratio = PLAYER_OBSTACLE_SCALE
    collide_h_ratio = PLAYER_OBSTACLE_SCALE
    collide_w = size * collide_w_ratio
    collide_h = size * collide_h_ratio
    offset_x = (size - collide_w) / 2
    offset_y = size - collide_h
    player_obs_collide_rect = pygame.Rect(new_px + offset_x, new_py + offset_y, collide_w, collide_h)

    collide = False
    for obs in obstacles:
        och = int(obs_h * 0.7)
        oco = obs_h - och
        ocr = pygame.Rect(obs["rect"].x, obs["rect"].y+oco, obs_w, och)
        if player_obs_collide_rect.colliderect(ocr):
            collide=True
            break
    if not collide:
        player_world_x, player_world_y = new_px, new_py

    if moving:
        anim_timer += 1
        if anim_timer >= anim_speed:
            frame_idx = (frame_idx + 1) % 3
            anim_timer = 0
    else:
        frame_idx = 0

    if cur_time - last_spawn_time > SPAWN_INTERVAL:
        last_spawn_time = cur_time
        angle = random.uniform(0, math.pi * 2)
        spawn_x = player_world_x + math.cos(angle) * SPAWN_RADIUS
        spawn_y = player_world_y + math.sin(angle) * SPAWN_RADIUS
        new_monster = {
            "x": spawn_x,
            "y": spawn_y,
            "dir": 0,
            "frame_idx": 0,
            "anim_timer": 0,
            "anim_speed": 10,
            "attack_timer": 0,
            "attack_offset_x": 0,
            "attack_offset_y": 0,
            "alive": True,
            "death_vx": 0,
            "death_vy": 0,
            "death_alpha": 255,
            "death_anim_time": 0,
            "flash_timer": 0,
            "flash_frame": 0,
            "flash_dir": 0,
            "last_hurt_time": 0,
            "attr":{"hp":400,"max_hp":400,"atk":60,"def":25,"hit":85,"dodge":3,"crit":15,"crit_def":5},
            "display_hp":400
        }
        monsters.append(new_monster)

    for fan in fans:
        fan["angle"] += fan_orbit_speed

    check_item_pickup()

    for m in monsters:
        for fan in fans:
            rad = math.radians(fan["angle"])
            fx = player_world_x + size//2 + math.cos(rad) * fan_orbit_radius
            fy = player_world_y + size//2 + math.sin(rad) * fan_orbit_radius
            fan_kill_monster(fx, fy, m, cur_time)

    for monster in monsters:
        if monster["alive"]:
            monster["anim_timer"] += 1
            if monster["anim_timer"] >= monster["anim_speed"]:
                monster["frame_idx"] = (monster["frame_idx"] + 1) % 4
                monster["anim_timer"] = 0
            monster_fly_to_player(monster)
            if check_player_monster_collision(player_world_x,player_world_y,monster):
                if cur_time-player_attr["last_hurt"]>PLAYER_HURT_CD and not invincible_active:
                    dmg,crit=calc_damage(monster["attr"],player_attr)
                    if dmg>0:
                        hit_player_snd.play()
                        old_hp=player_attr["hp"]
                        new_hp=max(0,player_attr["hp"]-dmg)
                        player_attr["hp"]=new_hp
                        player_attr["last_hurt"]=cur_time
                        shake_amt=8

                        bar_inner_w=int(250*1.5)-4
                        base_x=22
                        ratio_old=old_hp/player_attr["max_hp"]
                        ratio_new=new_hp/player_attr["max_hp"]
                        end_pos=base_x+ratio_old*bar_inner_w
                        line_pos=base_x+ratio_new*bar_inner_w
                        player_attr["fixed_line_x"]=line_pos
                        player_attr["damage_bar_end"]=end_pos
        else:
            update_death_animation(monster)

    if player_attr["hp"]<=0 and not invincible_active:
        lives -=1
        if lives >0:
            player_attr,monsters,player_world_x,player_world_y,drop_items, fans =init_game()
            invincible_active = False
            invincible_remaining = 0
            cam_x=0
            cam_y=0
            particles.clear()
            soul_particles.clear()
            last_spawn_time = 0
            kill_count = 0
            current_progress = 0.0
        else:
            game_over = True

    alive_monsters = [m for m in monsters if m["alive"]]
    for i in range(len(alive_monsters)):
        for j in range(i+1, len(alive_monsters)):
            resolve_monster_collision(alive_monsters[i], alive_monsters[j])

    for m in alive_monsters:
        push_monster_away_from_player(m)

    start_tile_x = int(cam_x // tile_size) - 1
    start_tile_y = int(cam_y // tile_size) - 1
    end_tile_x = start_tile_x + win_w // tile_size + 3
    end_tile_y = start_tile_y + win_h // tile_size + 3

    for gx in range(start_tile_x, end_tile_x):
        for gy in range(start_tile_y, end_tile_y):
            world_tx = gx * tile_size
            world_ty = gy * tile_size
            screen_x = world_tx - cam_x
            screen_y = world_ty - cam_y
            screen.blit(grass_tile, (screen_x, screen_y))

    sprite_render = []
    monster_render = []
    fan_renders = []

    for obs in obstacles:
        x = obs["rect"].x
        y = obs["rect"].y
        sprite_render.append({"img": obs["img"], "x": x, "y": y, "sort_y": y + obs_h})

    sprite_render.append({"img": frames[current_dir][frame_idx], "x": player_world_x, "y": player_world_y, "sort_y": player_world_y + size})

    for monster in monsters:
        draw_x = monster["x"] + monster["attack_offset_x"]
        draw_y = monster["y"] + monster["attack_offset_y"]
        if monster["flash_timer"] > 0:
            monster["flash_timer"] -= 1
            img = monster_frames[monster["flash_dir"]][monster["flash_frame"]]
            draw_img = img.copy()
            w = draw_img.get_width()
            h = draw_img.get_height()
            for px in range(w):
                for py in range(h):
                    r,g,b,a = draw_img.get_at((px,py))
                    if a>0:
                        draw_img.set_at((px,py),(255,255,255,a))
        else:
            img = monster_frames[monster["dir"]][monster["frame_idx"]]
            draw_img = img.copy()
        if not monster["alive"]:
            draw_img.set_alpha(monster["death_alpha"])
        monster_render.append({
            "img": draw_img,
            "x": draw_x,
            "y": draw_y,
            "sort_y": draw_y + monster_size
        })

    for fan in fans:
        rad = math.radians(fan["angle"])
        fx = player_world_x + size//2 + math.cos(rad) * fan_orbit_radius
        fy = player_world_y + size//2 + math.sin(rad) * fan_orbit_radius
        rotated = pygame.transform.rotate(fan_origin_img, -fan["angle"] + 270)
        rct = rotated.get_rect(center=(fx, fy))
        fan_renders.append({
            "img": rotated,
            "x": rct.x,
            "y": rct.y,
            "sort_y": fy + fan_h / 2
        })

    sprite_render.sort(key=lambda obj: obj["sort_y"])
    monster_render.sort(key=lambda obj: obj["sort_y"])
    fan_renders.sort(key=lambda obj: obj["sort_y"])

    for obj in sprite_render:
        screen_x = obj["x"] - cam_x
        screen_y = obj["y"] - cam_y
        screen.blit(obj["img"], (screen_x, screen_y))

    if invincible_active:
        player_cx = player_world_x + size // 2
        player_cy = player_world_y + size // 2
        flash_val = abs(math.sin(cur_time * 0.005)) * 160 + 40
        glow_radius = size * 0.75
        glow_surface = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(glow_surface, (0, 220, 255, int(flash_val)), (glow_radius, glow_radius), glow_radius)
        screen.blit(glow_surface, (player_cx - glow_radius - cam_x, player_cy - glow_radius - cam_y))

    for fan_obj in fan_renders:
        sx = fan_obj["x"] - cam_x
        sy = fan_obj["y"] - cam_y
        screen.blit(fan_obj["img"], (sx, sy))

    for obj in monster_render:
        screen_x = obj["x"] - cam_x
        screen_y = obj["y"] - cam_y
        screen.blit(obj["img"], (screen_x, screen_y))

    for item in drop_items[:]:
        if item["falling"]:
            item["fall_speed"] += 0.3
            item["y"] += item["fall_speed"]
            if item["y"] >= item["target_y"]:
                item["y"] = item["target_y"]
                item["falling"] = False
        else:
            item["timer"] += 0.1
            cfg_item = ITEM_CONFIG[item["type"]]
            item["bounce_offset"] = math.sin(item["timer"] * cfg_item["bounce_speed"]) * cfg_item["bounce_amp"]

    for item in drop_items:
        cfg_item = ITEM_CONFIG[item["type"]]
        base_draw_y = item["y"] + item["bounce_offset"]
        item_center_x = item["x"] + ITEM_HALF
        item_center_y = base_draw_y + ITEM_HALF

        screen_center_x = item_center_x - cam_x
        screen_center_y = item_center_y - cam_y

        radius = 45 + math.sin(item["timer"] * 2) * 3
        glow_surf = pygame.Surface((radius*2, radius*2), pygame.SRCALPHA)
        pygame.draw.circle(glow_surf, (255,255,255,80), (radius, radius), radius)
        screen.blit(glow_surf, (screen_center_x - radius, screen_center_y - radius))

        item_screen_x = item_center_x - ITEM_HALF - cam_x
        item_screen_y = base_draw_y - cam_y
        screen.blit(item_imgs[item["type"]], (item_screen_x, item_screen_y))

    for p in particles[:]:
        p["x"]+=p["vx"]
        p["y"]+=p["vy"]
        p["life"]-=1
        p["size"]*=0.92
        if p["life"]<=0:
            particles.remove(p)
        else:
            sx=p["x"]-cam_x
            sy=p["y"]-cam_y
            pygame.draw.circle(screen,p["col"],(sx,sy),p["size"])

    for s in soul_particles[:]:
        dx = s["tx"] - (s["x"] - cam_x)
        dy = s["ty"] - (s["y"] - cam_y)
        dist = math.hypot(dx, dy)
        if dist < 5:
            soul_particles.remove(s)
            continue
        s["x"] += (dx / dist) * s["speed"] * 0.2
        s["y"] += (dy / dist) * s["speed"] * 0.2
        s["alpha"] = max(0, s["alpha"] - 2)
        s["size"] *= 0.98
        sx = s["x"] - cam_x
        sy = s["y"] - cam_y
        surf = pygame.Surface((s["size"]*2, s["size"]*2), pygame.SRCALPHA)
        pygame.draw.circle(surf, (216,255,253, s["alpha"]), (s["size"], s["size"]), s["size"])
        screen.blit(surf, (sx - s["size"], sy - s["size"]))

    for m in monsters:
        if not m["alive"]:
            continue

        m["display_hp"] += (m["attr"]["hp"] - m["display_hp"]) * 0.15
        hp_ratio = m["display_hp"] / m["attr"]["max_hp"]

        bar_w = 60
        bar_h = 8
        x = m["x"] + monster_size / 2 - bar_w / 2
        y = m["y"] - 18

        sx = x - cam_x
        sy = y - cam_y

        pygame.draw.rect(screen, (0, 0, 0), (sx, sy, bar_w, bar_h))
        pygame.draw.rect(screen, (60, 60, 60), (sx + 1, sy + 1, bar_w - 2, bar_h - 2))

        fill_w = int(bar_w * hp_ratio)
        bar_color = get_hp_color(hp_ratio)
        pygame.draw.rect(screen, bar_color, (sx + 1, sy + 1, fill_w - 2, bar_h - 2))

    player_bar_w = int(250 * 1.5)
    player_bar_h = int(20 * 1.5)
    bar_inner_w=player_bar_w-4
    bar_inner_h=player_bar_h-4
    base_x=22
    base_y=22

    target_ratio=player_attr["hp"]/player_attr["max_hp"]
    target_fill_x=base_x+target_ratio*bar_inner_w
    player_attr["display_hp"] += (player_attr["hp"] - player_attr["display_hp"]) * 0.15
    disp_ratio=player_attr["display_hp"]/player_attr["max_hp"]
    disp_fill_x=base_x+disp_ratio*bar_inner_w

    pygame.draw.rect(screen, (0, 0, 0), (20, 20, player_bar_w, player_bar_h))
    pygame.draw.rect(screen, (40, 40, 40), (base_x, base_y, bar_inner_w, bar_inner_h))
    main_color=get_hp_color(disp_ratio)
    pygame.draw.rect(screen, main_color, (base_x, base_y, disp_fill_x-base_x, bar_inner_h))

    line_x=player_attr["fixed_line_x"]
    red_end=player_attr["damage_bar_end"]
    if red_end>line_x:
        shrink_speed=0.12
        new_width=(red_end-line_x)*(1-shrink_speed)
        if new_width<0.5:
            player_attr["fixed_line_x"]=0
            player_attr["damage_bar_end"]=0
        else:
            player_attr["damage_bar_end"]=line_x+new_width
            curr_red_end=player_attr["damage_bar_end"]
            pygame.draw.rect(screen,(160,20,20),(line_x,base_y,curr_red_end-line_x,bar_inner_h))
            pygame.draw.line(screen,(255,255,255),(line_x,base_y),(line_x,base_y+bar_inner_h),2)

    lives_icon = pygame.transform.scale(item_imgs["lives"], (82, 82))
    screen.blit(lives_icon, (win_w - 140, 20))
    lives_text = button_font.render(f"x{lives}", True, (255,255,255))
    screen.blit(lives_text, (win_w - 80, 40))

    target_progress = min(1.0, kill_count / target_kill)
    current_progress += (target_progress - current_progress) * progress_smooth_factor
    screen.blit(aim_back_img, aim_back_rect)
    fill_w = aim_progress_w * current_progress
    if fill_w > 0:
        grad_w = int(fill_w)
        grad_h = int(aim_progress_h)
        grad_surf = pygame.Surface((grad_w, grad_h))
        for i in range(grad_w):
            ratio = i / grad_w
            r = int(140 + (216-140)*ratio)
            g = int(215 + (255-215)*ratio)
            b = int(248 + (253-248)*ratio)
            for j in range(grad_h):
                grad_surf.set_at((i, j), (r,g,b))
        screen.blit(grad_surf, (aim_progress_x, aim_progress_y))

    pygame.display.flip()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

pygame.quit()