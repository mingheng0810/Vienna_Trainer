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

LINE = (235, 235, 235)
SELECTED = (40, 225, 100)

GREEN = (40, 220, 90)




pygame.init()
pygame.joystick.init()

clock = pygame.time.Clock()


FONT_L = theme.ui_font(36,
    bold=True
)

FONT_M = theme.ui_font(22,
    bold=True
)

FONT_S = theme.ui_font(17
)


BTN_X = 0
BTN_O = 1


QUESTION_COUNT = 10

CLICK_TOLERANCE = 12


@dataclass
class Stats:

    correct: int = 0

    incorrect: int = 0

    solve_times: list = field(
        default_factory=list
    )

    @property
    def total(self):

        return (
            self.correct
            +
            self.incorrect
        )

    @property
    def accuracy(self):

        if self.total == 0:
            return 0.0

        return (
            self.correct
            /
            self.total
            *
            100
        )

    @property
    def mean_time(self):

        if not self.solve_times:
            return 0.0

        return (
            sum(self.solve_times)
            /
            len(self.solve_times)
        )

    @property
    def fastest_time(self):

        if not self.solve_times:
            return 0.0

        return min(
            self.solve_times
        )


def get_screen():
    return theme.set_display((WIDTH, HEIGHT), "GESTA")


def is_confirm(event):

    return (

        event.type == pygame.KEYDOWN

        and

        event.key in (
            pygame.K_RETURN,
            pygame.K_SPACE
        )

    ) or (

        event.type
        ==
        pygame.JOYBUTTONDOWN

        and

        event.button
        ==
        BTN_X
    )


def is_back(event):

    return (

        event.type == pygame.KEYDOWN

        and

        event.key in (
            pygame.K_ESCAPE,
            pygame.K_BACKSPACE
        )

    ) or (

        event.type
        ==
        pygame.JOYBUTTONDOWN

        and

        event.button
        ==
        BTN_O
    )


def canon(a, b):

    a = (
        int(round(a[0])),
        int(round(a[1]))
    )

    b = (
        int(round(b[0])),
        int(round(b[1]))
    )

    return tuple(
        sorted(
            (
                a,
                b
            )
        )
    )


def add_polygon_segments(
    store,
    points
):

    for i in range(
        len(points)
    ):

        a = points[i]

        b = points[
            (i + 1)
            %
            len(points)
        ]

        store.add(
            canon(
                a,
                b
            )
        )


def dist_to_segment(
    px,
    py,
    a,
    b
):

    x1, y1 = a
    x2, y2 = b

    vx = x2 - x1
    vy = y2 - y1

    wx = px - x1
    wy = py - y1

    length_sq = (
        vx * vx
        +
        vy * vy
    )

    if length_sq == 0:

        return math.hypot(
            px - x1,
            py - y1
        )

    t = (
        wx * vx
        +
        wy * vy
    ) / length_sq

    t = max(
        0.0,
        min(
            1.0,
            t
        )
    )

    qx = (
        x1
        +
        t * vx
    )

    qy = (
        y1
        +
        t * vy
    )

    return math.hypot(
        px - qx,
        py - qy
    )


def square_on_side(
    p1,
    p2,
    side_sign
):

    """
    用 p1-p2 當正方形其中一邊。

    side_sign = 1 或 -1
    控制正方形往哪側延伸。

    因為使用原邊的垂直向量，
    所以四邊長一定相等，
    角度也一定是 90 度。
    """

    x1, y1 = p1
    x2, y2 = p2

    dx = x2 - x1
    dy = y2 - y1

    perpendicular_x = (
        -dy
        *
        side_sign
    )

    perpendicular_y = (
        dx
        *
        side_sign
    )

    p3 = (
        x2
        +
        perpendicular_x,

        y2
        +
        perpendicular_y
    )

    p4 = (
        x1
        +
        perpendicular_x,

        y1
        +
        perpendicular_y
    )

    return [
        p1,
        p2,
        p3,
        p4
    ]


