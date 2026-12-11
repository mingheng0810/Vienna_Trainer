from enum import Enum

import pygame

if __package__:
    from . import theme
else:
    import theme


class Difficulty(Enum):
    EASY = "入門"
    STANDARD = "標準"
    HARD = "困難"
    EXPERT = "極速"

    def result_filename(self, game):
        suffix = "" if self is Difficulty.STANDARD else f"_{self.name.lower()}"
        return f"{game}{suffix}.csv"


def choose(screen, game_title, descriptions, stick_y=None):
    options = tuple(descriptions)
    selected = options.index(Difficulty.STANDARD)
    last_move = pygame.time.get_ticks()
    clock = pygame.time.Clock()
    title_font = theme.ui_font(34, bold=True)
    label_font = theme.ui_font(24, bold=True)
    detail_font = theme.ui_font(18)
    width, height = screen.get_size()
    top, spacing, card_height = (177, 104, 91) if len(options) == 4 else (190, 125, 102)
    cards = [
        pygame.Rect(width // 2 - 260, top + index * spacing, 520, card_height)
        for index in range(len(options))
    ]
    title = title_font.render(f"{game_title}｜選擇難度", True, theme.TEXT)
    hint = detail_font.render("↑ / ↓ 或十字鍵選擇    Enter / X 確認    Esc / O 返回", True, theme.MUTED)
    labels = [label_font.render(level.value, True, theme.TEXT) for level in options]
    details = [detail_font.render(descriptions[level], True, theme.MUTED) for level in options]

    while True:
        theme.draw_menu_background(screen)
        screen.blit(title, title.get_rect(center=(width // 2, 124)))
        for index, card in enumerate(cards):
            active = index == selected
            theme.draw.rect(screen, theme.SELECTED if active else theme.CHARCOAL, card, border_radius=9)
            theme.draw.rect(screen, theme.CYAN if active else theme.BORDER, card, 2 if active else 1, border_radius=9)
            screen.blit(labels[index], (card.x + 24, card.y + 13))
            screen.blit(details[index], (card.x + 24, card.y + 54))
        screen.blit(hint, hint.get_rect(center=(width // 2, height - 59)))
        pygame.display.flip()
        clock.tick(60)

        for event in theme.events():
            if theme.handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    return None
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    return options[selected]
                if event.key == pygame.K_UP:
                    selected = (selected - 1) % len(options)
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(options)
            elif event.type == pygame.JOYHATMOTION and event.value[1]:
                selected = (selected - event.value[1]) % len(options)
            elif event.type == pygame.JOYBUTTONDOWN:
                if event.button == 0:
                    return options[selected]
                if event.button == 1:
                    return None
                if event.button == 11:
                    selected = (selected - 1) % len(options)
                elif event.button == 12:
                    selected = (selected + 1) % len(options)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for index, card in enumerate(cards):
                    if card.collidepoint(event.pos):
                        return options[index]

        now = pygame.time.get_ticks()
        if stick_y is not None and now - last_move >= 280:
            direction = stick_y()
            if abs(direction) > 0.65:
                selected = (selected + (1 if direction > 0 else -1)) % len(options)
                last_move = now


def draw_result_level(screen, font, level, y):
    label = font.render(f"難度  {level.value}", True, theme.CYAN)
    screen.blit(label, label.get_rect(midtop=(screen.get_width() // 2, y)))
