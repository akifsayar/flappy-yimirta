# Flappy Yımırta Deluxe - Akif Edition
# Tek dosya: menü, tema (gündüz/gece), ses on/off, istatistikler, screen-shake (çarptığında), yüksek skor kaydı
# Gereken dosyalar aynı klasörde:
# bird.png, background_day.png, background_night.png, yagmurgibi.mp3, wing.mp3, hit.mp3
# opsiyonel: PressStart2P.ttf

import pygame, sys, random, os, json, time

pygame.init()
pygame.mixer.init()

# -------------------------
# Dosya / ayar yolları
SETTINGS_FILE = "settings.json"
STATS_FILE = "stats.json"

# -------------------------
# Ekran (responsive)
info = pygame.display.Info()
WIDTH, HEIGHT = info.current_w, info.current_h
# Pydroid bazen çok yüksek sayılar dönebilir; makul bir üst sınır uygula
MAX_W, MAX_H = 1080, 2160
if WIDTH > MAX_W: WIDTH = MAX_W
if HEIGHT > MAX_H: HEIGHT = MAX_H

screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()
pygame.display.set_caption("Flappy Yımırta Deluxe")

# -------------------------
# Varsayılan ayarlar
default_settings = {
    "sound": True,
    "theme": "day",   # "day" veya "night"
    "music_volume": 0.6
}
# İstatistik yapısı
default_stats = {
    "plays": 0,
    "deaths": 0,
    "best_score": 0,
    "total_score": 0
}

# -------------------------
# Yardımcı: settings ve stats yükle / kaydet
def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                return json.load(f)
        except Exception:
            return default
    return default

def save_json(path, data):
    try:
        with open(path, "w") as f:
            json.dump(data, f)
    except Exception as e:
        print("JSON save error:", e)

settings = load_json(SETTINGS_FILE, default_settings)
stats = load_json(STATS_FILE, default_stats)

# -------------------------
# Sesler & müzik yükle
def safe_sound(path, fallback_volume=1.0):
    try:
        s = pygame.mixer.Sound(path)
        s.set_volume(fallback_volume)
        return s
    except Exception as e:
        print(f"Sound load failed ({path}):", e)
        return None

# Müzik (stream)
MUSIC_FILE = "yagmurgibi.mp3"
if os.path.exists(MUSIC_FILE):
    try:
        pygame.mixer.music.load(MUSIC_FILE)
        pygame.mixer.music.set_volume(settings.get("music_volume", 0.6) if settings.get("sound", True) else 0.0)
        pygame.mixer.music.play(-1)
    except Exception as e:
        print("Music load failed:", e)
else:
    print("Music file not found:", MUSIC_FILE)

wing_sound = safe_sound("wing.mp3")
hit_sound = safe_sound("hit.mp3")

# -------------------------
# Font (pixel tercih)
try:
    pixel_font = pygame.font.Font("PressStart2P.ttf", int(WIDTH * 0.05))
except Exception:
    pixel_font = pygame.font.SysFont("Courier", int(WIDTH * 0.05), bold=True)

small_font = pygame.font.SysFont(None, int(WIDTH * 0.04))

WHITE = (255,255,255)
GREEN = (0,200,0)
BG_DARK_OVERLAY = (0, 0, 30, 120)  # gece için karartma (RGBA kullandığımız yerde surface ile)

# -------------------------
# Görseller yükle (tema day/night)
def load_backgrounds():
    day_path = "background_day.png"
    night_path = "background_night.png"
    day_img = None
    night_img = None
    if os.path.exists(day_path):
        try:
            day_img = pygame.image.load(day_path).convert()
            day_img = pygame.transform.scale(day_img, (WIDTH, HEIGHT))
        except Exception as e:
            print("day bg load err:", e)
    if os.path.exists(night_path):
        try:
            night_img = pygame.image.load(night_path).convert()
            night_img = pygame.transform.scale(night_img, (WIDTH, HEIGHT))
        except Exception as e:
            print("night bg load err:", e)
    return day_img, night_img

bg_day, bg_night = load_backgrounds()

# Kuş
if os.path.exists("bird.png"):
    bird_raw = pygame.image.load("bird.png").convert_alpha()
else:
    bird_raw = None
# Kuş boyutu responsive
bird_size = int(WIDTH * 0.12)
if bird_raw:
    bird_img = pygame.transform.scale(bird_raw, (bird_size, bird_size))