def generate_question():

    """
    題目核心：

    中央：
        一個規則正方形

    左上：
        一個正方形，
        精準共用房子左屋頂邊

    右上：
        一個正方形，
        精準共用房子右屋頂邊

    下方：
        一個正方形，
        精準共用房子底邊

    所有共享頂點
    都是真的同一個座標。
    """

    side = random.randint(
        120,
        155
    )

    cx = random.randint(
        440,
        560
    )

    top_y = random.randint(
        245,
        285
    )

    # -------------------------
    # 房子中央正方形
    # -------------------------

    B = (
        cx - side / 2,
        top_y
    )

    C = (
        cx + side / 2,
        top_y
    )

    D = (
        cx - side / 2,
        top_y + side
    )

    E = (
        cx + side / 2,
        top_y + side
    )

    # -------------------------
    # 屋頂頂點
    # -------------------------

    roof_height = (
        side
        *
        random.uniform(
            0.68,
            0.85
        )
    )

    A = (
        cx,
        top_y
        -
        roof_height
    )

    # -------------------------
    # 正確房子五條邊
    # -------------------------

    target = {

        canon(
            A,
            B
        ),

        canon(
            A,
            C
        ),

        canon(
            B,
            D
        ),

        canon(
            C,
            E
        ),

        canon(
            D,
            E
        ),
    }

    segments = set()

    # -------------------------
    # 中間正方形
    # -------------------------

    center_square = [
        B,
        C,
        E,
        D
    ]

    add_polygon_segments(
        segments,
        center_square
    )

    # -------------------------
    # 左上正方形
    # 共用 A-B
    # -------------------------

    left_a = square_on_side(
        A,
        B,
        -1
    )

    left_b = square_on_side(
        A,
        B,
        1
    )

    left_square = min(

        [
            left_a,
            left_b
        ],

        key=lambda pts:
        sum(
            p[0]
            for p in pts
        )
    )

    add_polygon_segments(
        segments,
        left_square
    )

    # -------------------------
    # 右上正方形
    # 共用 A-C
    # -------------------------

    right_a = square_on_side(
        A,
        C,
        -1
    )

    right_b = square_on_side(
        A,
        C,
        1
    )

    right_square = max(

        [
            right_a,
            right_b
        ],

        key=lambda pts:
        sum(
            p[0]
            for p in pts
        )
    )

    add_polygon_segments(
        segments,
        right_square
    )

    # -------------------------
    # 下方正方形
    # 共用 D-E
    # -------------------------

    lower_a = square_on_side(
        D,
        E,
        -1
    )

    lower_b = square_on_side(
        D,
        E,
        1
    )

    lower_square = max(

        [
            lower_a,
            lower_b
        ],

        key=lambda pts:
        sum(
            p[1]
            for p in pts
        )
    )

    add_polygon_segments(
        segments,
        lower_square
    )

    # -------------------------
    # 額外規則正方形
    # 頂點對頂點
    # -------------------------

    if random.random() < 0.55:

        anchor = random.choice(
            [
                left_square[2],
                right_square[2],
                lower_square[2]
            ]
        )

        extra_size = random.randint(
            70,
            100
        )

        angle = random.choice(
            [
                0,
                45
            ]
        )

        half = (
            extra_size
            /
            2
        )

        raw = [
            (-half, -half),
            (half, -half),
            (half, half),
            (-half, half)
        ]

        rad = math.radians(
            angle
        )

        ca = math.cos(
            rad
        )

        sa = math.sin(
            rad
        )

        pts = []

        for x, y in raw:

            rx = (
                x * ca
                -
                y * sa
            )

            ry = (
                x * sa
                +
                y * ca
            )

            pts.append(
                (
                    rx,
                    ry
                )
            )

        # 第一個頂點精準接到 anchor
        dx = (
            anchor[0]
            -
            pts[0][0]
        )

        dy = (
            anchor[1]
            -
            pts[0][1]
        )

        pts = [

            (
                x + dx,
                y + dy
            )

            for x, y
            in pts
        ]

        add_polygon_segments(
            segments,
            pts
        )

    # -------------------------
    # 只保留畫面內的圖形
    # -------------------------

    cleaned = set()

    for segment in segments:

        inside = True

        for x, y in segment:

            if not (
                80 <= x <= 920
                and
                85 <= y <= 580
            ):

                inside = False
                break

        if inside:

            cleaned.add(
                segment
            )

    # 保證答案一定存在
    cleaned |= target

    segment_list = list(
        cleaned
    )

    random.shuffle(
        segment_list
    )

    return {

        "segments":
        segment_list,

        "target":
        target,

        "house":
        [
            A,
            B,
            C,
            D,
            E
        ]
    }


