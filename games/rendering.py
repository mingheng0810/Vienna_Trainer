"""Draw the existing logical layout directly at the window's pixel resolution."""
from functools import lru_cache
import pygame


@lru_cache(maxsize=48)
def scaled_bitmap(surface, width, height):
    return pygame.transform.smoothscale(surface, (width, height))


class Image:
    def __init__(self, surface, size=None):
        self.surface = surface
        self.size = size or surface.get_size()

    def get_width(self):
        return self.size[0]

    def get_height(self):
        return self.size[1]

    def get_rect(self, **kwargs):
        rect = pygame.Rect((0, 0), self.size)
        for name, value in kwargs.items():
            setattr(rect, name, value)
        return rect


class Text(Image):
    def __init__(self, font, text, antialias, color, background):
        self.font = font
        self.text = text
        self.antialias = antialias
        self.color = tuple(pygame.Color(color))
        self.background = None if background is None else tuple(pygame.Color(background))
        self.size = font.loader(font.size).size(text)

    def pixels(self, scale):
        return self.font.raster(
            self.text, self.antialias, self.color, self.background,
            max(1, round(self.font.size * scale))
        )


class Font:
    def __init__(self, loader, size):
        self.loader = loader
        self.size = size

    @lru_cache(maxsize=128)
    def raster(self, text, antialias, color, background, size):
        return self.loader(size).render(text, antialias, color, background)

    def render(self, text, antialias, color, background=None):
        return Text(self, text, antialias, color, background)


def system_font(name, size, bold=False):
    @lru_cache(maxsize=24)
    def loader(pixel_size):
        return pygame.font.SysFont(name, pixel_size, bold=bold)
    return Font(loader, size)


class Canvas:
    def __init__(self, logical_size, surface=None):
        self.logical_size = logical_size
        self._surface = surface

    @property
    def surface(self):
        return self._surface if self._surface is not None else pygame.display.get_surface()

    @property
    def scale(self):
        width, height = self.surface.get_size()
        return min(width / self.logical_size[0], height / self.logical_size[1])

    @property
    def origin(self):
        width, height = self.surface.get_size()
        scale = self.scale
        return ((width - self.logical_size[0] * scale) / 2,
                (height - self.logical_size[1] * scale) / 2)

    def point(self, point):
        ox, oy = self.origin
        scale = self.scale
        return round(ox + point[0] * scale), round(oy + point[1] * scale)

    def rect(self, rect):
        rect = pygame.Rect(rect)
        return pygame.Rect(self.point(rect.topleft),
                           (round(rect.width * self.scale), round(rect.height * self.scale)))

    def get_size(self):
        return self.logical_size

    def get_width(self):
        return self.logical_size[0]

    def get_height(self):
        return self.logical_size[1]

    def fill(self, color):
        self.surface.fill((0, 0, 0))
        self.surface.fill(color, self.rect((0, 0, *self.logical_size)))

    def blit(self, image, destination):
        position = destination.topleft if isinstance(destination, pygame.Rect) else destination
        if isinstance(image, Text):
            pixels = image.pixels(self.scale)
        else:
            if not isinstance(image, Image):
                image = Image(image)
            width = max(1, round(image.size[0] * self.scale))
            height = max(1, round(image.size[1] * self.scale))
            pixels = scaled_bitmap(image.surface, width, height)
        return self.surface.blit(pixels, self.point(position))

    def logical_point(self, position):
        ox, oy = self.origin
        return ((position[0] - ox) / self.scale, (position[1] - oy) / self.scale)


class Draw:
    def rect(self, canvas, color, rect, width=0, border_radius=0):
        return pygame.draw.rect(
            canvas.surface, color, canvas.rect(rect),
            max(1, round(width * canvas.scale)) if width else 0,
            border_radius=round(border_radius * canvas.scale),
        )

    def line(self, canvas, color, start, end, width=1):
        return pygame.draw.line(canvas.surface, color, canvas.point(start), canvas.point(end),
                                max(1, round(width * canvas.scale)))

    def lines(self, canvas, color, closed, points, width=1):
        return pygame.draw.lines(canvas.surface, color, closed,
                                 [canvas.point(point) for point in points],
                                 max(1, round(width * canvas.scale)))

    def circle(self, canvas, color, center, radius, width=0):
        return pygame.draw.circle(canvas.surface, color, canvas.point(center),
                                  max(1, round(radius * canvas.scale)),
                                  max(1, round(width * canvas.scale)) if width else 0)


draw = Draw()
