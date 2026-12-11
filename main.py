import sys
from games import runtime
runtime.configure()
from games import diagnostics
diagnostics.install()
from functools import lru_cache

import pygame
from games import pizza_trim
from games import signal_detection
from games import vigil
from games import results_browser
from games import number_comparison
from games.theme import (
    ASSETS, BORDER, CHARCOAL, CYAN, DANGER, INK, MUTED, NAVY, SELECTED, TEXT,
    draw_logo, set_display, ui_font, handle_display_event, draw, events, present, close_display,
)

pygame.init()
pygame.joystick.init()

WIDTH, HEIGHT = 1000, 700
screen = set_display((WIDTH, HEIGHT))
clock = pygame.time.Clock()

FONT_L = ui_font(46, bold=True)
FONT_NAV = ui_font(21, bold=True)
FONT_M = ui_font(26, bold=True)
FONT_S = ui_font(18)

games = [
    "打地鼠",
    "找正方形",
    "Pizza / Trim Control",
    "白點繞圈圈",
    "蓋房子",
    "刪數字（試用）",
    "Results",
]

DESCRIPTIONS = (
    "此訓練項目尚未開放。",
    "辨識正方形；可切換黑白底色、設定 1～30 分鐘。",
    "左桿平移、右桿深淺與傾倒；立正佔 70%。",
    "可調速度、事件率、連續跳格及 1～30 分鐘。",
    "此訓練項目暫停開放。",
    "左右數字對照，共六頁；每頁 3:30 自動換頁，可提前繼續。",
    "查看歷史成績、測驗參數，並開啟成績與報告資料夾。",
)

VERSION = "v0.8.19"
PREVIEWS = (None, "signal", "pizza", "vigil", None, "comparison", None)

selected = 1

BTN_X = 0
BTN_O = 1
DPAD_UP = 11
DPAD_DOWN = 12


def acquire_joystick():
    """
    Always obtain a fresh joystick object.
    Game modules may quit/re-init pygame.joystick, which invalidates old objects.
    """
    try:
        if not pygame.joystick.get_init():
            pygame.joystick.init()

        if pygame.joystick.get_count() > 0:
            joy = pygame.joystick.Joystick(0)
            joy.init()
            return joy
    except pygame.error:
        try:
            pygame.joystick.init()

            if pygame.joystick.get_count() > 0:
                joy = pygame.joystick.Joystick(0)
                joy.init()
                return joy
        except pygame.error:
            pass

    return None


def restore_home_display():
    global screen

    screen = set_display((WIDTH, HEIGHT))

    # Remove the O/X event used to leave the child game.
    pygame.event.clear()
    pygame.time.delay(180)


def draw_label(font, label, position, color=TEXT):
    screen.blit(font.render(label, True, color), position)


def sidebar_item(index):
    return pygame.Rect(20, 169 + index * 52, 263, 45)