else:
    # placeholder rectangle surface
    bird_img = pygame.Surface((bird_size, bird_size), pygame.SRCALPHA)
    pygame.draw.ellipse(bird_img, (255,255,255), bird_img.get_rect())

# -------------------------
# Oyun değişkenleri (kullanıcının istediği önceki dengeler korunuyor)
bird_x = WIDTH * 0.2
bird_y = HEIGHT // 2
bird_velocity = 0
gravity = HEIGHT * 0.0008
jump_strength = -HEIGHT * 0.015
pipe_width = int(WIDTH * 0.18)
pipe_gap = int(HEIGHT * 0.25)
pipe_x = WIDTH
pipe_height = random.randint(int(HEIGHT * 0.2), int(HEIGHT * 0.7))
pipe_speed = WIDTH * 0.0065
scroll_speed = WIDTH * 0.002
score = 0
high_score = stats.get("best_score", 0)

game_state = "menu"  # menu, play, gameover, stats

# background scroll
bg_x1 = 0
bg_x2 = WIDTH

# screen-shake
shake_duration = 0.35
shake_elapsed = 0.0
is_shaking = False
shake_magnitude = int(WIDTH * 0.01)

# Menu button rectangles (dynamically computed)
def make_menu_buttons():
    btn_w = int(WIDTH * 0.7)
    btn_h = int(HEIGHT * 0.09)
    cx = WIDTH // 2
    start_y = int(HEIGHT * 0.28)
    gap = int(btn_h * 1.1)
    buttons = {}
    labels = ["Oyuna Başla", "İstatistikler", f"Ses: {'Açık' if settings.get('sound', True) else 'Kapalı'}",
              f"Tema: {'Gündüz' if settings.get('theme','day') == 'day' else 'Gece'}", "Çıkış"]
    for i, label in enumerate(labels):
        r = pygame.Rect(0,0,btn_w,btn_h)
        r.center = (cx, start_y + i*gap)
        buttons[label] = r
    return buttons

menu_buttons = make_menu_buttons()

# -------------------------
# İstatistik yardımcıları
def add_play():
    stats["plays"] = stats.get("plays", 0) + 1
    save_stats()

def add_death():
    stats["deaths"] = stats.get("deaths", 0) + 1
    save_stats()

def save_stats():
    save_json(STATS_FILE, stats)

def save_settings():
    save_json(SETTINGS_FILE, settings)

# İlk kaydetme (varsayılanlar mevcut değilse)
save_settings()
save_stats()

