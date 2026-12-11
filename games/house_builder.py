
import csv
import math
import random
import time
from dataclasses import dataclass, field
from datetime import datetime

import pygame

if __package__:
    from . import theme
else:
    import theme

WIDTH, HEIGHT = 1000, 700
FPS = 120

BG = theme.NAVY
DARK = (35, 35, 35)
GREEN = (30, 190, 80)
RED = (220, 70, 70)
LINE = (65, 65, 65)
SELECTED = (20, 165, 80)

pygame.init()
pygame.joystick.init()

clock = pygame.time.Clock()

FONT_L = theme.ui_font(38, bold=True)
FONT_M = theme.ui_font(23, bold=True)
FONT_S = theme.ui_font(17)

BTN_X = 0
BTN_O = 1

QUESTION_COUNT = 10
TARGET_PREVIEW_SECONDS = 2.0
CLICK_TOLERANCE = 12


@dataclass
class Stats:
    correct: int = 0
    incorrect: int = 0
    solve_times: list = field(default_factory=list)

    @property
    def total(self):
        return self.correct + self.incorrect

    @property
    def accuracy(self):
        if self.total == 0:
            return 0.0
        return self.correct / self.total * 100.0

    @property
    def mean_time(self):
        if not self.solve_times:
            return 0.0
        return sum(self.solve_times) / len(self.solve_times)

    @property
    def fastest_time(self):
        if not self.solve_times:
            return 0.0
        return min(self.solve_times)


def get_screen():
    return theme.set_display((WIDTH, HEIGHT), "House Builder")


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


def point_line_distance(px, py, x1, y1, x2, y2):
    vx = x2 - x1
    vy = y2 - y1
    wx = px - x1
    wy = py - y1

    length_sq = vx * vx + vy * vy

    if length_sq == 0:
        return math.hypot(px - x1, py - y1)

    t = (wx * vx + wy * vy) / length_sq
    t = max(0.0, min(1.0, t))

    proj_x = x1 + t * vx
    proj_y = y1 + t * vy

    return math.hypot(px - proj_x, py - proj_y)


def canonical_segment(a, b):
    return tuple(sorted((a, b)))


def house_segments(points):
    """
    House uses five edges:
    roof-left, roof-right, left wall, right wall, bottom.
    """
    top, left_top, right_top, left_bottom, right_bottom = points

    return {
        canonical_segment(top, left_top),
        canonical_segment(top, right_top),
        canonical_segment(left_top, left_bottom),
        canonical_segment(right_top, right_bottom),
        canonical_segment(left_bottom, right_bottom),
    }


