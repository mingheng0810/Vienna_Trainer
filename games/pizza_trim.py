
import csv
import math
import random
import time
from dataclasses import dataclass, field
from datetime import datetime

import pygame
from pygame._sdl2 import controller as sdl_controller
from pygame._sdl2.sdl2 import error as SDLError

if __package__:
    from . import difficulty, session_settings, theme, practice_report, session_record
else:
    import difficulty
    import practice_report
    import session_settings
    import theme
    import session_record

Difficulty = difficulty.Difficulty

# Unified with Vienna Trainer
WIDTH, HEIGHT = 1000, 700
FPS = 120

BG = (4, 5, 7)
GRID = (35, 39, 46)
GRID_DARK = (20, 23, 28)
GREEN = (55, 235, 110)
YELLOW = (250, 232, 90)
RED = (235, 70, 70)
ORANGE = (255, 160, 40)
AXIS_DARK = (90, 95, 105)

pygame.init()
pygame.joystick.init()

clock = pygame.time.Clock()

FONT_L = theme.ui_font(36, bold=True)
FONT_M = theme.ui_font(22, bold=True)
FONT_S = theme.rendering.system_font("consolas", 17)
FONT_XS = theme.rendering.system_font("consolas", 13)

BTN_X = 0
BTN_O = 1
BTN_SQUARE = 2

ORIGIN_X = WIDTH // 2
ORIGIN_Y = 455
CAMERA_DISTANCE = 900
TIP_ZONE_RADIUS = 18
LEVEL_TILT_LIMIT = 1.5
MAX_TILT = 45
TILT_RATE = 46
UPRIGHT_WEIGHT = 0.70
STICK_DEADZONE = 0.06
STICK_RESPONSE_EXPONENT = 0.80


def get_screen():
    return theme.set_display((WIDTH, HEIGHT), "Pizza Trim")


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def stick_response(value):
    magnitude = max(0.0, abs(value) - STICK_DEADZONE) / (1.0 - STICK_DEADZONE)
    return math.copysign(magnitude ** STICK_RESPONSE_EXPONENT, value)


def tip_in_zone(x, z):
    return math.hypot(x, z) <= TIP_ZONE_RADIUS


def rotate_point(px, py, angle_deg):
    a = math.radians(angle_deg)
    c = math.cos(a)
    s = math.sin(a)
    return px * c - py * s, px * s + py * c


@dataclass
class Stats:
    corrections: int = 0
    correction_times: list = field(default_factory=list)
    uncorrected: int = 0
    time_in_zone: float = 0.0
    time_out: float = 0.0
    time_aligned_and_level: float = 0.0
    time_upright: float = 0.0
    control_settings: dict = field(default_factory=dict)
    report_record: dict | None = field(default=None, repr=False)
    session_log: object = field(default=None, repr=False)
    was_in_zone: bool = True
    excursion_started: float | None = None

    def update(self, in_zone, dt, now, tilt):
        if abs(tilt) <= LEVEL_TILT_LIMIT:
            self.time_upright += dt
        if in_zone:
            self.time_in_zone += dt
            if abs(tilt) <= LEVEL_TILT_LIMIT:
                self.time_aligned_and_level += dt
            if not self.was_in_zone and self.excursion_started is not None:
                self.corrections += 1
                self.correction_times.append(now - self.excursion_started)
                self.excursion_started = None
        else:
            self.time_out += dt
            if self.was_in_zone:
                self.excursion_started = now
        self.was_in_zone = in_zone

    @property
    def upright_rate(self):
        total = self.time_in_zone + self.time_out
        return self.time_upright / total if total else 1.0

    @property
    def weighted_score(self):
        return 100 * (UPRIGHT_WEIGHT * self.upright_rate + (1 - UPRIGHT_WEIGHT) * self.in_zone_rate)

    @property
    def mean_correction(self):
        return (
            sum(self.correction_times) / len(self.correction_times)
            if self.correction_times else 0.0
        )

    @property
    def in_zone_rate(self):
        total = self.time_in_zone + self.time_out
        return self.time_in_zone / total if total > 0 else 1.0


