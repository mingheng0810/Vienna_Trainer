from functools import lru_cache
from pathlib import Path
import sys
from pygame._sdl2.video import Window, WINDOWPOS_CENTERED

import pygame

if __package__:
    from . import rendering
else:
    import rendering

draw = rendering.draw

NAVY = (10, 30, 61)
CYAN = (0, 229, 255)
CHARCOAL = (31, 41, 51)
TEXT = (235, 244, 250)
MUTED = (164, 186, 204)
BORDER = (54, 79, 101)
SELECTED = (20, 61, 86)
INK = (6, 17, 34)
LOGO_PLATE = (222, 237, 245)
DANGER = (255, 119, 119)
TITLE = "MH Vienna Trainer"
ASSETS = Path(__file__).resolve().parent.parent / "assets"


@lru_cache(maxsize=96)
def _native_ui_font(size, bold=False):
    if sys.platform != "darwin":
        return pygame.font.SysFont("Microsoft JhengHei", size, bold=bold)

    font_path = pygame.font.match_font(
        ("PingFang TC", "PingFang", "Heiti TC", "STHeiti", "Noto Sans CJK TC")
    )
    if font_path is None:
        font_path = next((path for path in (
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
        ) if Path(path).is_file()), None)

    font = pygame.font.Font(font_path, size)
    font.set_bold(bold)
    return font


@lru_cache(maxsize=32)
def ui_font(size, bold=False):
    return rendering.Font(lambda pixels: _native_ui_font(pixels, bold), size)


def result_path(filename):
    if sys.platform == "darwin":
        directory = Path.home() / "Library" / "Application Support" / TITLE / "results"
    else:
        base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
        directory = base / "results"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / filename


@lru_cache(maxsize=1)
def logo():
    artwork = pygame.image.load(ASSETS / "mh-logo.png")
    return artwork.subsurface(artwork.get_bounding_rect(min_alpha=8))


@lru_cache(maxsize=None)
def scaled_logo(width, height):
    artwork = logo()
    scale = min(width / artwork.get_width(), height / artwork.get_height())
    size = (round(artwork.get_width() * scale), round(artwork.get_height() * scale))
    return rendering.Image(artwork, size)


def draw_logo(screen, plate, padding=12):
    draw.rect(screen, LOGO_PLATE, plate, border_radius=8)
    artwork = scaled_logo(plate.width - padding * 2, plate.height - padding * 2)
    screen.blit(artwork, artwork.get_rect(center=plate.center))


@lru_cache(maxsize=1)
def window_icon():
    return pygame.image.load(ASSETS / "mh-icon.png")


_canvas = None
_window = None
_windowed_size = None
_fullscreen = False
_mac_display = None


def default_window_size(desktop_size):
    # Leave room for the title bar and taskbar, up to a 1600 x 900 window.
    width, height = desktop_size
    units = max(1, int(min(1600, width * 0.92, height * 0.86 * 16 / 9) // 16))
    return units * 16, units * 9


def set_display(size, module=None):
    global _windowed_size, _window, _canvas, _mac_display
    headless = pygame.display.get_driver() == "dummy"
    if _canvas is None:
        _windowed_size = size if headless else default_window_size(pygame.display.get_desktop_sizes()[0])
        if sys.platform == 'darwin' and not headless:
            from .mac_display import MacDisplay
            _mac_display = MacDisplay(TITLE, _windowed_size)
            _window = _mac_display.window
            _canvas = rendering.Canvas(size, _mac_display.surface)
        else:
            pygame.display.set_mode(_windowed_size, pygame.RESIZABLE if not headless else 0)
            if not headless:
                _window = Window.from_display_module()
                _window.position = WINDOWPOS_CENTERED
            _canvas = rendering.Canvas(size)
    else:
        _canvas.logical_size = size
    if _mac_display:
        _window.set_icon(window_icon())
        _window.title = f"{TITLE} | {module}" if module else TITLE
    else:
        pygame.display.set_icon(window_icon())
        pygame.display.set_caption(f"{TITLE} | {module}" if module else TITLE)
    return _canvas


def navigation_event(event):
    """Map the mouse Back action to the app's existing Escape navigation."""
    mouse_back=(event.type in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP)
                and event.button==pygame.BUTTON_X1)
    keyboard_back=(event.type in (pygame.KEYDOWN,pygame.KEYUP)
                   and (event.key==pygame.K_AC_BACK or
                        (event.key==pygame.K_LEFT and getattr(event,'mod',0)&pygame.KMOD_ALT)))
    if not mouse_back and not keyboard_back:return event
    if event.type==pygame.KEYDOWN and getattr(event,'repeat',False):return None
    down=event.type in (pygame.MOUSEBUTTONDOWN,pygame.KEYDOWN)
    attributes={'key':pygame.K_ESCAPE,'mod':0,'unicode':'','navigation_source':'mouse_back' if mouse_back else 'browser_back'}
    for name in ('timestamp','window'):
        if hasattr(event,name):attributes[name]=getattr(event,name)
    return pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP,attributes)


def events():
    for event in pygame.event.get():
        event=navigation_event(event)
        if event is None:continue
        if _mac_display:
            _mac_display.refresh()
            _canvas._surface = _mac_display.surface
            if event.type == pygame.WINDOWCLOSE:
                event = pygame.event.Event(pygame.QUIT)
        if _canvas is not None and hasattr(event, "pos"):
            attributes = dict(event.dict)
            position = _mac_display.to_pixels(event.pos) if _mac_display else event.pos
            attributes["pos"] = _canvas.logical_point(position)
            if hasattr(event, "rel"):
                relative = _mac_display.to_pixels(event.rel) if _mac_display else event.rel
                attributes["rel"] = tuple(value / _canvas.scale for value in relative)
            event = pygame.event.Event(event.type, attributes)
        yield event


def mouse_pos():
    point = pygame.mouse.get_pos()
    return _canvas.logical_point(_mac_display.to_pixels(point) if _mac_display else point)


def present():
    if _mac_display:
        _mac_display.present()
    else:
        pygame.display.flip()


def close_display():
    global _mac_display, _window, _canvas
    if _mac_display:
        _mac_display.close()
        _mac_display = None
        _window = None
        _canvas = None


def save_screen(screen, path):
    pygame.image.save(screen.surface, str(path))


def handle_display_event(event):
    global _fullscreen, _windowed_size
    if event.type != pygame.KEYDOWN or event.key != pygame.K_F11:
        return False
    if pygame.display.get_driver() == "dummy":
        return True
    window = _window
    if _fullscreen:
        window.set_windowed()
        window.size = _windowed_size
    else:
        _windowed_size = window.size
        window.set_fullscreen(desktop=True)
    _fullscreen = not _fullscreen
    if _mac_display:
        _mac_display.refresh()
        _canvas._surface = _mac_display.surface
    return True


def draw_menu_background(screen):
    screen.fill(NAVY)
    width, height = screen.get_size()
    draw.rect(screen, CHARCOAL, (0, 0, width, 58))
    draw.line(screen, BORDER, (0, 57), (width, 57))
    draw.line(screen, CYAN, (24, 57), (132, 57), 2)
    draw_logo(screen, pygame.Rect(24, 11, 108, 36), padding=6)
    draw.line(screen, BORDER, (24, height - 16), (width - 24, height - 16))