def draw_home():
    screen.fill(INK)
    draw.rect(screen, NAVY, (0, 0, 303, HEIGHT))
    draw.line(screen, BORDER, (302, 0), (302, HEIGHT))
    draw_logo(screen, pygame.Rect(20, 25, 263, 96), padding=18)
    draw_label(FONT_S, "訓練選單", (23, 137), MUTED)

    for index, label in enumerate(games):
        rect = sidebar_item(index)
        active = index == selected
        draw.rect(screen, SELECTED if active else CHARCOAL, rect, border_radius=7)
        draw.rect(screen, CYAN if active else BORDER, rect, 1, border_radius=7)
        if active:
            draw.rect(screen, CYAN, (rect.x + 1, rect.y + 10, 3, 29))
        text = FONT_NAV.render(label, True, CYAN if active else TEXT)
        screen.blit(text, text.get_rect(midleft=(rect.x + 17, rect.centery)))
        draw.lines(
            screen, CYAN if active else MUTED, False,
            [(rect.right - 21, rect.centery - 4), (rect.right - 17, rect.centery),
             (rect.right - 21, rect.centery + 4)], 2
        )

    draw_label(FONT_S, "方向鍵 / 左搖桿 / 十字鍵", (23, 571), MUTED)
    draw_label(FONT_S, "Enter / X 確認", (23, 605))
    draw_label(FONT_S, "Esc / O 離開", (23, 637))
    draw_label(FONT_S, "F11 全螢幕 / 視窗", (337, 650), MUTED)

    draw.rect(screen, CHARCOAL, (303, 0, WIDTH - 303, 100))
    draw_label(FONT_L, "VIENNA TRAINER", (334, 16))
    draw_label(FONT_S, "航空適性訓練", (337, 70), MUTED)
    draw_label(FONT_S, VERSION, (892, 40), MUTED)
    draw.line(screen, CYAN, (303, 99), (457, 99), 2)

    panel = pygame.Rect(333, 134, 633, 483)
    draw.rect(screen, NAVY, panel, border_radius=12)
    draw.rect(screen, BORDER, panel, 1, border_radius=12)
    preview_name = PREVIEWS[selected]
    if preview_name is None:
        draw_label(FONT_M, games[selected], (360, 292))
        draw_label(FONT_S, DESCRIPTIONS[selected], (360, 345), MUTED)
        return

    if preview_name == "comparison":
        number_comparison.draw_preview(screen, pygame.Rect(360, 160, 578, 305))
        draw.line(screen, BORDER, (360, 484), (938, 484))
        draw_label(FONT_M, games[selected], (360, 510))
        draw_label(FONT_S, DESCRIPTIONS[selected], (360, 560), MUTED)
        return

    preview = load_preview(preview_name)
    preview_rect = preview.get_rect(center=(panel.centerx, 312))
    screen.blit(preview, preview_rect)
    draw.rect(screen, BORDER, preview_rect.inflate(2, 2), 1)
    draw.line(screen, BORDER, (360, 484), (938, 484))
    draw_label(FONT_M, games[selected], (360, 510))
    draw_label(FONT_S, DESCRIPTIONS[selected], (360, 560), MUTED)


@lru_cache(maxsize=4)
def load_preview(name):
    return pygame.image.load(ASSETS / "previews" / f"{name}.png")


def show_splash():
    screen.fill(NAVY)
    draw.rect(screen, CHARCOAL, (0, 179, WIDTH, 343))
    draw.line(screen, CYAN, (0, 179), (WIDTH, 179), 2)
    draw_logo(screen, pygame.Rect(255, 229, 490, 171), padding=24)
    title = FONT_L.render("VIENNA TRAINER", True, TEXT)
    screen.blit(title, title.get_rect(center=(WIDTH // 2, 449)))
    subtitle = FONT_S.render("航空適性訓練", True, MUTED)
    screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 495)))
    present()

    deadline = pygame.time.get_ticks() + 950
    while pygame.time.get_ticks() < deadline:
        for event in events():
            if handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                return False
            if event.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN, pygame.MOUSEBUTTONDOWN):
                return True
        clock.tick(60)
    return True