class Controller:
    def __init__(self):
        self.joy = None
        self.axis_map = {"x": 0, "z": 3, "tilt": 2}
        self.gamepad = None
        self.invert = {"x": False, "z": True, "tilt": False}
        self.profile = "Keyboard"
        self.refresh()

    def refresh(self):
        if self.gamepad is not None:
            self.gamepad.quit()
        self.gamepad = None
        self.joy = None
        if not pygame.joystick.get_init():
            pygame.joystick.init()

        if pygame.joystick.get_count() > 0:
            self.joy = pygame.joystick.Joystick(0)
            self.joy.init()
            sdl_controller.init()
            if sdl_controller.is_controller(0):
                self.gamepad = sdl_controller.Controller(0)

            name = self.joy.get_name().lower()

            if "dualsense" in name or "ps5" in name:
                self.profile = "PS5 DualSense"
            elif "dualshock" in name or "ps4" in name:
                self.profile = "PS4 DualShock 4"
            elif "wireless controller" in name:
                self.profile = "PlayStation Controller"
            elif "xbox" in name or "xinput" in name:
                self.profile = "Xbox Controller"
            else:
                self.profile = "Generic Controller"
        else:
            self.joy = None
            self.profile = "Keyboard"

    def axes(self):
        try:
            return self._axes()
        except (pygame.error, SDLError):
            self.joy = None
            self.gamepad = None
            self.profile = "Disconnected / Keyboard"
            return 0.0, 0.0, 0.0

    def _axes(self):
        if self.gamepad is not None:
            if not self.gamepad.attached():
                self.refresh()
                return 0.0, 0.0, 0.0
            pygame.event.pump()
            def mapped_axis(axis):
                value = self.gamepad.get_axis(axis)
                return stick_response(value / (32768 if value < 0 else 32767))
            return (
                mapped_axis(pygame.CONTROLLER_AXIS_LEFTX),
                -mapped_axis(pygame.CONTROLLER_AXIS_RIGHTY),
                mapped_axis(pygame.CONTROLLER_AXIS_RIGHTX),
            )
        if self.joy:
            pygame.event.pump()
            raw = [
                self.joy.get_axis(i)
                for i in range(self.joy.get_numaxes())
            ]

            def axis(key):
                idx = self.axis_map[key]

                if idx >= len(raw):
                    return 0.0

                v = stick_response(raw[idx])

                if self.invert[key]:
                    v = -v

                return v

            return axis("x"), axis("z"), axis("tilt")

        keys = pygame.key.get_pressed()

        x = (
            (1 if keys[pygame.K_RIGHT] else 0)
            - (1 if keys[pygame.K_LEFT] else 0)
        )

        z = (
            (1 if keys[pygame.K_UP] else 0)
            - (1 if keys[pygame.K_DOWN] else 0)
        )

        tilt = (
            (1 if keys[pygame.K_e] else 0)
            - (1 if keys[pygame.K_q] else 0)
        )

        return float(x), float(z), float(tilt)


def save_result(stats, duration, max_force, level=Difficulty.STANDARD):
    path = theme.result_path(level.result_filename("pizza_3d_precision"))
    exists = path.exists()

    total = stats.time_in_zone + stats.time_out
    pct = stats.time_in_zone / total * 100 if total else 0
    level_pct = stats.time_aligned_and_level / total * 100 if total else 0

    now = datetime.now()

    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)

        if not exists:
            writer.writerow([
                "date", "time", "duration_seconds",
                "tip_in_zone_percent", "corrections",
                "mean_correction_seconds", "uncorrected",
                "time_in_zone", "time_out",
                "max_force_multiplier", "tip_aligned_and_level_percent",
                "upright_percent", "weighted_score", "upright_weight",
                "sensitivity", "depth_range", "repulsion_multiplier"
            ])

        writer.writerow([
            now.strftime("%Y-%m-%d"),
            now.strftime("%H:%M:%S"),
            duration,
            round(pct, 2),
            stats.corrections,
            round(stats.mean_correction, 3),
            stats.uncorrected,
            round(stats.time_in_zone, 2),
            round(stats.time_out, 2),
            round(max_force, 2),
            round(level_pct, 2),
            round(stats.upright_rate * 100, 2),
            round(stats.weighted_score, 2),
            UPRIGHT_WEIGHT,
            stats.control_settings["sensitivity"],
            stats.control_settings["depth_range"],
            stats.control_settings["repulsion"],
        ])

    stats.report_record = practice_report.make_record(stats, duration, max_force, level)


