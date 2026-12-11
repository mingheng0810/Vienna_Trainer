"""Offline prerecorded English prompts shared by Windows and macOS."""
from collections import deque
from functools import lru_cache
import pygame
from . import theme

@lru_cache(maxsize=96)
def sound(name):
    return pygame.mixer.Sound(str(theme.ASSETS/'audio'/'multi_capacity'/name))

class SpeechPlayer:
    def __init__(self,enabled=True):
        self.enabled=enabled
        self.channel=None
        self.pending=deque()
        self.task=None
        self.paused=False
        self.error=''
        if enabled:
            try:
                if pygame.mixer.get_init() is None:pygame.mixer.init()
                self.channel=pygame.mixer.Channel(0)
            except pygame.error:
                self.error='Audio unavailable; question text is shown.'

    def start(self,task):
        self.stop()
        self.task=task
        if not self.enabled or self.channel is None:return False
        if task.due_at is None:names=['immediate_intro.wav']
        else:
            due=int(task.due_at)
            names=['timed_intro.wav',f'minutes_{due//60:02d}.wav',
                   f'seconds_{due%60:02d}.wav','timed_end.wav']
        names.append(task.question_id+'.wav')
        try:
            self.pending=deque(sound(name) for name in names)
            self.channel.play(self.pending.popleft())
            return True
        except (pygame.error,OSError):
            self.error='Audio unavailable; question text is shown.'
            self.stop()
            return False

    def update(self):
        if self.task is None or self.paused or self.channel is None:return None
        if self.channel.get_busy():
            if self.pending and self.channel.get_queue() is None:
                self.channel.queue(self.pending.popleft())
            return None
        if self.pending:
            self.channel.play(self.pending.popleft())
            return None
        task=self.task;self.task=None
        return task

    def pause(self):
        self.paused=True
        if self.channel:self.channel.pause()

    def resume(self):
        self.paused=False
        if self.channel:self.channel.unpause()

    def stop(self):
        if self.channel:self.channel.stop()
        self.pending.clear()
        self.task=None
        self.paused=False
