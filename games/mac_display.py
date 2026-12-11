"""Retina-sized drawing buffer presented through an SDL high-DPI window."""
import pygame
from pygame._sdl2.video import Window,Renderer,Texture,WINDOWPOS_CENTERED
from pygame._sdl2.sdl2 import error as SDLError

class MacDisplay:
    def __init__(self,title,size):
        self.window=Window(title,size=size,position=WINDOWPOS_CENTERED,
                           resizable=True,allow_highdpi=True)
        try:
            self.renderer=Renderer(self.window,accelerated=True,vsync=False)
        except (pygame.error, SDLError):
            self.renderer=Renderer(self.window,accelerated=False,vsync=False)
        self.surface=None
        self.texture=None
        self.refresh()

    def refresh(self):
        # The default renderer viewport is measured in drawable pixels,
        # unlike window.size and mouse events, which are Cocoa points.
        size=self.renderer.get_viewport().size
        if min(size)<=0:
            return
        if self.surface is None or self.surface.get_size()!=size:
            self.surface=pygame.Surface(size,depth=32)
            self.texture=Texture(self.renderer,size,depth=32,streaming=True)

    def to_pixels(self,position):
        width,height=self.window.size
        pixels_w,pixels_h=self.surface.get_size()
        return (position[0]*pixels_w/max(1,width),position[1]*pixels_h/max(1,height))

    def present(self):
        self.texture.update(self.surface)
        self.renderer.draw_color=(0,0,0,255)
        self.renderer.clear()
        self.texture.draw()
        self.renderer.present()

    def close(self):
        self.texture=None
        self.renderer=None
        self.window.destroy()