def confirm_exit():
    pygame.event.clear()
    pygame.time.delay(120)
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((*INK, 185))

    while True:
        draw_home()
        screen.blit(shade, (0, 0))

        box = pygame.Rect(
            WIDTH // 2 - 280,
            HEIGHT // 2 - 135,
            560,
            270
        )

        draw.rect(
            screen,
            CHARCOAL,
            box,
            border_radius=18
        )
        draw.rect(
            screen,
            DANGER,
            box,
            2,
            border_radius=18
        )

        title = FONT_L.render("確定要離開嗎？", True, TEXT)
        screen.blit(
            title,
            (
                WIDTH // 2 - title.get_width() // 2,
                HEIGHT // 2 - 90
            )
        )

        msg = FONT_S.render(
            "Enter / X 確定離開    Esc / O 取消",
            True,
            MUTED
        )
        screen.blit(
            msg,
            (
                WIDTH // 2 - msg.get_width() // 2,
                HEIGHT // 2 - 20
            )
        )

        yes = FONT_M.render("X  離開", True, DANGER)
        no = FONT_M.render("O  取消", True, CYAN)

        screen.blit(
            yes,
            (WIDTH // 2 - 175, HEIGHT // 2 + 45)
        )
        screen.blit(
            no,
            (WIDTH // 2 + 65, HEIGHT // 2 + 45)
        )

        present()
        clock.tick(60)

        for event in events():
            if handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                return True

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_x):
                    return True

                if event.key in (
                    pygame.K_ESCAPE,
                    pygame.K_BACKSPACE
                ):
                    return False

            if event.type == pygame.JOYBUTTONDOWN:
                if event.button == BTN_X:
                    return True

                if event.button == BTN_O:
                    return False


def _launch_selected():
    if selected == 0:
        return

    elif selected == 1:
        signal_detection.run()
        restore_home_display()

    elif selected == 2:
        pizza_trim.run()
        restore_home_display()

    elif selected == 3:
        vigil.run()
        restore_home_display()

    elif selected == 5:
        number_comparison.run()
        restore_home_display()

    elif selected == 6:
        results_browser.run()
        restore_home_display()


def launch_selected():
    try:
        _launch_selected()
    except Exception as error:
        diagnostics.record_error()
        restore_home_display()
        while True:
            theme_error_title = ui_font(30, bold=True).render("無法進入此項目，主選單仍可使用", True, TEXT)
            screen.fill(NAVY)
            screen.blit(theme_error_title, theme_error_title.get_rect(center=(500, 230)))
            for y, message in ((300, type(error).__name__), (350, "錯誤已保存在 diagnostics.log"), (400, "Enter / Esc 返回主選單")):
                label = FONT_S.render(message, True, TEXT)
                screen.blit(label, label.get_rect(center=(500, y)))
            present()
            clock.tick(30)
            for event in events():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_ESCAPE)):
                    return


def main():
    global selected

    if not show_splash():
        return

    last_stick_move = 0
    joystick = acquire_joystick()

    while True:
        draw_home()
        present()
        clock.tick(60)

        now = pygame.time.get_ticks()

        # If a child game reinitialized pygame.joystick,
        # the old object is invalid. Recover automatically.
        if joystick is None:
            joystick = acquire_joystick()

        for event in events():
            if handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                return

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if confirm_exit():
                        return

                elif event.key == pygame.K_UP:
                    selected = (selected - 1) % len(games)

                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(games)

                elif event.key == pygame.K_RETURN:
                    launch_selected()

                    # IMPORTANT:
                    # Child game may have invalidated this object.
                    joystick = acquire_joystick()
                    last_stick_move = pygame.time.get_ticks()

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for index in range(len(games)):
                    if sidebar_item(index).collidepoint(event.pos):
                        selected = index
                        launch_selected()
                        joystick = acquire_joystick()
                        last_stick_move = pygame.time.get_ticks()
                        break

            if event.type == pygame.JOYHATMOTION:
                _, y = event.value

                if y > 0:
                    selected = (selected - 1) % len(games)

                elif y < 0:
                    selected = (selected + 1) % len(games)

            if event.type == pygame.JOYBUTTONDOWN:
                if event.button == BTN_X:
                    launch_selected()

                    # Fresh joystick after returning from any child game.
                    joystick = acquire_joystick()
                    last_stick_move = pygame.time.get_ticks()

                elif event.button == BTN_O:
                    if confirm_exit():
                        return

                    # Cancelled exit: refresh input and discard residual event.
                    joystick = acquire_joystick()
                    pygame.event.clear()
                    pygame.time.delay(120)

                elif event.button == DPAD_UP:
                    selected = (selected - 1) % len(games)

                elif event.button == DPAD_DOWN:
                    selected = (selected + 1) % len(games)

        # Left-stick navigation, guarded against a stale joystick instance.
        if joystick is not None:
            try:
                if joystick.get_init() and joystick.get_numaxes() > 1:
                    y = joystick.get_axis(1)

                    if (
                        abs(y) > 0.65
                        and now - last_stick_move > 280
                    ):
                        selected = (
                            selected + (1 if y > 0 else -1)
                        ) % len(games)

                        last_stick_move = now

            except pygame.error:
                # A game reinitialized the subsystem; acquire a fresh object.
                joystick = acquire_joystick()


if __name__ == "__main__":
    try:
        if "--smoke-test" in sys.argv:
            from tools.smoke_test import run
            run()
        elif "--ui-smoke-test" in sys.argv:
            from tools.ui_smoke_test import run
            run()
        else:
            main()
    finally:
        close_display()
        pygame.quit()