def draw_tunnel(screen):
    cx = WIDTH // 2
    horizon_y = 220
    floor_y = HEIGHT - 80

    for i in range(12):
        t = i / 11
        half_w = int(130 + t * 390)
        half_h = int(105 + t * 200)

        rect = pygame.Rect(
            cx - half_w,
            horizon_y - half_h // 2,
            half_w * 2,
            half_h * 2
        )

        theme.draw.rect(
            screen,
            GRID_DARK if i < 7 else GRID,
            rect,
            1
        )

    for k in range(-6, 7):
        theme.draw.line(
            screen,
            GRID,
            (cx + k * 35, 450),
            (cx + k * 80, floor_y),
            1
        )


def draw_fixed_reference(screen):
    theme.draw.line(
        screen,
        GREEN,
        (ORIGIN_X, ORIGIN_Y - 135),
        (ORIGIN_X, ORIGIN_Y),
        3
    )

    theme.draw.line(
        screen,
        GREEN,
        (ORIGIN_X - 28, ORIGIN_Y),
        (ORIGIN_X + 28, ORIGIN_Y),
        3
    )

    theme.draw.line(
        screen,
        AXIS_DARK,
        (ORIGIN_X, ORIGIN_Y),
        (ORIGIN_X + 32, ORIGIN_Y - 42),
        3
    )

    theme.draw.circle(screen, GREEN, (ORIGIN_X, ORIGIN_Y), 5)


def project_point(x, y, depth):
    scale = CAMERA_DISTANCE / (CAMERA_DISTANCE + depth)
    return (
        int(ORIGIN_X + x * scale),
        int(220 + (ORIGIN_Y + y - 220) * scale),
    )


def draw_dotted_fan(screen, x, z, tilt):
    # All fan vertices share depth; perspective changes both size and distance.
    arc_points = []
    for i in range(11):
        angle = math.radians(-112 + 44 * i / 10)
        arc_points.append((math.cos(angle) * 135, math.sin(angle) * 135))

    def world(point):
        rx, ry = rotate_point(*point, tilt)
        return project_point(x + rx, ry, z)

    dot_radius = max(2, round(4 * CAMERA_DISTANCE / (CAMERA_DISTANCE + z)))
    for point in arc_points:
        theme.draw.circle(screen, YELLOW, world(point), dot_radius)
    for i in range(1, 8):
        for point in (arc_points[0], arc_points[-1]):
            theme.draw.circle(screen, YELLOW,
                               world((point[0] * i / 8, point[1] * i / 8)), dot_radius)
    theme.draw.circle(screen, YELLOW, project_point(x, 0, z), dot_radius)


def draw_upright_meter(screen, tilt):
    upright = abs(tilt) <= LEVEL_TILT_LIMIT
    color = GREEN if upright else ORANGE
    theme.draw.rect(screen, theme.INK, (22, 495, 252, 139), border_radius=8)
    theme.draw.rect(screen, color, (22, 495, 252, 139), 1, border_radius=8)
    font = theme.ui_font(18, bold=True)
    screen.blit(font.render(f"直立判定 ±{LEVEL_TILT_LIMIT:g}°", True, theme.TEXT), (36, 506))
    screen.blit(font.render(f"{tilt:+.1f}°  {'直立' if upright else '傾倒'}", True, color), (36, 536))
    left, right, y = 40, 256, 589
    middle = (left + right) / 2
    half_zone = (right - left) / 2 * LEVEL_TILT_LIMIT / MAX_TILT
    theme.draw.rect(screen, GREEN, (middle - half_zone, y - 9, max(2, half_zone * 2), 18))
    theme.draw.line(screen, theme.MUTED, (left, y), (right, y), 2)
    marker = middle + clamp(tilt, -MAX_TILT, MAX_TILT) / MAX_TILT * (right - left) / 2
    theme.draw.line(screen, color, (marker, y - 13), (marker, y + 13), 3)
    for position, caption in ((36, f"-{MAX_TILT}°"), (139, "0°"), (216, f"+{MAX_TILT}°")):
        screen.blit(theme.ui_font(13).render(caption, True, theme.MUTED), (position, 607))


# The interval multiplier controls how often the drift direction changes.
PIZZA_DRIFT = {
    Difficulty.EASY: (0.75, 1.25),
    Difficulty.STANDARD: (1.0, 1.0),
    Difficulty.HARD: (1.25, 0.80),
}
DIFFICULTY_DETAILS = {
    Difficulty.EASY: "漂移較弱、變向較慢，有更多時間回正",
    Difficulty.STANDARD: "原本的擾動，依時間和表現逐步調整",
    Difficulty.HARD: "漂移較強、變向更頻繁，需要持續修正",
}


