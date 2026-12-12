
import csv
import random
import time
from dataclasses import dataclass, field
from datetime import datetime

import pygame

if __package__:
    from . import theme, session_record, session_settings, response_input
else:
    import theme
    import session_record
    import session_settings
    import response_input

WIDTH, HEIGHT = 1000, 700
FPS = 120

BG = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (235, 70, 70)

pygame.init()
pygame.joystick.init()

clock = pygame.time.Clock()

FONT_L = theme.ui_font(40, bold=True)
FONT_M = theme.ui_font(24, bold=True)
FONT_S = theme.ui_font(18)

BTN_X = 0
BTN_O = 1
BTN_SQUARE = 2

FIELD_W = 560
FIELD_H = 420
FIELD_LEFT = (WIDTH - FIELD_W) // 2
FIELD_TOP = (HEIGHT - FIELD_H) // 2

COLS = 9
ROWS = 7
CELL_X = FIELD_W / (COLS - 1)
CELL_Y = FIELD_H / (ROWS - 1)

ALL_POSITIONS = [(c, r) for r in range(ROWS) for c in range(COLS)]


def get_screen():
    return theme.set_display((WIDTH, HEIGHT), "Signal Detection")


def pos_to_xy(pos):
    c, r = pos
    return (
        int(FIELD_LEFT + c * CELL_X),
        int(FIELD_TOP + r * CELL_Y)
    )


@dataclass
class Stats:
    hits: int = 0
    misses: int = 0
    false_alarms: int = 0
    reaction_times: list = field(default_factory=list)
    session_log: object = field(default=None, repr=False)
    input_metrics: dict = field(default_factory=dict)

    @property
    def total_targets(self):
        return self.hits + self.misses

    @property
    def hit_rate(self):
        return (
            self.hits / self.total_targets * 100.0
            if self.total_targets else 0.0
        )

    @property
    def mean_rt(self):
        return (
            sum(self.reaction_times) / len(self.reaction_times)
            if self.reaction_times else 0.0
        )

    @property
    def fastest_rt(self):
        return min(self.reaction_times) if self.reaction_times else 0.0


class Controller:
    def __init__(self):
        self.joy = None
        self.refresh()

    def refresh(self):
        self.joy = None
        if not pygame.joystick.get_init():
            pygame.joystick.init()
        if pygame.joystick.get_count() > 0:
            self.joy = pygame.joystick.Joystick(0)
            self.joy.init()
        else:
            self.joy = None

    def left_y(self):
        try:
            if not self.joy or self.joy.get_numaxes() < 2:
                return 0.0
            pygame.event.pump()
            return self.joy.get_axis(1)
        except pygame.error:
            self.joy = None
            return 0.0


def is_confirm(event):
    return (
        event.type == pygame.KEYDOWN
        and event.key in (pygame.K_RETURN, pygame.K_SPACE)
    ) or (
        event.type == pygame.JOYBUTTONDOWN
        and event.button == BTN_X
    )


def is_back(event):
    return (
        event.type == pygame.KEYDOWN
        and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE)
    ) or (
        event.type == pygame.JOYBUTTONDOWN
        and event.button == BTN_O
    )


def save_result(stats, duration):
    path = theme.result_path("signal_detection.csv")
    exists = path.exists()
    now = datetime.now()

    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)

        if not exists:
            writer.writerow([
                "date", "time", "duration_seconds",
                "hits", "misses", "false_alarms",
                "hit_rate_percent",
                "mean_reaction_seconds",
                "fastest_reaction_seconds",
            ])

        writer.writerow([
            now.strftime("%Y-%m-%d"),
            now.strftime("%H:%M:%S"),
            duration,
            stats.hits,
            stats.misses,
            stats.false_alarms,
            round(stats.hit_rate, 2),
            round(stats.mean_rt, 3),
            round(stats.fastest_rt, 3),
        ])


SQUARES = []

for r in range(ROWS - 1):
    for c in range(COLS - 1):
        SQUARES.append({
            (c, r),
            (c + 1, r),
            (c, r + 1),
            (c + 1, r + 1),
        })


def square_count(points):
    return sum(square.issubset(points) for square in SQUARES)


def has_square(points):
    return square_count(points) > 0


def create_initial_points():
    points = set()

    while len(points) < 21:
        p = random.choice(ALL_POSITIONS)

        if p in points:
            continue

        test = set(points)
        test.add(p)

        if not has_square(test):
            points.add(p)

    return points