def draw_preview(
    screen,
    question
):

    screen.fill(
        BG
    )

    title = FONT_L.render(
        "記住 House Pattern",
        True,
        theme.TEXT
    )

    screen.blit(

        title,

        (
            WIDTH // 2
            -
            title.get_width() // 2,

            65
        )
    )

    A, B, C, D, E = (
        question["house"]
    )

    points = [
        A,
        B,
        C,
        D,
        E
    ]

    min_x = min(
        p[0]
        for p in points
    )

    max_x = max(
        p[0]
        for p in points
    )

    min_y = min(
        p[1]
        for p in points
    )

    max_y = max(
        p[1]
        for p in points
    )

    width = (
        max_x
        -
        min_x
    )

    height = (
        max_y
        -
        min_y
    )

    scale = min(
        250 / max(width, 1),
        270 / max(height, 1)
    )

    def transform(p):

        x = (

            WIDTH / 2

            +

            (
                p[0]
                -
                (min_x + max_x) / 2
            )
            *
            scale
        )

        y = (

            HEIGHT / 2

            +

            (
                p[1]
                -
                (min_y + max_y) / 2
            )
            *
            scale
        )

        return (
            int(x),
            int(y)
        )

    A2 = transform(A)
    B2 = transform(B)
    C2 = transform(C)
    D2 = transform(D)
    E2 = transform(E)

    for p1, p2 in [

        (A2, B2),
        (A2, C2),

        (B2, D2),
        (C2, E2),

        (D2, E2)
    ]:

        theme.draw.line(
            screen,
            GREEN,
            p1,
            p2,
            5
        )

    hint = FONT_S.render(
        "找出這 5 條線",
        True,
        theme.MUTED
    )

    screen.blit(

        hint,

        (
            WIDTH // 2
            -
            hint.get_width() // 2,

            HEIGHT - 70
        )
    )


def draw_question(
    screen,
    question,
    selected_segments,
    question_number
):

    screen.fill(
        BG
    )

    title = FONT_M.render(

        f"第 {question_number} / {QUESTION_COUNT} 題",

        True,
        theme.TEXT
    )

    screen.blit(
        title,
        (25, 20)
    )

    count = FONT_M.render(

        f"已選 {len(selected_segments)} / 5",

        True,
        theme.TEXT
    )

    screen.blit(

        count,

        (
            WIDTH
            -
            count.get_width()
            -
            25,

            20
        )
    )

    frame = pygame.Rect(
        70,
        65,
        860,
        530
    )

    theme.draw.rect(
        screen,
        LINE,
        frame,
        1
    )

    for segment in question["segments"]:

        color = (

            SELECTED

            if segment in selected_segments

            else LINE
        )

        width = (

            5

            if segment in selected_segments

            else 2
        )

        theme.draw.line(

            screen,

            color,

            segment[0],

            segment[1],

            width
        )

    hint = FONT_S.render(

        "滑鼠左鍵：選取 / 取消    X：提交    O：暫停",

        True,
        theme.MUTED
    )

    screen.blit(

        hint,

        (
            WIDTH // 2
            -
            hint.get_width() // 2,

            HEIGHT - 48
        )
    )