def generate_question():
    """
    Generate a house embedded in distracting segments.
    """
    cx = random.randint(350, 650)
    cy = random.randint(250, 370)

    half_w = random.randint(70, 105)
    wall_h = random.randint(90, 125)
    roof_h = random.randint(55, 80)

    top = (cx, cy - roof_h)
    left_top = (cx - half_w, cy)
    right_top = (cx + half_w, cy)
    left_bottom = (cx - half_w, cy + wall_h)
    right_bottom = (cx + half_w, cy + wall_h)

    house_pts = [top, left_top, right_top, left_bottom, right_bottom]
    target = house_segments(house_pts)

    segments = set(target)

    # Common anchor points around/inside the structure
    anchors = {
        top,
        left_top,
        right_top,
        left_bottom,
        right_bottom,
        (cx, cy),
        (cx, cy + wall_h),
        (cx - half_w, cy + wall_h // 2),
        (cx + half_w, cy + wall_h // 2),
        (cx - half_w // 2, cy - roof_h // 2),
        (cx + half_w // 2, cy - roof_h // 2),
        (cx - half_w // 2, cy + wall_h // 2),
        (cx + half_w // 2, cy + wall_h // 2),
    }

    anchors = list(anchors)

    # Add random external anchors
    for _ in range(8):
        anchors.append(
            (
                random.randint(220, 780),
                random.randint(160, 520)
            )
        )

    desired_total = random.randint(18, 24)

    attempts = 0

    while len(segments) < desired_total and attempts < 600:
        attempts += 1

        a, b = random.sample(anchors, 2)

        if a == b:
            continue

        seg = canonical_segment(a, b)

        if seg in segments:
            continue

        # avoid extremely short lines
        if math.dist(a, b) < 45:
            continue

        segments.add(seg)

    segment_list = list(segments)
    random.shuffle(segment_list)

    return {
        "segments": segment_list,
        "target": target,
        "house_points": house_pts,
    }


def draw_house_pattern(screen, question):
    screen.fill(BG)

    title = FONT_L.render("記住這個 House Pattern", True, theme.TEXT)
    screen.blit(
        title,
        (WIDTH // 2 - title.get_width() // 2, 75)
    )

    pts = question["house_points"]

    scale = 0.9

    cx = WIDTH // 2
    cy = HEIGHT // 2

    original_center_x = sum(p[0] for p in pts) / len(pts)
    original_center_y = sum(p[1] for p in pts) / len(pts)

    transformed = []

    for x, y in pts:
        tx = cx + (x - original_center_x) * scale
        ty = cy + (y - original_center_y) * scale
        transformed.append((int(tx), int(ty)))

    top, lt, rt, lb, rb = transformed

    for a, b in [
        (top, lt),
        (top, rt),
        (lt, lb),
        (rt, rb),
        (lb, rb),
    ]:
        theme.draw.line(screen, GREEN, a, b, 5)

    hint = FONT_S.render(
        "請記住房子的 5 條線",
        True,
        theme.MUTED
    )

    screen.blit(
        hint,
        (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 90)
    )


def draw_question(screen, question, selected_segments, q_num):
    screen.fill(BG)

    title = FONT_M.render(
        f"第 {q_num} / {QUESTION_COUNT} 題",
        True,
        theme.TEXT
    )
    screen.blit(title, (35, 25))

    counter = FONT_M.render(
        f"已選 {len(selected_segments)} / 5",
        True,
        GREEN if len(selected_segments) == 5 else theme.TEXT
    )
    screen.blit(
        counter,
        (WIDTH - counter.get_width() - 35, 25)
    )

    frame = pygame.Rect(130, 90, 740, 500)
    theme.draw.rect(screen, DARK, frame, 2)

    for seg in question["segments"]:
        (x1, y1), (x2, y2) = seg

        color = SELECTED if seg in selected_segments else LINE
        width = 5 if seg in selected_segments else 3

        theme.draw.line(
            screen,
            color,
            (x1, y1),
            (x2, y2),
            width
        )

    hint = FONT_S.render(
        "滑鼠左鍵：選取 / 取消線段    X / Enter：提交    O：暫停",
        True,
        theme.MUTED
    )

    screen.blit(
        hint,
        (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 60)
    )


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

        box = pygame.Rect(
            WIDTH // 2 - 230,
            HEIGHT // 2 - 180,
            460,
            360
        )

        theme.draw.rect(
            screen,
            theme.CHARCOAL,
            box,
            border_radius=16
        )

        theme.draw.rect(
            screen,
            DARK,
            box,
            2,
            border_radius=16
        )

        title = FONT_L.render("暫停", True, theme.TEXT)

        screen.blit(
            title,
            (
                WIDTH // 2 - title.get_width() // 2,
                HEIGHT // 2 - 135
            )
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
                theme.draw.rect(
                    screen,
                    theme.CYAN,
                    rect,
                    2,
                    border_radius=9
                )

            txt = FONT_M.render(label, True, (255, 255, 255))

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
            (
                WIDTH // 2 - hint.get_width() // 2,
                HEIGHT // 2 + 150
            )
        )

        pygame.display.flip()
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

                elif e.button == BTN_O:
                    return "continue"

                elif e.button == 11:
                    selected = (selected - 1) % len(items)

                elif e.button == 12:
                    selected = (selected + 1) % len(items)


def save_result(stats):
    path = theme.result_path("house_builder.csv")
    exists = path.exists()

    now = datetime.now()

    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)

        if not exists:
            writer.writerow([
                "date",
                "time",
                "questions",
                "correct",
                "incorrect",
                "accuracy_percent",
                "mean_solve_seconds",
                "fastest_solve_seconds",
            ])

        writer.writerow([
            now.strftime("%Y-%m-%d"),
            now.strftime("%H:%M:%S"),
            stats.total,
            stats.correct,
            stats.incorrect,
            round(stats.accuracy, 2),
            round(stats.mean_time, 3),
            round(stats.fastest_time, 3),
        ])


def result_screen(screen, stats):
    while True:
        theme.draw_menu_background(screen)

        title = FONT_L.render("House Builder - Result", True, theme.TEXT)

        screen.blit(
            title,
            (WIDTH // 2 - title.get_width() // 2, 80)
        )

        rows = [
            ("Correct", str(stats.correct)),
            ("Incorrect", str(stats.incorrect)),
            ("Accuracy", f"{stats.accuracy:.1f} %"),
            (
                "Mean Time",
                f"{stats.mean_time:.2f} s"
                if stats.solve_times else "--"
            ),
            (
                "Fastest Time",
                f"{stats.fastest_time:.2f} s"
                if stats.solve_times else "--"
            ),
        ]

        block_w = 430
        block_left = (WIDTH - block_w) // 2

        label_x = block_left + 175
        value_x = block_left + 280

        y = 220

        for label, value in rows:
            lt = FONT_M.render(label, True, theme.TEXT)
            vt = FONT_M.render(value, True, theme.TEXT)

            screen.blit(
                lt,
                (label_x - lt.get_width(), y)
            )

            screen.blit(
                vt,
                (value_x, y)
            )

            y += 60

        hint = FONT_S.render(
            "X = 再玩一次    O = 回主頁",
            True,
            theme.MUTED
        )

        screen.blit(
            hint,
            (
                WIDTH // 2 - hint.get_width() // 2,
                HEIGHT - 60
            )
        )

        pygame.display.flip()
        clock.tick(FPS)

        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if e.type == pygame.QUIT:
                return "menu"

            if is_confirm(e):
                return "again"

            if is_back(e):
                return "menu"


def play_game(screen):
    stats = Stats()

    for q_num in range(1, QUESTION_COUNT + 1):
        question = generate_question()

        # Preview phase
        preview_start = time.perf_counter()

        while True:
            draw_house_pattern(screen, question)
            pygame.display.flip()
            clock.tick(FPS)

            now = time.perf_counter()

            if now - preview_start >= TARGET_PREVIEW_SECONDS:
                break

            for e in theme.events():
                if theme.handle_display_event(e):
                    continue
                if e.type == pygame.QUIT:
                    return ("home", None)

                if is_back(e):
                    action = pause_menu(screen)

                    if action == "home":
                        return ("home", None)

                    if action == "restart":
                        return ("restart", None)

                    preview_start = time.perf_counter()

        selected_segments = set()
        solve_start = time.perf_counter()

        while True:
            draw_question(
                screen,
                question,
                selected_segments,
                q_num
            )

            pygame.display.flip()
            clock.tick(FPS)

            for e in theme.events():
                if theme.handle_display_event(e):
                    continue
                if e.type == pygame.QUIT:
                    return ("home", None)

                if is_back(e):
                    pause_start = time.perf_counter()
                    action = pause_menu(screen)
                    pause_len = time.perf_counter() - pause_start

                    solve_start += pause_len

                    if action == "home":
                        return ("home", None)

                    if action == "restart":
                        return ("restart", None)

                    if action == "continue":
                        pygame.event.clear()
                        pygame.time.delay(120)
                        continue

                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    mx, my = e.pos

                    nearest = None
                    nearest_dist = CLICK_TOLERANCE + 1

                    for seg in question["segments"]:
                        (x1, y1), (x2, y2) = seg

                        d = point_line_distance(
                            mx, my,
                            x1, y1,
                            x2, y2
                        )

                        if d < nearest_dist:
                            nearest_dist = d
                            nearest = seg

                    if nearest is not None and nearest_dist <= CLICK_TOLERANCE:
                        if nearest in selected_segments:
                            selected_segments.remove(nearest)
                        else:
                            if len(selected_segments) < 5:
                                selected_segments.add(nearest)

                if is_confirm(e):
                    if len(selected_segments) != 5:
                        continue

                    solve_time = time.perf_counter() - solve_start
                    stats.solve_times.append(solve_time)

                    if selected_segments == question["target"]:
                        stats.correct += 1
                    else:
                        stats.incorrect += 1

                    break
            else:
                continue

            break

    save_result(stats)

    return ("finished", stats)


def run():
    screen = get_screen()

    while True:
        while True:
            state, stats = play_game(screen)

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
