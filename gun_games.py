import pygame
import sys
import math
import array
import random

# --- 1. 초기화 및 설정 ---
pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=2)

WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("2D Arena Shooter - Medkit Full Heal Update")
clock = pygame.time.Clock()
font = pygame.font.SysFont("malgungothic", 25)
large_font = pygame.font.SysFont("malgungothic", 60)

# 색상 정의
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
RED = (255, 50, 50)
BLUE = (50, 150, 255)
GREEN = (50, 255, 50)
YELLOW = (255, 255, 0)
PURPLE = (200, 100, 255)
ORANGE = (255, 128, 0)
GRAY = (180, 180, 180)

# 게임 상태
STATE_PLAYING = 1
STATE_GAMEOVER = 2
STATE_VICTORY = 3
game_state = STATE_PLAYING

# --- 🔊 실시간 사운드 합성 함수 ---
def create_sound(frequency, duration, volume=0.3, is_heavy=False, is_knife=False):
    sample_rate = 22050
    n_samples = int(sample_rate * duration)
    buf = array.array('h', [0] * n_samples)
    
    for i in range(n_samples):
        t = i / sample_rate
        if is_knife:
            current_freq = frequency + (1500 * (t / duration))
            val = int(math.sin(2 * math.pi * current_freq * t) * 32767 * volume * (1 - t/duration))
        elif is_heavy:
            noise = (math.sin(2 * math.pi * frequency * t) * 0.4) + (2 * (i % 100) / 100 - 1) * 0.6
            val = int(noise * 32767 * volume * (1 - t/duration))
        else:
            val = int(math.sin(2 * math.pi * frequency * t) * 32767 * volume * (1 - t/duration))
        buf[i] = max(-32768, min(32767, val))
        
    return pygame.mixer.Sound(buffer=buf)

sound_rifle = create_sound(frequency=600, duration=0.08, volume=0.2, is_heavy=False)
sound_pistol = create_sound(frequency=150, duration=0.25, volume=0.5, is_heavy=True)
sound_knife = create_sound(frequency=700, duration=0.4, volume=0.4, is_knife=True)
sound_heal = create_sound(frequency=880, duration=0.15, volume=0.4, is_heavy=False)

# --- 2. 클래스 정의 ---

class Wall(pygame.sprite.Sprite):
    def __init__(self, x, y, width, height):
        super().__init__()
        self.image = pygame.Surface((width, height))
        self.image.fill(WHITE)
        self.rect = self.image.get_rect(topleft=(x, y))