def pause_menu(screen):

    pygame.event.clear()

    pygame.time.delay(
        100
    )

    selected = 0

    items = [

        (
            "繼續",
            "continue"
        ),

        (
            "重新開始",
            "restart"
        ),

        (
            "回主頁",
            "home"
        ),
    ]

    while True:

        theme.draw_menu_background(screen)

        box = pygame.Rect(

            WIDTH // 2 - 220,

            HEIGHT // 2 - 165,

            440,

            330
        )

        theme.draw.rect(
            screen,
            theme.CHARCOAL,
            box,
            border_radius=14
        )

        theme.draw.rect(
            screen,
            theme.TEXT,
            box,
            1,
            border_radius=14
        )

        title = FONT_L.render(
            "暫停",
            True,
            theme.TEXT
        )

        screen.blit(

            title,

            (
                WIDTH // 2
                -
                title.get_width() // 2,

                HEIGHT // 2
                -
                125
            )
        )

        for i, (
            label,
            _
        ) in enumerate(items):

            rect = pygame.Rect(

                WIDTH // 2
                -
                140,

                HEIGHT // 2
                -
                50
                +
                i * 68,

                280,

                50
            )

            theme.draw.rect(

                screen,

                theme.SELECTED
                if i == selected
                else theme.CHARCOAL,

                rect,

                border_radius=8
            )

            if i == selected:

                theme.draw.rect(

                    screen,

                    theme.CYAN,

                    rect,

                    2,

                    border_radius=8
                )

            text = FONT_M.render(
                label,
                True,
                theme.TEXT
            )

            screen.blit(

                text,

                (
                    rect.centerx
                    -
                    text.get_width() // 2,

                    rect.centery
                    -
                    text.get_height() // 2
                )
            )

        pygame.display.flip()

        clock.tick(
            60
        )

        for event in theme.events():
            if theme.handle_display_event(event):
                continue

            if event.type == pygame.QUIT:

                return "home"

            if event.type == pygame.KEYDOWN:

                if event.key == pygame.K_UP:

                    selected = (
                        selected - 1
                    ) % len(items)

                elif event.key == pygame.K_DOWN:

                    selected = (
                        selected + 1
                    ) % len(items)

                elif event.key in (
                    pygame.K_RETURN,
                    pygame.K_SPACE
                ):

                    return items[
                        selected
                    ][1]

                elif event.key == pygame.K_ESCAPE:

                    return "continue"

            if event.type == pygame.JOYHATMOTION:

                _, hy = event.value

                if hy > 0:

                    selected = (
                        selected - 1
                    ) % len(items)

                elif hy < 0:

                    selected = (
                        selected + 1
                    ) % len(items)

            if event.type == pygame.JOYBUTTONDOWN:

                if event.button == BTN_X:

                    return items[
                        selected
                    ][1]

                elif event.button == BTN_O:

                    return "continue"

                elif event.button == 11:

                    selected = (
                        selected - 1
                    ) % len(items)

                elif event.button == 12:

                    selected = (
                        selected + 1
                    ) % len(items)


def save_result(stats):

    path = theme.result_path("house_builder.csv")

    exists = path.exists()

    now = datetime.now()

    with open(
        path,
        "a",
        newline="",
        encoding="utf-8-sig"
    ) as f:

        writer = csv.writer(
            f
        )

        if not exists:

            writer.writerow([
                "date",
                "time",
                "questions",
                "correct",
                "incorrect",
                "accuracy_percent",
                "mean_solve_seconds",
                "fastest_solve_seconds"
            ])

        writer.writerow([

            now.strftime(
                "%Y-%m-%d"
            ),

            now.strftime(
                "%H:%M:%S"
            ),

            stats.total,

            stats.correct,

            stats.incorrect,

            round(
                stats.accuracy,
                2
            ),

            round(
                stats.mean_time,
                3
            ),

            round(
                stats.fastest_time,
                3
            ),
        ])


def result_screen(
    screen,
    stats
):

    while True:

        theme.draw_menu_background(screen)

        title = FONT_L.render(
            "GESTA - Result",
            True,
            theme.TEXT
        )

        screen.blit(

            title,

            (
                WIDTH // 2
                -
                title.get_width() // 2,

                80
            )
        )

        rows = [

            (
                "Correct",
                str(
                    stats.correct
                )
            ),

            (
                "Incorrect",
                str(
                    stats.incorrect
                )
            ),

            (
                "Accuracy",
                f"{stats.accuracy:.1f} %"
            ),

            (
                "Mean Time",

                f"{stats.mean_time:.2f} s"

                if stats.solve_times

                else "--"
            ),

            (
                "Fastest Time",

                f"{stats.fastest_time:.2f} s"

                if stats.solve_times

                else "--"
            ),
        ]

        y = 210

        for label, value in rows:

            left = FONT_M.render(
                label,
                True,
                theme.TEXT
            )

            right = FONT_M.render(
                value,
                True,
                theme.TEXT
            )

            screen.blit(
                left,
                (
                    WIDTH // 2 - 190,
                    y
                )
            )

            screen.blit(
                right,
                (
                    WIDTH // 2 + 80,
                    y
                )
            )

            y += 58

        hint = FONT_S.render(

            "X = 再玩一次    O = 回主頁",

            True,
            theme.MUTED
        )

        screen.blit(

            hint,

            (
                WIDTH // 2
                -
                hint.get_width() // 2,

                HEIGHT - 55
            )
        )

        pygame.display.flip()

        clock.tick(
            FPS
        )

        for event in theme.events():
            if theme.handle_display_event(event):
                continue

            if event.type == pygame.QUIT:

                return "menu"

            if is_confirm(event):

                return "again"

            if is_back(event):

                return "menu"