def choose_single_move(points, force_target=False):
    pts = set(points)

    if force_target:
        candidates = list(SQUARES)
        random.shuffle(candidates)

        for sq in candidates:
            missing = list(sq - pts)

            if len(missing) != 1:
                continue

            new_point = missing[0]

            removable = list(pts - sq)
            random.shuffle(removable)

            for old_point in removable:
                test = set(pts)
                test.remove(old_point)

                if new_point in test:
                    continue

                test.add(new_point)

                # Exactly one 2x2 target; exclude overlapping 3x2 / 2x3 blocks.
                if square_count(test) == 1:
                    return test, True

    old_points = list(pts)
    random.shuffle(old_points)

    empty = list(set(ALL_POSITIONS) - pts)
    random.shuffle(empty)

    for old_point in old_points:
        for new_point in empty:
            test = set(pts)
            test.remove(old_point)
            test.add(new_point)

            if not has_square(test):
                return test, False

    return pts, False


def next_pattern(points, missing=None, force_target=False):
    """Use one visual update per interval, including disappearance/refill."""
    if missing is not None:
        candidates = list(set(ALL_POSITIONS) - points - {missing})
        random.shuffle(candidates)
        for position in candidates:
            test = points | {position}
            if not has_square(test):
                return test, False, None
        # The sparse grid always has valid alternatives; never flash in place.
        raise RuntimeError("No alternate refill position")
    if not force_target and not has_square(points) and random.random() < 0.15:
        removed = random.choice(sorted(points))
        return points - {removed}, False, removed
    updated, target = choose_single_move(points, force_target)
    if updated == points:
        removed = random.choice(sorted(points))
        return points - {removed}, False, removed
    return updated, target, None