def adaptive_force(elapsed, duration, stats):
    progress = clamp(elapsed / max(duration, 1), 0, 1)
    mult = 1 + 0.85 * progress

    if elapsed >= 8:
        a = stats.weighted_score / 100

        if a >= 0.90:
            mult += 0.55
        elif a >= 0.82:
            mult += 0.38
        elif a >= 0.75:
            mult += 0.22
        elif a >= 0.65:
            mult += 0.08
        elif a < 0.50:
            mult -= 0.15

    return clamp(mult, 0.90, 2.40)


def pause_menu(screen):
    pygame.event.clear()
    pygame.time.delay(120)

    selected = 0

    items = [
        ("繼續", "continue"),
        ("重新開始", "restart"),
        ("回主頁", "home"),
    ]

    while True:
        theme.draw_menu_background(screen)

        box = pygame.Rect(WIDTH // 2 - 230, HEIGHT // 2 - 180, 460, 360)
        theme.draw.rect(screen, theme.CHARCOAL, box, border_radius=16)
        theme.draw.rect(screen, theme.TEXT, box, 1, border_radius=16)

        title = FONT_L.render("暫停", True, theme.TEXT)
        screen.blit(
            title,
            (WIDTH // 2 - title.get_width() // 2, HEIGHT // 2 - 135)
        )

        for i, (label, _) in enumerate(items):
            rect = pygame.Rect(
                WIDTH // 2 - 145,
                HEIGHT // 2 - 60 + i * 72,
                290,
                52
            )

            theme.draw.rect(
                screen,
                theme.SELECTED if i == selected else theme.CHARCOAL,
                rect,
                border_radius=9
            )

            if i == selected:
                theme.draw.rect(screen, theme.CYAN, rect, 2, border_radius=9)

            txt = FONT_M.render(label, True, theme.TEXT)
            screen.blit(
                txt,
                (
                    rect.centerx - txt.get_width() // 2,
                    rect.centery - txt.get_height() // 2
                )
            )

        hint = theme.ui_font(17
        ).render(
            "上下 = 選擇    X = 確認    O = 繼續",
            True,
            theme.MUTED
        )

        screen.blit(
            hint,
            (WIDTH // 2 - hint.get_width() // 2, HEIGHT // 2 + 150)
        )

        theme.present()
        clock.tick(60)

        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if e.type == pygame.QUIT:
                return "home"

            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_UP:
                    selected = (selected - 1) % len(items)
                elif e.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(items)
                elif e.key == pygame.K_RETURN:
                    return items[selected][1]
                elif e.key == pygame.K_ESCAPE:
                    return "continue"

            if e.type == pygame.JOYHATMOTION:
                _, hy = e.value

                if hy > 0:
                    selected = (selected - 1) % len(items)
                elif hy < 0:
                    selected = (selected + 1) % len(items)

            if e.type == pygame.JOYBUTTONDOWN:
                if e.button == BTN_X:
                    return items[selected][1]
                elif e.button == BTN_O:
                    return "continue"
                elif e.button == 11:
                    selected = (selected - 1) % len(items)
                elif e.button == 12:
                    selected = (selected + 1) % len(items)


def setup_menu(screen, previous=None):
    return session_settings.choose(screen, "Pizza 3D｜操控設定", [
        ("sensitivity", "操作靈敏度", [
            (f"{n:.2f} 倍", n) for n in (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)
        ], 4),
        ("depth_range", "深淺範圍", [
            ("較小 ±180", 180), ("中等 ±260", 260), ("較大 ±360", 360)
        ], 2),
        ("repulsion", "磁斥彈開（漸強＋脈衝）", [
            ("弱 0.5 倍", 0.5), ("標準 1.0 倍", 1.0),
            ("強 1.5 倍", 1.5), ("極強 2.0 倍", 2.0), ("挑戰 3.0 倍", 3.0)
        ], 1),
        ("minutes", "練習時間", [(f"{n} 分鐘", n) for n in range(1, 31)], 0),
    ], previous)


DEFAULT_CONTROLS = dict(sensitivity=1.5, depth_range=360, repulsion=1.0, minutes=1)


class Repulsion:
    def __init__(self, multiplier):
        self.multiplier = multiplier
        self.current = 0.45
        self.target = 0.45
        self.next_change = 0.0
        self.next_kick = 1.0
        self.kick_started = None
        self.kick_peak = 0.0

    def update(self, elapsed, duration, dt):
        if elapsed >= self.next_change:
            progress = clamp(elapsed / max(duration, 1), 0, 1)
            self.target = 0.38 + 0.30 * progress + random.uniform(0.0, 0.28)
            self.next_change = elapsed + random.uniform(0.8, 2.0)
        self.current += (self.target - self.current) * min(1.0, dt * 5)
        if elapsed >= self.next_kick:
            self.kick_started = elapsed
            self.kick_peak = random.uniform(0.45, 0.80)
            self.next_kick = elapsed + random.uniform(1.2, 2.8)
        # A brief outward kick decays in about half a second, independent of frame rate.
        pulse = 0.0
        if self.kick_started is not None:
            pulse = self.kick_peak * math.exp(-(elapsed - self.kick_started) / 0.14)
        return (self.current + pulse) * self.multiplier


def magnetic_axis(offset, release_distance):
    # Smooth at exactly zero, strong just off-center, weaker as the object moves away.
    near_center = math.tanh(offset / (release_distance * 0.08))
    falloff = 1 / (1 + (offset / release_distance) ** 2)
    return near_center * (0.25 + 0.75 * falloff)


def repulsion_axes(x, depth, tilt, depth_range, strength):
    return (
        magnetic_axis(x, 42) * strength,
        magnetic_axis(depth, depth_range * 0.25) * strength,
        magnetic_axis(tilt, 6) * strength,
    )


def run_test(screen, duration, controller, level=Difficulty.STANDARD, settings=None):
    strength, interval_scale = PIZZA_DRIFT[level]
    settings = dict(DEFAULT_CONTROLS if settings is None else settings)
    stats = Stats(control_settings=settings)
    log = stats.session_log = session_record.SessionLog("pizza", {**settings, "difficulty": level.value}, duration,
        {"version": "pizza-precision-v5", "upright_weight": UPRIGHT_WEIGHT, "level_tilt_limit_degrees": LEVEL_TILT_LIMIT,
         "tip_radius": TIP_ZONE_RADIUS, "max_tilt_degrees": MAX_TILT, "tilt_rate": TILT_RATE})
    repulsion = Repulsion(settings["repulsion"])

    start = time.perf_counter()
    last = start
    paused_total = 0.0

    x = z = tilt = 0.0

    sys_x = sys_z = sys_tilt = 0.0
    target_sys_x = target_sys_z = target_sys_tilt = 0.0

    next_change = start + 1.0
    max_force = strength
    def finish(status, elapsed):
        legacy = None
        if status == "completed":
            try:
                save_result(stats, duration, max_force, level)
                legacy = theme.result_path(level.result_filename("pizza_3d_precision"))
            except OSError:
                pass
        total_active = stats.time_in_zone + stats.time_out
        metrics = dict(weighted_score=round(stats.weighted_score, 3) if total_active else None,
                       upright_percent=round(stats.upright_rate * 100, 3) if total_active else None,
                       tip_in_zone_percent=round(stats.in_zone_rate * 100, 3) if total_active else None, corrections=stats.corrections,
                       mean_correction_seconds=round(stats.mean_correction, 4) if stats.corrections else None,
                       uncorrected=stats.uncorrected, time_in_zone=round(stats.time_in_zone, 4), time_out=round(stats.time_out, 4))
        log.finish(metrics, elapsed, status, legacy)
    controls = theme.ui_font(17).render(
        "左桿 ←→ 平移  |  右桿 ↑↓ 深淺、←→ 傾倒  |  立正 70% + 對準 30%",
        True, theme.TEXT
    )
    keyboard_hint = theme.ui_font(16).render(
        "鍵盤：←→ 平移  ↑↓ 深淺  Q / E 傾倒  Esc 暫停",
        True, theme.MUTED
    )

    while True:
        now = time.perf_counter()
        dt = min(0.05, now - last)
        last = now

        elapsed = now - start - paused_total

        if elapsed >= duration:
            finish("completed", duration)
            return ("finished", stats, max_force)

        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if e.type == pygame.QUIT:
                finish("aborted", elapsed)
                return ("home", None, None)

            if (
                e.type == pygame.KEYDOWN
                and e.key == pygame.K_ESCAPE
            ) or (
                e.type == pygame.JOYBUTTONDOWN
                and e.button == BTN_O
            ):
                pause_start = time.perf_counter()
                log.event("pause", elapsed)
                action = pause_menu(screen)
                if action == "continue":
                    pygame.event.clear()
                    pygame.time.delay(120)
                pause_len = time.perf_counter() - pause_start
                paused_total += pause_len
                log.paused += pause_len
                if action == "continue":
                    log.event("resume", elapsed)

                next_change += pause_len
                last = time.perf_counter()

                if action == "continue":
                    continue

                if action == "restart":
                    finish("restarted", elapsed)
                    return ("restart", None, None)

                if action == "home":
                    finish("aborted", elapsed)
                    return ("home", None, None)

        force = min(2.40, adaptive_force(elapsed, duration, stats) * strength)
        max_force = max(max_force, force)

        if now >= next_change:
            target_sys_x = random.uniform(-0.55, 0.55) * force
            target_sys_z = random.uniform(-0.50, 0.50) * force
            target_sys_tilt = random.uniform(-0.42, 0.42) * force

            next_change = now + random.uniform(
                max(0.55, 1.2 / force),
                max(1.2, 3.6 / force)
            ) * interval_scale

        smooth = min(1.0, dt * (1.6 + (force - 1) * 0.55))

        sys_x += (target_sys_x - sys_x) * smooth
        sys_z += (target_sys_z - sys_z) * smooth
        sys_tilt += (target_sys_tilt - sys_tilt) * smooth

        you_x, you_z, you_tilt = controller.axes()

        outward_strength = repulsion.update(elapsed, duration, dt)
        outward_x, outward_z, outward_tilt = repulsion_axes(
            x, z, tilt, settings["depth_range"], outward_strength
        )
        sensitivity = settings["sensitivity"]
        x += (sys_x + outward_x + you_x * sensitivity) * 95 * dt
        z += (sys_z + outward_z + you_z * sensitivity) * 170 * dt
        tilt += (sys_tilt + outward_tilt + you_tilt * sensitivity) * TILT_RATE * dt

        x *= 1 - 0.10 * dt
        z *= 1 - 0.10 * dt
        tilt *= 1 - 0.10 * dt

        x = clamp(x, -170, 170)
        z = clamp(z, -settings["depth_range"], settings["depth_range"])
        tilt = clamp(tilt, -MAX_TILT, MAX_TILT)

        in_zone = tip_in_zone(x, z)
        stats.update(in_zone, dt, now, tilt)
        log.state("tilt", abs(tilt) > LEVEL_TILT_LIMIT, elapsed, tilt_degrees=round(tilt, 4), limit_degrees=LEVEL_TILT_LIMIT)
        log.state("position", not in_zone, elapsed, x=round(x, 3), depth=round(z, 3), radius=TIP_ZONE_RADIUS)
        log.sample(elapsed, tilt_degrees=round(tilt, 4), x=round(x, 3), depth=round(z, 3),
                   upright=abs(tilt) <= LEVEL_TILT_LIMIT, in_zone=in_zone)

        screen.fill(BG)
        draw_tunnel(screen)
        draw_fixed_reference(screen)
        theme.draw.circle(
            screen, GREEN if in_zone else ORANGE,
            (ORIGIN_X, ORIGIN_Y), TIP_ZONE_RADIUS, 1
        )
        draw_dotted_fan(screen, x, z, tilt)
        draw_upright_meter(screen, tilt)
        screen.blit(controls, (35, 20))
        screen.blit(keyboard_hint, (35, 48))
        status = theme.ui_font(20).render(
            f"靈敏 {sensitivity:g}x  斥力 {outward_strength:.2f}  傾倒 {tilt:+.1f}°  深度 {z:+.0f}  直立 ±{LEVEL_TILT_LIMIT:g}°",
            True, GREEN if abs(tilt) <= LEVEL_TILT_LIMIT else ORANGE
        )
        screen.blit(status, (35, HEIGHT - 45))

        theme.present()
        clock.tick(FPS)


def result_screen(screen, stats, max_force, level=Difficulty.STANDARD):
    total = stats.time_in_zone + stats.time_out
    pct = stats.time_in_zone / total * 100 if total else 0
    level_pct = stats.time_aligned_and_level / total * 100 if total else 0
    record = stats.report_record
    report_status = "完成後會自動儲存 ZIP 報告"
    pending_export = record is not None
    folder_button = pygame.Rect(290, 585, 190, 36)
    export_button = pygame.Rect(510, 585, 200, 36)
    report_font = theme.ui_font(17)

    while True:
        theme.draw_menu_background(screen)

        title = FONT_L.render("PIZZA RESULT", True, theme.TEXT)
        screen.blit(
            title,
            (WIDTH // 2 - title.get_width() // 2, 80)
        )

        difficulty.draw_result_level(screen, FONT_M, level, 145)
        rows = [
            ("加權總分（立正 70%）", f"{stats.weighted_score:.1f}"),
            (f"立正時間比例（±{LEVEL_TILT_LIMIT:g}°）", f"{stats.upright_rate * 100:.1f} %"),
            ("位置對準率（30%）", f"{pct:.1f} %"),
            ("尖端對準且平穩", f"{level_pct:.1f} %"),
            ("Corrections", str(stats.corrections)),
            ("Mean correction", f"{stats.mean_correction:.2f} s"),
            ("Max force", f"{max_force:.2f}x"),
        ]

        y = 190

        for label, value in rows:
            lt = FONT_M.render(label, True, theme.TEXT)
            vt = FONT_M.render(value, True, theme.TEXT)

            screen.blit(
                lt,
                (WIDTH // 2 - 300, y)
            )

            screen.blit(
                vt,
                (WIDTH // 2 + 80, y)
            )

            y += 49

        hint = theme.ui_font(18).render(
            "Enter / X 再玩    Esc / O 主頁    F / □ 報告資料夾    R 重新匯出",
            True,
            theme.MUTED
        )

        screen.blit(
            hint,
            (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 55)
        )

        for rect, label in ((folder_button, "開啟報告資料夾"), (export_button, "重新匯出本局報告")):
            theme.draw.rect(screen, theme.CHARCOAL, rect, border_radius=6)
            theme.draw.rect(screen, theme.BORDER, rect, 1, border_radius=6)
            text = report_font.render(label, True, theme.TEXT)
            screen.blit(text, text.get_rect(center=rect.center))
        status = report_font.render(report_status, True, theme.MUTED)
        screen.blit(status, status.get_rect(center=(WIDTH // 2, 565)))

        session_record.draw_controls(screen, stats.session_log, y=523, show_status=False)
        if stats.session_log:
            stats.session_log.capture(screen)
        theme.present()
        if pending_export:
            try:
                practice_report.export_report(record, screen)
                report_status = "ZIP 報告已儲存至 results / reports，可直接傳給 ChatGPT"
            except (OSError, ValueError, pygame.error):
                report_status = "報告儲存失敗，請檢查資料夾權限後按 R 重試"
            pending_export = False
        clock.tick(FPS)

        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if session_record.handle_event(e, stats.session_log, y=523, report_only=True):
                continue
            if e.type == pygame.QUIT:
                return "menu"

            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_r:
                    pending_export = record is not None
                elif e.key == pygame.K_f:
                    try:
                        practice_report.open_report_folder()
                    except OSError:
                        report_status = "無法開啟資料夾，請手動開啟 results / reports"
                elif e.key == pygame.K_RETURN:
                    return "again"
                elif e.key == pygame.K_ESCAPE:
                    return "menu"

            if e.type == pygame.JOYBUTTONDOWN:
                if e.button == BTN_X:
                    return "again"
                elif e.button == BTN_O:
                    return "menu"
                elif e.button == BTN_SQUARE:
                    try:
                        practice_report.open_report_folder()
                    except OSError:
                        report_status = "無法開啟資料夾，請手動開啟 results / reports"

            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if export_button.collidepoint(e.pos):
                    pending_export = record is not None
                elif folder_button.collidepoint(e.pos):
                    try:
                        practice_report.open_report_folder()
                    except OSError:
                        report_status = "無法開啟資料夾，請手動開啟 results / reports"


def run():
    screen = get_screen()
    controller = Controller()
    level = difficulty.choose(screen, "Pizza 3D", DIFFICULTY_DETAILS)
    if level is None:
        return

    settings = None
    while True:
        settings = setup_menu(screen, settings)

        if settings is None:
            return

        duration = settings["minutes"] * 60
        while True:
            state, stats, max_force = run_test(
                screen,
                duration,
                controller,
                level,
                settings
            )

            if state == "restart":
                continue

            if state == "home":
                return

            break

        action = result_screen(screen, stats, max_force, level)

        if action == "again":
            continue

        return


if __name__ == "__main__":
    run()