class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y, angle, owner, damage, size=8, speed=9, is_grenade=False):
        super().__init__()
        self.is_grenade = is_grenade
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        
        if is_grenade:
            pygame.draw.circle(self.image, ORANGE, (size//2, size//2), size//2)
        else:
            self.image.fill(YELLOW if owner == "player" else RED)
            
        self.rect = self.image.get_rect(center=(x, y))
        self.owner = owner
        self.damage = damage
        self.speed = speed
        self.dx = math.cos(angle) * self.speed
        self.dy = math.sin(angle) * self.speed

    def update(self, walls):
        self.rect.x += self.dx
        self.rect.y += self.dy
        
        if not screen.get_rect().contains(self.rect):
            self.kill()
            
        if pygame.sprite.spritecollideany(self, walls):
            self.kill()

class KnifeAttack(pygame.sprite.Sprite):
    def __init__(self, player_rect, start_time):
        super().__init__()
        self.player_rect = player_rect
        self.start_time = start_time
        
        self.image = pygame.Surface((28, 28), pygame.SRCALPHA)
        pygame.draw.circle(self.image, GRAY, (14, 14), 14)
        self.rect = self.image.get_rect()
        
        if random.random() < 0.20:
            self.damage = 20.0
        else:
            self.damage = 2.0
            
    def update_position(self, current_time):
        elapsed = current_time - self.start_time
        progress = min(elapsed / 500.0, 1.0)
        angle = progress * (2 * math.pi)
        self.rect.centerx = self.player_rect.centerx + math.cos(angle) * 45
        self.rect.centery = self.player_rect.centery + math.sin(angle) * 45

class Player(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = pygame.Surface((32, 32))
        self.image.fill(WHITE)
        self.rect = self.image.get_rect(center=(x, y))
        
        self.speed = 4
        self.max_hp = 15.0
        self.hp = 15.0
        
        self.current_weapon = 1
        
        self.ammo_rifle = 20
        self.max_rifle = 20
        self.ammo_pistol = 10
        self.max_pistol = 10
        self.ammo_grenade = 1  
        
        self.medkit_count = 1
        
        self.last_shot_time = 0
        self.rifle_fire_rate = 100
        
        self.is_reloading = False
        self.reload_timer = 0
        self.reload_duration = 1200 
        
        self.is_knifing = False
        self.knife_timer = 0
        self.knife_duration = 500 
        self.knife_instance = None
        self.hit_enemies_this_spin = set()

        self.is_healing = False
        self.heal_start_time = 0
        self.heal_duration = 0
        self.heal_amount = 0.0
        self.is_full_heal = False # 체력을 아예 15로 대입할 것인지 여부 판정

    def update(self, walls, current_time):
        if self.is_healing:
            elapsed = current_time - self.heal_start_time
            if elapsed >= self.heal_duration:
                # 회복 완료 시점 처리
                if self.is_full_heal:
                    self.hp = self.max_hp # [변경] 피를 15.0으로 강제 대입 (풀피)
                else:
                    self.hp = min(self.max_hp, self.hp + self.heal_amount)
                    
                self.medkit_count -= 1
                self.is_healing = False
                sound_heal.play()

        if self.is_knifing:
            if current_time - self.knife_timer >= self.knife_duration:
                self.is_knifing = False
                self.knife_instance = None
                self.hit_enemies_this_spin.clear()
            else:
                if self.knife_instance:
                    self.knife_instance.update_position(current_time)

        if self.is_reloading:
            if current_time - self.reload_timer >= self.reload_duration:
                if self.current_weapon == 1: self.ammo_rifle = self.max_rifle
                elif self.current_weapon == 2: self.ammo_pistol = self.max_pistol
                self.is_reloading = False

        keys = pygame.key.get_pressed()
        dx, dy = 0, 0
        if keys[pygame.K_w]: dy -= self.speed
        if keys[pygame.K_s]: dy += self.speed
        if keys[pygame.K_a]: dx -= self.speed
        if keys[pygame.K_d]: dx += self.speed

        self.rect.x += dx
        for wall in pygame.sprite.spritecollide(self, walls, False):
            if dx > 0: self.rect.right = wall.rect.left
            if dx < 0: self.rect.left = wall.rect.right

        self.rect.y += dy
        for wall in pygame.sprite.spritecollide(self, walls, False):
            if dy > 0: self.rect.bottom = wall.rect.top
            if dy < 0: self.rect.top = wall.rect.bottom

        mouse_pressed = pygame.mouse.get_pressed()
        if self.current_weapon == 1 and mouse_pressed[0] and not self.is_knifing:
            if current_time - self.last_shot_time >= self.rifle_fire_rate:
                self.shoot(pygame.mouse.get_pos(), bullets, current_time)

    def shoot(self, target_pos, bullets, current_time):
        if self.is_reloading or self.is_knifing:
            return
            
        dx = target_pos[0] - self.rect.centerx
        dy = target_pos[1] - self.rect.centery
        angle = math.atan2(dy, dx)

        if self.current_weapon == 1:
            if self.ammo_rifle <= 0: return
            bullets.add(Bullet(self.rect.centerx, self.rect.centery, angle, "player", 0.5))
            self.ammo_rifle -= 1
            self.last_shot_time = current_time
            sound_rifle.play()
            
        elif self.current_weapon == 2:
            if self.ammo_pistol <= 0: return
            bullets.add(Bullet(self.rect.centerx, self.rect.centery, angle, "player", 1.0))
            self.ammo_pistol -= 1
            sound_pistol.play()

        elif self.current_weapon == 4:
            if self.ammo_grenade <= 0: return
            bullets.add(Bullet(self.rect.centerx, self.rect.centery, angle, "player", 3.0, size=80, speed=6, is_grenade=True))
            self.ammo_grenade -= 1
            sound_pistol.play()

    def start_heal(self, amount, duration_ms, current_time, is_full_heal=False):
        if self.medkit_count <= 0 or self.hp >= self.max_hp or self.is_healing:
            return
        self.is_healing = True
        self.heal_start_time = current_time
        self.heal_duration = duration_ms
        self.heal_amount = amount
        self.is_full_heal = is_full_heal

    def stab_knife(self, current_time):
        if not self.is_knifing and not self.is_reloading:
            self.is_knifing = True
            self.knife_timer = current_time
            self.hit_enemies_this_spin.clear()
            self.knife_instance = KnifeAttack(self.rect, current_time)
            self.knife_instance.update_position(current_time)
            sound_knife.play()

    def reload(self, current_time):
        if self.is_reloading or self.current_weapon in [3, 4, 5] or self.is_knifing:
            return
        if self.current_weapon == 1 and self.ammo_rifle < self.max_rifle:
            self.is_reloading = True
            self.reload_timer = current_time
            self.reload_duration = 1200
        elif self.current_weapon == 2 and self.ammo_pistol < self.max_pistol:
            self.is_reloading = True
            self.reload_timer = current_time
            self.reload_duration = 1200

class Enemy(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = pygame.Surface((32, 32))
        self.image.fill(RED)
        self.rect = self.image.get_rect(center=(x, y))
        
        self.hp = 20.0  
        self.max_hp = 20.0
        self.ammo = 8
        self.max_ammo = 8
        self.speed = 1.875 
        
        self.last_shot_time = 0
        self.shoot_interval = 1000 
        
        self.is_reloading = False
        self.reload_timer = 0
        self.reload_duration = 1800 

    def update(self, player, walls, bullets, current_time):
        if not self.is_reloading:
            dx = player.rect.centerx - self.rect.centerx
            dy = player.rect.centery - self.rect.centery
            dist = math.hypot(dx, dy)
            
            if dist > 0:
                move_x = (dx / dist) * self.speed
                move_y = (dy / dist) * self.speed
                
                self.rect.x += move_x
                for wall in pygame.sprite.spritecollide(self, walls, False):
                    if move_x > 0: self.rect.right = wall.rect.left
                    if move_x < 0: self.rect.left = wall.rect.right
                        
                self.rect.y += move_y
                for wall in pygame.sprite.spritecollide(self, walls, False):
                    if move_y > 0: self.rect.bottom = wall.rect.top
                    if move_y < 0: self.rect.top = wall.rect.bottom

        if self.is_reloading:
            if current_time - self.reload_timer >= self.reload_duration:
                self.ammo = self.max_ammo
                self.is_reloading = False
            return

        if self.ammo <= 0:
            self.is_reloading = True
            self.reload_timer = current_time
            return

        if current_time - self.last_shot_time >= self.shoot_interval:
            self.shoot(player, bullets)
            self.last_shot_time = current_time

    def shoot(self, player, bullets):
        dx = player.rect.centerx - self.rect.centerx
        dy = player.rect.centery - self.rect.centery
        base_angle = math.atan2(dy, dx)
        
        bullets.add(Bullet(self.rect.centerx, self.rect.centery, base_angle, "enemy", 3.0))
        self.ammo -= 1
        sound_pistol.play()

# --- 3. 게임 초기화 함수 ---
def reset_game():
    global player, walls, enemies, bullets, game_state
    
    player = Player(80, 80)
    walls = pygame.sprite.Group()
    enemies = pygame.sprite.Group()
    bullets = pygame.sprite.Group()
    
    walls.add(Wall(0, 0, WIDTH, 20))
    walls.add(Wall(0, HEIGHT-20, WIDTH, 20))
    walls.add(Wall(0, 0, 20, HEIGHT))
    walls.add(Wall(WIDTH-20, 0, 20, HEIGHT))
    
    walls.add(Wall(180, 120, 30, 180))
    walls.add(Wall(180, 120, 150, 30))
    walls.add(Wall(450, 400, 180, 30))
    walls.add(Wall(600, 250, 30, 180))
    walls.add(Wall(350, 280, 80, 30))
    
    enemies.add(Enemy(650, 120))
    enemies.add(Enemy(650, 480))
    enemies.add(Enemy(120, 480))
    
    game_state = STATE_PLAYING

reset_game()

# --- 4. 메인 게임 루프 ---
running = True
while running:
    current_time = pygame.time.get_ticks()
    
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
            
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if game_state == STATE_PLAYING and event.button == 1:
                if player.current_weapon == 3:
                    player.stab_knife(current_time)
                elif player.current_weapon in [2, 4]: 
                    player.shoot(pygame.mouse.get_pos(), bullets, current_time)
                elif player.current_weapon == 5:
                    # [변경] 5번 장착 후 마우스 클릭: 12초(12000ms) 동안 시전 후 피를 15(풀피)로 강제 고정
                    player.start_heal(amount=15.0, duration_ms=12000, current_time=current_time, is_full_heal=True)
                
        elif event.type == pygame.KEYDOWN:
            if game_state == STATE_PLAYING:
                if event.key == pygame.K_r:
                    player.reload(current_time)
                elif event.key == pygame.K_f: 
                    player.stab_knife(current_time)
                elif event.key == pygame.K_g:
                    # G키 단축키: 기존 유지 (1초 동안 피 3 회복)
                    player.start_heal(amount=3.0, duration_ms=1000, current_time=current_time, is_full_heal=False)
                elif event.key == pygame.K_1:
                    if not player.is_reloading and not player.is_knifing: player.current_weapon = 1
                elif event.key == pygame.K_2:
                    if not player.is_reloading and not player.is_knifing: player.current_weapon = 2
                elif event.key == pygame.K_3: 
                    if not player.is_reloading and not player.is_knifing: player.current_weapon = 3
                elif event.key == pygame.K_4:
                    if not player.is_reloading and not player.is_knifing: player.current_weapon = 4
                elif event.key == pygame.K_5: 
                    if not player.is_reloading and not player.is_knifing: player.current_weapon = 5
            else:
                if event.key == pygame.K_SPACE:
                    reset_game()

    if game_state == STATE_PLAYING:
        player.update(walls, current_time)
        enemies.update(player, walls, bullets, current_time)
        bullets.update(walls)
        
        if player.is_knifing and player.knife_instance:
            hit_enemies = pygame.sprite.spritecollide(player.knife_instance, enemies, False)
            if hit_enemies:
                for enemy in hit_enemies:
                    if enemy not in player.hit_enemies_this_spin:
                        enemy.hp -= player.knife_instance.damage
                        player.hit_enemies_this_spin.add(enemy)
                        if enemy.hp <= 0:
                            enemy.kill()

        for bullet in pygame.sprite.groupcollide(bullets, pygame.sprite.Group(player, *enemies), False, False):
            hit_sprites = pygame.sprite.spritecollide(bullet, pygame.sprite.Group(player, *enemies), False)
            for hit in hit_sprites:
                if bullet.owner == "enemy" and hit == player:
                    player.hp -= bullet.damage
                    bullet.kill()
                    
                    if player.is_healing:
                        player.is_healing = False 
                        
                    if player.hp <= 0:
                        game_state = STATE_GAMEOVER
                elif bullet.owner == "player" and hit in enemies:
                    hit.hp -= bullet.damage
                    bullet.kill()
                    if hit.hp <= 0:
                        hit.kill()
                        
        if len(enemies) == 0:
            game_state = STATE_VICTORY

    # --- 렌더링 ---
    screen.fill(BLACK)
    
    walls.draw(screen)
    bullets.draw(screen)
    enemies.draw(screen)
    
    if player.hp > 0:
        screen.blit(player.image, player.rect)
        if player.is_knifing and player.knife_instance:
            screen.blit(player.knife_instance.image, player.knife_instance.rect)
            pygame.draw.circle(screen, (80, 80, 80), player.rect.center, 45, 1)
            
        if player.is_healing:
            elapsed = current_time - player.heal_start_time
            progress = min(elapsed / player.heal_duration, 1.0)
            
            bar_width = 40
            bar_height = 6
            bar_x = player.rect.centerx - (bar_width // 2)
            bar_y = player.rect.bottom + 8 
            pygame.draw.rect(screen, RED, (bar_x, bar_y, bar_width, bar_height))
            
            fill_width = int(bar_width * progress)
            pygame.draw.rect(screen, YELLOW, (bar_x, bar_y, fill_width, bar_height))
        
    for enemy in enemies:
        enemy_hp_text = font.render(f"HP: {max(0, int(enemy.hp))}/20", True, RED)
        screen.blit(enemy_hp_text, (enemy.rect.x - 10, enemy.rect.y - 25))
        if enemy.is_reloading:
            re_text = font.render("RELOAD", True, YELLOW)
            screen.blit(re_text, (enemy.rect.x - 10, enemy.rect.y + 35))

    # --- UI 렌더링 ---
    if game_state == STATE_PLAYING:
        hp_text = font.render(f"PLAYER HP: {max(0.0, round(player.hp, 1))} / {player.max_hp}", True, GREEN)
        screen.blit(hp_text, (25, 25))
        
        if player.is_knifing:
            weapon_name = "360도 회전 베기!!"
            ammo_str = "SPINNING!"
        else:
            if player.current_weapon == 1:
                weapon_name = "돌격소총 (1)"
                ammo_str = f"AMMO: {player.ammo_rifle}/{player.max_rifle}"
            elif player.current_weapon == 2:
                weapon_name = "권총 (2)"
                ammo_str = f"AMMO: {player.ammo_pistol}/{player.max_pistol}"
            elif player.current_weapon == 3:
                weapon_name = "전투용 대검 (3)"
                ammo_str = "무제한 회전근접"
            elif player.current_weapon == 4:
                weapon_name = "수류탄 (4)"
                ammo_str = f"AMMO: {player.ammo_grenade}/1"
            elif player.current_weapon == 5: 
                weapon_name = "구급상자 (5)"
                ammo_str = f"REMAIN: {player.medkit_count} / 1"
            
        if player.is_reloading and not player.is_knifing:
            ammo_str = "RELOADING..."
            
        weapon_text = font.render(f"WEAPON: {weapon_name}", True, PURPLE)
        screen.blit(weapon_text, (25, 55))
        
        ammo_text = font.render(ammo_str, True, BLUE if not player.is_reloading and not player.is_knifing else YELLOW)
        screen.blit(ammo_text, (25, 85))
        
        if player.is_healing:
            guide_text = font.render("⚠️ 치료 중... 총에 맞으면 전술 회복이 취소됩니다!!", True, ORANGE)
        else:
            if player.medkit_count > 0:
                # [안내 문구 수정]
                guide_text = font.render("[G] 자가치료(피3, 1초) | [5번 장착 후 클릭] 완전치료(피15 전체회복, 12초) [게임당 1회]", True, WHITE)
            else:
                guide_text = font.render("❌ 구급상자를 모두 사용했습니다.", True, RED)
        screen.blit(guide_text, (25, HEIGHT - 45))
        
    elif game_state == STATE_GAMEOVER:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((255, 0, 0, 80)) 
        screen.blit(overlay, (0,0))
        
        go_text = large_font.render("GAME OVER", True, WHITE)
        restart_text = font.render("Press SPACE to Restart", True, WHITE)
        screen.blit(go_text, (WIDTH//2 - go_text.get_width()//2, HEIGHT//2 - 40))
        screen.blit(restart_text, (WIDTH//2 - restart_text.get_width()//2, HEIGHT//2 + 40))
        
    elif game_state == STATE_VICTORY:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 255, 0, 80)) 
        screen.blit(overlay, (0,0))
        
        vic_text = large_font.render("VICTORY!", True, WHITE)
        restart_text = font.render("Press SPACE to Restart", True, WHITE)
        screen.blit(vic_text, (WIDTH//2 - vic_text.get_width()//2, HEIGHT//2 - 40))
        screen.blit(restart_text, (WIDTH//2 - restart_text.get_width()//2, HEIGHT//2 + 40))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()
