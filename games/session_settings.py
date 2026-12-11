import pygame

if __package__:
    from . import theme
else:
    import theme


def choose(screen, title, rows, previous=None, controller=None):
    """Rows contain a key, label, choices of (label, value), and default index."""
    values = dict(previous or {})
    indices = []
    for key, _, choices, default in rows:
        indices.append(next((i for i, (_, value) in enumerate(choices)
                             if value == values.get(key)), default))
    selected = 0
    clock = pygame.time.Clock()
    held_keys = set()
    held_buttons = set()
    hat = (0, 0)
    repeat_direction = (0, 0)
    next_repeat = 0
    title_font = theme.ui_font(32, bold=True)
    font = theme.ui_font(23)
    small = theme.ui_font(17)

    while True:
        theme.draw_menu_background(screen)
        caption = title_font.render(title, True, theme.TEXT)
        screen.blit(caption, caption.get_rect(center=(500, 100)))
        for i, (_, label, choices, _) in enumerate(rows):
            rect = pygame.Rect(90, 145 + i * 67, 820, 54)
            theme.draw.rect(screen, theme.SELECTED if i == selected else theme.CHARCOAL,
                             rect, border_radius=7)
            if i == selected:
                theme.draw.rect(screen, theme.CYAN, rect, 2, border_radius=7)
            screen.blit(font.render(label, True, theme.TEXT), (110, rect.y + 12))
            value_label = font.render("<  " + choices[indices[i]][0] + "  >", True, theme.CYAN)
            screen.blit(value_label, value_label.get_rect(midright=(887, rect.centery)))

        start = pygame.Rect(350, 155 + len(rows) * 67, 300, 54)
        theme.draw.rect(screen, theme.SELECTED, start, border_radius=7)
        theme.draw.rect(screen, theme.CYAN if selected == len(rows) else theme.BORDER,
                         start, 2, border_radius=7)
        label = font.render("開始練習", True, theme.TEXT)
        screen.blit(label, label.get_rect(center=start.center))
        hint = small.render("↑↓ 選項目  ←→ 調整（可長按）  Enter / X 確認  Esc / O 返回", True, theme.MUTED)
        screen.blit(hint, hint.get_rect(center=(500, 653)))
        pygame.display.flip()
        clock.tick(60)

        dx = dy = 0
        confirm = False
        for event in theme.events():
            if theme.handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.WINDOWFOCUSLOST:
                held_keys.clear()
                held_buttons.clear()
                hat = (0, 0)
                repeat_direction = (0, 0)
                dx = dy = 0
            elif event.type == pygame.KEYUP:
                held_keys.discard(event.key)
            elif event.type == pygame.JOYBUTTONUP:
                held_buttons.discard(event.button)
            elif event.type == pygame.JOYDEVICEREMOVED:
                held_buttons.clear()
                hat = (0, 0)
            elif event.type == pygame.KEYDOWN:
                if event.key in held_keys:
                    continue
                held_keys.add(event.key)
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    return None
                dy += (event.key == pygame.K_DOWN) - (event.key == pygame.K_UP)
                dx += (event.key == pygame.K_RIGHT) - (event.key == pygame.K_LEFT)
                confirm |= event.key in (pygame.K_RETURN, pygame.K_SPACE)
            elif event.type == pygame.JOYHATMOTION:
                hat = event.value
            elif event.type == pygame.JOYBUTTONDOWN:
                if event.button in held_buttons:
                    continue
                held_buttons.add(event.button)
                if event.button == 1:
                    return None
                confirm |= event.button == 0
                dy += (event.button == 12) - (event.button == 11)
                dx += (event.button == 14) - (event.button == 13)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if start.collidepoint(event.pos):
                    selected = len(rows)
                    confirm = True
                for i in range(len(rows)):
                    rect = pygame.Rect(90, 145 + i * 67, 820, 54)
                    if rect.collidepoint(event.pos):
                        selected = i
                        dx += 1 if event.pos[0] > 600 else -1

        held_x = (
            int(pygame.K_RIGHT in held_keys) - int(pygame.K_LEFT in held_keys)
            + int(14 in held_buttons) - int(13 in held_buttons) + hat[0]
        )
        held_y = (
            int(pygame.K_DOWN in held_keys) - int(pygame.K_UP in held_keys)
            + int(12 in held_buttons) - int(11 in held_buttons) - hat[1]
        )
        if controller is not None:
            axis = controller.left_y()
            if abs(axis) > 0.65:
                held_y += 1 if axis > 0 else -1
        direction = (
            (held_x > 0) - (held_x < 0),
            (held_y > 0) - (held_y < 0),
        )
        now = pygame.time.get_ticks()
        if direction != repeat_direction:
            repeat_direction = direction
            next_repeat = now + 350
            if not (dx or dy):
                dx, dy = direction
        elif dx or dy:
            next_repeat = now + 350
        elif direction != (0, 0) and now >= next_repeat:
            dx, dy = direction
            next_repeat = now + 90

        selected = (selected + dy) % (len(rows) + 1)
        if confirm and selected == len(rows):
            return {key: choices[indices[i]][1] for i, (key, _, choices, _) in enumerate(rows)}
        if selected < len(rows):
            choices = rows[selected][2]
            indices[selected] = (indices[selected] + dx + int(confirm)) % len(choices)


def duration(screen, title):
    result = choose(screen, title, [
        ("minutes", "練習時間", [(f"{n} 分鐘", n) for n in range(1, 31)], 0)
    ])
    return None if result is None else result["minutes"] * 60