def play_game(screen):

    stats = Stats()

    for question_number in range(
        1,
        QUESTION_COUNT + 1
    ):

        question = generate_question()

        # -------------------------
        # Preview
        # -------------------------

        preview_start = time.perf_counter()

        while (
            time.perf_counter()
            -
            preview_start
            <
            1.6
        ):

            draw_preview(
                screen,
                question
            )

            pygame.display.flip()

            clock.tick(
                FPS
            )

            for event in theme.events():
                if theme.handle_display_event(event):
                    continue

                if event.type == pygame.QUIT:

                    return (
                        "home",
                        None
                    )

                if is_back(event):

                    action = pause_menu(
                        screen
                    )

                    if action == "home":

                        return (
                            "home",
                            None
                        )

                    if action == "restart":

                        return (
                            "restart",
                            None
                        )

                    preview_start = time.perf_counter()

        selected_segments = set()

        solve_start = time.perf_counter()

        done = False

        while not done:

            draw_question(
                screen,
                question,
                selected_segments,
                question_number
            )

            pygame.display.flip()

            clock.tick(
                FPS
            )

            for event in theme.events():
                if theme.handle_display_event(event):
                    continue

                if event.type == pygame.QUIT:

                    return (
                        "home",
                        None
                    )

                if is_back(event):

                    pause_start = time.perf_counter()

                    action = pause_menu(
                        screen
                    )

                    solve_start += (
                        time.perf_counter()
                        -
                        pause_start
                    )

                    if action == "home":

                        return (
                            "home",
                            None
                        )

                    if action == "restart":

                        return (
                            "restart",
                            None
                        )

                    pygame.event.clear()

                    pygame.time.delay(
                        100
                    )

                    continue

                if (
                    event.type
                    ==
                    pygame.MOUSEBUTTONDOWN

                    and

                    event.button
                    ==
                    1
                ):

                    mx, my = event.pos

                    nearest = None

                    best = (
                        CLICK_TOLERANCE
                        +
                        1
                    )

                    for segment in question["segments"]:

                        d = dist_to_segment(
                            mx,
                            my,
                            segment[0],
                            segment[1]
                        )

                        if d < best:

                            best = d

                            nearest = segment

                    if (
                        nearest is not None
                        and
                        best <= CLICK_TOLERANCE
                    ):

                        if nearest in selected_segments:

                            selected_segments.remove(
                                nearest
                            )

                        elif len(selected_segments) < 5:

                            selected_segments.add(
                                nearest
                            )

                if is_confirm(event):

                    if len(selected_segments) != 5:

                        continue

                    solve_time = (
                        time.perf_counter()
                        -
                        solve_start
                    )

                    stats.solve_times.append(
                        solve_time
                    )

                    if (
                        selected_segments
                        ==
                        question["target"]
                    ):

                        stats.correct += 1

                    else:

                        stats.incorrect += 1

                    done = True

                    break

    save_result(
        stats
    )

    return (
        "finished",
        stats
    )


def run():

    screen = get_screen()

    while True:

        while True:

            state, stats = play_game(
                screen
            )

            if state == "restart":

                continue

            if state == "home":

                return

            break

        action = result_screen(
            screen,
            stats
        )

        if action == "again":

            continue

        return


if __name__ == "__main__":

    run()