# -------------------------
# Fonksiyonlar: çizim, çarpışma, reset
def draw_text_center(text, y, font_obj=None, color=WHITE):
    f = font_obj or pixel_font
    surf = f.render(text, True, color)
    rect = surf.get_rect(center=(WIDTH//2, int(y)))
    screen.blit(surf, rect)

def draw_button(rect, text):
    pygame.draw.rect(screen, (40,40,40), rect, border_radius=8)
    pygame.draw.rect(screen, (200,200,200), rect, 2, border_radius=8)
    f = small_font
    surf = f.render(text, True, WHITE)
    rect2 = surf.get_rect(center=rect.center)
    screen.blit(surf, rect2)

def start_game():
    global game_state, bird_y, bird_velocity, pipe_x, pipe_height, score, bg_x1, bg_x2
    bird_y = HEIGHT // 2
    bird_velocity = 0
    pipe_x = WIDTH
    pipe_height = random.randint(int(HEIGHT * 0.2), int(HEIGHT * 0.7))
    score = 0
    bg_x1, bg_x2 = 0, WIDTH
    game_state = "play"
    stats["plays"] = stats.get("plays", 0) + 1
    save_stats()

def reset_to_menu():
    global game_state
    game_state = "menu"
    # update menu labels
    global menu_buttons
    menu_buttons = make_menu_buttons()

# Çarpışma kontrolu (aynı önceki mantık)
def check_collision():
    global is_shaking, shake_elapsed
    # Tavan / zemin
    if bird_y <= 0 or bird_y + bird_img.get_height() >= HEIGHT:
        is_shaking = True
        shake_elapsed = 0.0
        return True
    # Boru
    if (bird_x + bird_img.get_width() > pipe_x and bird_x < pipe_x + pipe_width):
        if (bird_y < pipe_height) or (bird_y + bird_img.get_height() > pipe_height + pipe_gap):
            is_shaking = True
            shake_elapsed = 0.0
            return True
    return False

# -------------------------
# Tema yardımcı: arka plan getir
def blit_background(theme):
    # theme: "day" or "night"
    if theme == "day":
        if bg_day:
            screen.blit(bg_day, (bg_x1, 0))
            screen.blit(bg_day, (bg_x2, 0))
        else:
            # fallback: tek renk
            screen.fill((135,206,235))
    else:
        if bg_night:
            screen.blit(bg_night, (bg_x1, 0))
            screen.blit(bg_night, (bg_x2, 0))
        else:
            screen.fill((20,24,40))
            # karartma overlay if day exists
            if bg_day:
                screen.blit(bg_day, (bg_x1,0)); screen.blit(bg_day,(bg_x2,0))
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((0,0,20,160))
                screen.blit(overlay, (0,0))

# -------------------------
# Main loop
running = True
last_time = time.time()
while running:
    dt = clock.tick(60) / 1000.0
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            save_settings()
            save_stats()
            pygame.quit(); sys.exit()

        if event.type == pygame.MOUSEBUTTONDOWN:
            mx, my = event.pos

            if game_state == "menu":
                # Check menu buttons by rects
                # Build current labels to match rect keys
                labels = ["Oyuna Başla", "İstatistikler", f"Ses: {'Açık' if settings.get('sound', True) else 'Kapalı'}",
                          f"Tema: {'Gündüz' if settings.get('theme','day') == 'day' else 'Gece'}", "Çıkış"]
                rects = list(menu_buttons.values())
                # find which index
                for i, r in enumerate(rects):
                    if r.collidepoint(mx, my):
                        if i == 0:  # Oyuna Başla
                            start_game()
                        elif i == 1:  # İstatistikler
                            game_state = "stats"
                        elif i == 2:  # Ses toggle
                            settings["sound"] = not settings.get("sound", True)
                            # apply music volume
                            pygame.mixer.music.set_volume(settings["music_volume"] if settings["sound"] else 0.0)
                            save_settings()
                            menu_buttons = make_menu_buttons()
                        elif i == 3:  # Tema toggle
                            settings["theme"] = "night" if settings.get("theme","day") == "day" else "day"
                            save_settings()
                            # update menu labels
                            menu_buttons = make_menu_buttons()
                        elif i == 4:
                            save_settings()
                            save_stats()
                            pygame.quit(); sys.exit()
                        break

            elif game_state == "stats":
                # dokununca menüye dön
                reset_to_menu()

            elif game_state == "play":
                # oyun sırasında dokununca zıpla
                bird_velocity = jump_strength
                if settings.get("sound", True) and wing_sound:
                    wing_sound.play()
            elif game_state == "gameover":
                # gameover'da dokununca menüye dön
                reset_to_menu()

    # --- OYUN MANTIĞI ---
    if game_state == "play":
        bird_velocity += gravity
        bird_y += bird_velocity

        pipe_x -= pipe_speed
        if pipe_x + pipe_width < 0:
            pipe_x = WIDTH
            pipe_height = random.randint(int(HEIGHT * 0.2), int(HEIGHT * 0.7))
            score += 1
            # high score logic
            if score > high_score:
                high_score = score
                stats["best_score"] = high_score
                save_stats()

        # Arka plan kaydırma
        bg_x1 -= scroll_speed
        bg_x2 -= scroll_speed
        if bg_x1 + WIDTH < 0:
            bg_x1 = WIDTH
        if bg_x2 + WIDTH < 0:
            bg_x2 = WIDTH

        # Çarpışma kontrolü
        if check_collision():
            # çarpma sesi
            if settings.get("sound", True) and hit_sound:
                hit_sound.play()
            game_state = "gameover"
            stats["deaths"] = stats.get("deaths", 0) + 1
            stats["total_score"] = stats.get("total_score", 0) + score
            save_stats()
            # shake başlatıldı (is_shaking True already)
            shake_elapsed = 0.0

    # -------------------------
    # ÇİZİMLER (shake etkisi uygula)
    # shake offset hesapla
    offset_x = 0
    offset_y = 0
    if is_shaking:
        shake_elapsed += dt
        if shake_elapsed < shake_duration:
            offset_x = random.randint(-shake_magnitude, shake_magnitude)
            offset_y = random.randint(-shake_magnitude, shake_magnitude)
        else:
            is_shaking = False
            offset_x = 0
            offset_y = 0

    # arkaplan çizimi (scroll ile)
    # blit into a temp surface if shaking, then blit with offset
    if settings.get("theme", "day") == "day":
        bg_to_use_day = bg_day
        bg_to_use_night = bg_night
    else:
        bg_to_use_day = bg_day
        bg_to_use_night = bg_night

    # draw background twice for scrolling
    # use blit_background but with offset
    if settings.get("theme","day") == "day":
        if bg_day:
            temp = pygame.Surface((WIDTH, HEIGHT))
            temp.blit(bg_day, (bg_x1, 0))
            temp.blit(bg_day, (bg_x2, 0))
            screen.blit(temp, (offset_x, offset_y))
        else:
            screen.fill((135,206,235))
    else:
        if bg_night:
            temp = pygame.Surface((WIDTH, HEIGHT))
            temp.blit(bg_night, (bg_x1, 0))
            temp.blit(bg_night, (bg_x2, 0))
            screen.blit(temp, (offset_x, offset_y))
        else:
            screen.fill((20,24,40))

    # Oyun durumuna göre ekranda elemanlar
    if game_state == "menu":
        # başlık
        draw_text_center = lambda t,y: screen.blit(pixel_font.render(t, True, WHITE), pixel_font.render(t, True, WHITE).get_rect(center=(WIDTH//2 + offset_x, int(y + offset_y))))
        draw_text_center("Flappy Yımırta", int(HEIGHT * 0.15))
        # butonları çiz
        for label, rect in menu_buttons.items():
            # rect'leri offset ile görsel olarak taşıyoruz (butonlara tıklamada offset dikkate alınmıyor; menü shake genelde kısa)
            r = rect.move(offset_x, offset_y)
            draw_button(r, label)
        # alt bilgi
        draw_text_center = lambda t,y: screen.blit(small_font.render(t, True, WHITE), small_font.render(t, True, WHITE).get_rect(center=(WIDTH//2 + offset_x, int(y + offset_y))))
        draw_text_center("Dokunarak seçim yap", int(HEIGHT * 0.88))

    elif game_state == "stats":
        # İstatistikleri göster
        draw_text_center("İstatistikler", int(HEIGHT * 0.12))
        plays = stats.get("plays", 0)
        deaths = stats.get("deaths", 0)
        best = stats.get("best_score", 0)
        total = stats.get("total_score", 0)
        avg = int(total / plays) if plays > 0 else 0
        lines = [
            f"Oynama: {plays}",
            f"Ölüm: {deaths}",
            f"En Yüksek: {best}",
            f"Ortalama Skor: {avg}",
            "",
            "(Dokunarak geri dön)"
        ]
        for i, line in enumerate(lines):
            surf = small_font.render(line, True, WHITE)
            rect = surf.get_rect(center=(WIDTH//2 + offset_x, int(HEIGHT * 0.25 + i * 40 + offset_y)))
            screen.blit(surf, rect)

    elif game_state in ["play", "gameover"]:
        # boruları çiz
        pygame.draw.rect(screen, GREEN, (pipe_x + offset_x, 0 + offset_y, pipe_width, pipe_height))
        pygame.draw.rect(screen, GREEN, (pipe_x + offset_x, pipe_height + pipe_gap + offset_y, pipe_width, HEIGHT - (pipe_height + pipe_gap) + offset_y))

        # kuşu çiz
        screen.blit(bird_img, (bird_x + offset_x, bird_y + offset_y))

        # skor / üst bilgi
        if game_state == "play":
            s = pixel_font.render(f"Skor: {score}", True, WHITE)
            screen.blit(s, (10 + offset_x, 10 + offset_y))
        else:
            # gameover ekranı
            draw_text_center("Yımırta Kırıldı!", int(HEIGHT * 0.28))
            surf1 = pixel_font.render(f"Skor: {score}", True, WHITE)
            surf2 = pixel_font.render(f"En Yüksek: {high_score}", True, WHITE)
            screen.blit(surf1, surf1.get_rect(center=(WIDTH//2 + offset_x, int(HEIGHT * 0.45 + offset_y))))
            screen.blit(surf2, surf2.get_rect(center=(WIDTH//2 + offset_x, int(HEIGHT * 0.55 + offset_y))))
            surf3 = small_font.render("Dokunarak menüye dön", True, WHITE)
            screen.blit(surf3, surf3.get_rect(center=(WIDTH//2 + offset_x, int(HEIGHT * 0.72 + offset_y))))

    # Update ekran
    pygame.display.update()

# End main loop
pygame.quit()