def draw_points(screen, points, light_background=False):
    screen.fill(WHITE if light_background else BG)

    for p in points:
        x, y = pos_to_xy(p)
        theme.draw.circle(screen, BG if light_background else WHITE, (x, y), 4)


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
        theme.draw.rect(screen, WHITE, box, 1, border_radius=16)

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

        hint = FONT_S.render(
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
                elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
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
                if e.button == BTN_O:
                    return "continue"
                if e.button == 11:
                    selected = (selected - 1) % len(items)
                elif e.button == 12:
                    selected = (selected + 1) % len(items)


def intro_screen(screen):
    while True:
        theme.draw_menu_background(screen)

        title = FONT_L.render("Signal Detection", True, theme.TEXT)
        screen.blit(
            title,
            (WIDTH // 2 - title.get_width() // 2, 105)
        )

        lines = [
            "畫面通常有 21 個點，偶爾只消失 1 個，之後換位置補回。",
            "可選黑白底色、固定慢速或隨機節奏；目標維持同樣節奏。",
            "形成正方形時，按空白鍵 / Enter / 手把 X，隨即放開。",
        ]

        y = 245

        for line in lines:
            t = FONT_S.render(line, True, theme.TEXT)
            screen.blit(t, (WIDTH // 2 - t.get_width() // 2, y))
            y += 52

        control = FONT_M.render(
            "空白鍵 / Enter 繼續　Esc 返回",
            True,
            theme.CYAN
        )
        screen.blit(
            control,
            (WIDTH // 2 - control.get_width() // 2, 490)
        )

        theme.present()
        clock.tick(FPS)

        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if e.type == pygame.QUIT:
                return False

            if is_confirm(e):
                return True

            if is_back(e):
                return False


MOVE_RANGES = {
    "steady": (1.5, 1.5),
    "slower": (2.0, 2.0),
    "very_slow": (2.5, 2.5),
    "random": (1.2, 2.2),
    "random_slow": (1.5, 3.0),
}


def move_interval(settings):
    low, high = MOVE_RANGES[settings.get("move_mode", "steady")]
    return random.uniform(low, high)


def setup_menu(screen, controller, previous=None):
    return session_settings.choose(screen, "找正方形｜練習設定", [
        ("minutes", "練習時間", [(f"{n} 分鐘", n) for n in range(1, 31)], 29),
        ("light_background", "畫面配色", [("黑底白點", False), ("白底黑點", True)], 0),
        ("move_mode", "點位變換節奏", [("固定 1.5 秒（預設）", "steady"),
            ("固定 2.0 秒", "slower"), ("固定 2.5 秒", "very_slow"), ("隨機 1.2～2.2 秒", "random"),
            ("隨機慢速 1.5～3.0 秒", "random_slow")], 0),
    ], previous, controller)


def run_session(screen, duration, settings=None):
    settings = dict(settings or {"minutes": duration / 60, "light_background": False})
    light_background = settings.get("light_background", False)
    settings.setdefault("move_mode", "steady")
    stats = Stats()
    log = stats.session_log = session_record.SessionLog("signal_detection", {"duration_seconds": duration, "response_window": "until_next_scheduled_change", "disappearance_probability": 0.15,
                          "minutes": settings["minutes"], "light_background": light_background,
                          "move_mode": settings["move_mode"],
                          "move_interval_range_seconds": MOVE_RANGES[settings["move_mode"]]}, duration,
                                                      {"version": "signal-hold-v4", **response_input.SCORING})
    inputs=response_input.ResponseInput(log)
    points = create_initial_points()
    missing_point = None

    start = time.perf_counter()
    paused_total = 0.0

    next_move = start + move_interval(settings)
    next_target_attempt = start + random.uniform(5.0, 9.0)

    target_active = False
    target_started = None
    target_deadline = None
    target_id = None
    stimulus_active_time = None

    def finish(status, elapsed):
        inputs.close(elapsed,'session_end' if status=='completed' else status)
        stats.input_metrics=inputs.metrics(stats)
        legacy = None
        if status == "completed":
            try:
                save_result(stats, duration)
                legacy = theme.result_path("signal_detection.csv")
            except OSError:
                pass
        metrics = session_record.detection_metrics(stats)
        metrics["pending_targets"] = int(target_active) if status != "completed" else 0
        log.finish(metrics, elapsed, status, legacy,details={'inputs':inputs.records})

    while True:
        now = time.perf_counter()
        elapsed = now - start - paused_total

        if elapsed >= duration:
            if target_active:
                stats.misses += 1
                log.event("miss", duration, target_id=target_id, stimulus_seconds=stimulus_active_time, reason="session_end")

            finish("completed", duration)
            return ("finished", stats)

        if target_active and now >= target_deadline:
            stats.misses += 1
            log.event("miss", elapsed, target_id=target_id,
                      stimulus_seconds=stimulus_active_time, reason="response_timeout")
            target_active = False
            target_started = None
            target_deadline = None
            next_target_attempt = now + random.uniform(5.0, 9.0)

        if now >= next_move:
            force_target = now >= next_target_attempt and not has_square(points)
            points, produced_target, missing_point = next_pattern(points, missing_point, force_target)
            interval = move_interval(settings)
            next_move = now + interval
            log.event("pattern_change", elapsed, points=[list(p) for p in sorted(points)],
                      point_count=len(points), next_interval_seconds=interval)
            if produced_target:
                target_active = True
                target_started = now
                target_deadline = next_move
                stimulus_active_time = elapsed
                target_id = log.event("target", elapsed, response_window_seconds=interval,
                                      points=[list(point) for point in sorted(points)])["event_id"]

        for e in theme.events():
            response=inputs.handle(e,elapsed)
            if theme.handle_display_event(e):
                continue
            if e.type == pygame.QUIT:
                finish("aborted", elapsed)
                return ("home", None)

            if is_back(e):
                inputs.close(elapsed,'pause')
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

                # Shift all real-time deadlines forward by pause length
                next_move += pause_len
                next_target_attempt += pause_len

                if target_deadline is not None:
                    target_deadline += pause_len

                if target_started is not None:
                    target_started += pause_len

                if action == "continue":
                    continue

                if action == "restart":
                    finish("restarted", elapsed)
                    return ("restart", None)

                if action == "home":
                    finish("aborted", elapsed)
                    return ("home", None)

            if response:
                if target_active:
                    rt = now - target_started

                    stats.hits += 1
                    stats.reaction_times.append(rt)
                    log.event("correct", elapsed, target_id=target_id, stimulus_seconds=stimulus_active_time, reaction_seconds=rt,press_id=inputs.last_press_id)

                    target_active = False
                    target_started = None
                    target_deadline = None

                    # A response never changes the picture or its next deadline.
                    next_target_attempt = now + random.uniform(5.0, 9.0)

                else:
                    stats.false_alarms += 1
                    log.event("false_alarm", elapsed, reason="no_active_square",press_id=inputs.last_press_id)

        draw_points(screen, points, light_background)
        hint=FONT_S.render('Space / Enter 作答後放開　Esc 暫停｜長按超過0.3秒扣練習分數',True,(50,50,50) if light_background else theme.MUTED)
        screen.blit(hint,hint.get_rect(center=(500,655)))
        theme.present()
        clock.tick(FPS)


def draw_current_curves(screen, log):
    if log is None:
        return
    buckets = {}
    for event in log.events:
        kind = event["kind"]
        if kind not in ("correct", "miss", "false_alarm"):
            continue
        bucket = int(event["time_seconds"] // 60)
        row = buckets.setdefault(bucket, [0, 0, []])
        row[0] += kind == "correct"
        row[1] += 1
        if kind == "correct":
            row[2].append(event["reaction_seconds"] * 1000)
    accuracy = [(m + 0.5, row[0] / row[1] * 100) for m, row in sorted(buckets.items())]
    reaction = [(m + 0.5, sum(row[2]) / len(row[2])) for m, row in sorted(buckets.items()) if row[2]]
    duration = log.record["duration_seconds"] if log.record else 60
    for x, title, values, maximum in ((95, "當局每分鐘正確作答占比 %", accuracy, 100),
                                       (525, "當局每分鐘平均反應時間 ms", reaction, max([v for _, v in reaction] or [1000]))):
        label = FONT_S.render(title, True, theme.CYAN)
        screen.blit(label, (x, 427))
        left, top, width, height = x + 35, 461, 325, 61
        theme.draw.line(screen, theme.MUTED, (left, top), (left, top + height))
        theme.draw.line(screen, theme.MUTED, (left, top + height), (left + width, top + height))
        for value, y in ((maximum, top - 8), (0, top + height - 8)):
            screen.blit(theme.ui_font(12).render(f"{value:.0f}", True, theme.MUTED), (x, y))
        plotted = [(left + min(minute, duration / 60) / max(1, duration / 60) * width,
                    top + height - value / max(1, maximum) * height) for minute, value in values]
        if len(plotted) > 1:
            theme.draw.lines(screen, theme.CYAN, False, plotted, 2)
        for point in plotted:
            theme.draw.circle(screen, theme.CYAN, point, 3)
        if not values:
            screen.blit(theme.ui_font(14).render("本局尚無資料", True, theme.MUTED), (left + 85, top + 15))
        screen.blit(theme.ui_font(12).render(f"0                 有效時間（分鐘）                 {duration / 60:.1f}", True, theme.MUTED), (left, 528))


def result_screen(screen, stats):
    while True:
        theme.draw_menu_background(screen)

        title = FONT_L.render("Signal Detection - Result", True, theme.TEXT)
        screen.blit(
            title,
            (WIDTH // 2 - title.get_width() // 2, 75)
        )

        if stats.session_log:
            settings = stats.session_log.config
            mode = "白底黑點" if settings.get("light_background") else "黑底白點"
            label = FONT_S.render(f"{settings['minutes']:g} 分鐘｜{mode}", True, theme.CYAN)
            screen.blit(label, label.get_rect(center=(WIDTH // 2, 145)))

        rows = [
            ("練習分數",f"{stats.input_metrics.get('training_score',0):.1f} / 100"),
            ("平均按住",f"{stats.input_metrics['mean_hold_seconds']*1000:.0f} ms" if stats.input_metrics.get('mean_hold_seconds') is not None else "--"),
            ("Hit", str(stats.hits)),
            ("Miss", str(stats.misses)),
            ("False Alarm", str(stats.false_alarms)),
            ("Hit Rate", f"{stats.hit_rate:.1f} %"),
            (
                "Mean RT",
                f"{stats.mean_rt * 1000:.0f} ms"
                if stats.reaction_times else "--"
            ),
            (
                "Fastest RT",
                f"{stats.fastest_rt * 1000:.0f} ms"
                if stats.reaction_times else "--"
            ),
        ]

        block_w = 440
        block_left = (WIDTH - block_w) // 2
        label_x = block_left + 170
        value_x = block_left + 275

        y = 175

        for label, value in rows:
            lt = FONT_M.render(label, True, theme.TEXT)
            vt = FONT_M.render(value, True, theme.TEXT)

            screen.blit(lt, (label_x - lt.get_width(), y))
            screen.blit(vt, (value_x, y))
            y += 29

        hint = FONT_S.render(
            "空白鍵 / Enter 再玩一次　Esc 回主頁",
            True,
            theme.MUTED
        )

        screen.blit(
            hint,
            (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 55)
        )

        draw_current_curves(screen, stats.session_log)
        session_record.draw_controls(screen, stats.session_log)
        if stats.session_log:
            stats.session_log.capture(screen)
        theme.present()
        clock.tick(FPS)

        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if session_record.handle_event(e, stats.session_log):
                continue
            if e.type == pygame.QUIT:
                return "menu"

            if is_confirm(e):
                return "again"

            if is_back(e):
                return "menu"


def run():
    screen = get_screen()
    controller = Controller()

    if not intro_screen(screen):
        return

    settings = None
    while True:
        settings = setup_menu(screen, controller, settings)

        if settings is None:
            return

        while True:
            state, stats = run_session(screen, settings["minutes"] * 60, settings)

            if state == "restart":
                continue

            if state == "home":
                return

            if state == "finished":
                break

        action = result_screen(screen, stats)

        if action == "again":
            continue

        return


if __name__ == "__main__":
    run()
