#cmd 관리자 모드로 실행
#python -m PyInstaller --onefile --noconsole gungames.py

import pygame
import sys
import math
import random

# --- 1. 초기화 및 설정 ---
pygame.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("2D Arena Shooter - Grenade Update")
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

# 게임 상태
STATE_PLAYING = 1
STATE_GAMEOVER = 2
STATE_VICTORY = 3
game_state = STATE_PLAYING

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

class Player(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = pygame.Surface((32, 32))
        self.image.fill(WHITE)
        self.rect = self.image.get_rect(center=(x, y))
        
        self.speed = 4
        self.max_hp = 15.0
        self.hp = 15.0
        
        # 무기 상태 (1: 돌격소총, 2: 권총, 4: 수류탄)
        self.current_weapon = 1
        
        # 탄약 상태 관리
        self.ammo_rifle = 20
        self.max_rifle = 20
        self.ammo_pistol = 8
        self.max_pistol = 8
        self.ammo_grenade = 1  # 수류탄 딱 1발만 사용 가능
        
        # 연사 타이머 (돌격소총용)
        self.last_shot_time = 0
        self.rifle_fire_rate = 100
        
        # 장전 상태
        self.is_reloading = False
        self.reload_timer = 0
        self.reload_duration = 1200 

    def update(self, walls, current_time):
        if self.is_reloading:
            if current_time - self.reload_timer >= self.reload_duration:
                if self.current_weapon == 1:
                    self.ammo_rifle = self.max_rifle
                elif self.current_weapon == 2:
                    self.ammo_pistol = self.max_pistol
                self.is_reloading = False

        # 이동 처리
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

        # 돌격소총 자동 연사
        mouse_pressed = pygame.mouse.get_pressed()
        if self.current_weapon == 1 and mouse_pressed[0]:
            if current_time - self.last_shot_time >= self.rifle_fire_rate:
                self.shoot(pygame.mouse.get_pos(), bullets, current_time)

    def shoot(self, target_pos, bullets, current_time):
        if self.is_reloading:
            return
            
        dx = target_pos[0] - self.rect.centerx
        dy = target_pos[1] - self.rect.centery
        angle = math.atan2(dy, dx)

        # 1. 돌격소총
        if self.current_weapon == 1:
            if self.ammo_rifle <= 0: return
            bullets.add(Bullet(self.rect.centerx, self.rect.centery, angle, "player", 0.5))
            self.ammo_rifle -= 1
            self.last_shot_time = current_time
            
        # 2. 권총
        elif self.current_weapon == 2:
            if self.ammo_pistol <= 0: return
            bullets.add(Bullet(self.rect.centerx, self.rect.centery, angle, "player", 1.0))
            self.ammo_pistol -= 1

        # 4. 수류탄 (크기 10배인 80px 투사체, 데미지 3.0, 탄속은 약간 느림)
        elif self.current_weapon == 4:
            if self.ammo_grenade <= 0: return
            bullets.add(Bullet(self.rect.centerx, self.rect.centery, angle, "player", 3.0, size=80, speed=6, is_grenade=True))
            self.ammo_grenade -= 1

    def reload(self, current_time):
        if self.is_reloading or self.current_weapon == 4: # 수류탄은 장전 불가
            return
        if self.current_weapon == 1 and self.ammo_rifle < self.max_rifle:
            self.is_reloading = True
            self.reload_timer = current_time
        elif self.current_weapon == 2 and self.ammo_pistol < self.max_pistol:
            self.is_reloading = True
            self.reload_timer = current_time

class Enemy(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = pygame.Surface((32, 32))
        self.image.fill(RED)
        self.rect = self.image.get_rect(center=(x, y))
        
        self.hp = 14.0  # 적 체력 14로 수정
        self.max_hp = 14.0
        self.ammo = 8
        self.max_ammo = 8
        self.speed = 1.5
        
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
        
        # 적 권총 1방은 2.5 데미지, 명중률 100%
        bullets.add(Bullet(self.rect.centerx, self.rect.centery, base_angle, "enemy", 2.5))
        self.ammo -= 1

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
                # 단발 무기(권총, 수류탄) 클릭 사격 처리
                if player.current_weapon in [2, 4]:
                    player.shoot(pygame.mouse.get_pos(), bullets, current_time)
                
        elif event.type == pygame.KEYDOWN:
            if game_state == STATE_PLAYING:
                if event.key == pygame.K_r:
                    player.reload(current_time)
                elif event.key == pygame.K_1:
                    if not player.is_reloading: player.current_weapon = 1
                elif event.key == pygame.K_2:
                    if not player.is_reloading: player.current_weapon = 2
                elif event.key == pygame.K_4:
                    if not player.is_reloading: player.current_weapon = 4
            else:
                if event.key == pygame.K_SPACE:
                    reset_game()

    if game_state == STATE_PLAYING:
        player.update(walls, current_time)
        enemies.update(player, walls, bullets, current_time)
        bullets.update(walls)
        
        for bullet in pygame.sprite.groupcollide(bullets, pygame.sprite.Group(player, *enemies), False, False):
            hit_sprites = pygame.sprite.spritecollide(bullet, pygame.sprite.Group(player, *enemies), False)
            for hit in hit_sprites:
                if bullet.owner == "enemy" and hit == player:
                    player.hp -= bullet.damage
                    bullet.kill()
                    if player.hp <= 0:
                        game_state = STATE_GAMEOVER
                elif bullet.owner == "player" and hit in enemies:
                    hit.hp -= bullet.damage
                    bullet.kill()
                    if hit.hp <= 0:
                        hit.kill()
                        
        if len(enemies) == 0:
            game_state = STATE_VICTORY

    screen.fill(BLACK)
    
    walls.draw(screen)
    bullets.draw(screen)
    enemies.draw(screen)
    if player.hp > 0:
        screen.blit(player.image, player.rect)
        
    for enemy in enemies:
        enemy_hp_text = font.render(f"HP: {max(0, int(enemy.hp))}/14", True, RED)
        screen.blit(enemy_hp_text, (enemy.rect.x - 10, enemy.rect.y - 25))
        if enemy.is_reloading:
            re_text = font.render("RELOAD", True, YELLOW)
            screen.blit(re_text, (enemy.rect.x - 10, enemy.rect.y + 35))

    if game_state == STATE_PLAYING:
        hp_text = font.render(f"PLAYER HP: {max(0.0, player.hp)} / {player.max_hp}", True, GREEN)
        screen.blit(hp_text, (25, 25))
        
        if player.current_weapon == 1:
            weapon_name = "돌격소총 (1)"
            ammo_str = f"AMMO: {player.ammo_rifle}/{player.max_rifle}"
        elif player.current_weapon == 2:
            weapon_name = "권총 (2)"
            ammo_str = f"AMMO: {player.ammo_pistol}/{player.max_pistol}"
        elif player.current_weapon == 4:
            weapon_name = "수류탄 (4)"
            ammo_str = f"AMMO: {player.ammo_grenade}/1"
            
        if player.is_reloading and player.current_weapon != 4:
            ammo_str = "RELOADING..."
            
        weapon_text = font.render(f"WEAPON: {weapon_name}", True, PURPLE)
        screen.blit(weapon_text, (25, 55))
        
        ammo_text = font.render(ammo_str, True, BLUE if not player.is_reloading else YELLOW)
        screen.blit(ammo_text, (25, 85))
        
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
