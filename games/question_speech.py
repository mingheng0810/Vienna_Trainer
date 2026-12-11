"""Offline prerecorded English prompts shared by Windows and macOS."""
from collections import deque
from functools import lru_cache
import io,wave
import pygame
from . import theme

@lru_cache(maxsize=96)
def sound(name):
    return pygame.mixer.Sound(str(theme.ASSETS/'audio'/'multi_capacity'/name))


def prompt_files(task):
    if task.due_at is None:return [task.question_id+'.wav']
    due=int(task.due_at)
    return ['timed_intro.wav',f'minutes_{due//60:02d}.wav',
            f'seconds_{due%60:02d}.wav',task.question_id+'.wav']


@lru_cache(maxsize=64)
def complete_prompt(question_id,due_at):
    from types import SimpleNamespace
    names=prompt_files(SimpleNamespace(question_id=question_id,due_at=due_at))
    directory=theme.ASSETS/'audio'/'multi_capacity'
    parameters=None;frames=[]
    for name in names:
        with wave.open(str(directory/name),'rb') as source:
            current=(source.getnchannels(),source.getsampwidth(),source.getframerate())
            if parameters is None:parameters=current
            if current!=parameters:raise ValueError('Speech formats do not match')
            frames.append(source.readframes(source.getnframes()))
    buffer=io.BytesIO()
    with wave.open(buffer,'wb') as result:
        result.setnchannels(parameters[0]);result.setsampwidth(parameters[1]);result.setframerate(parameters[2])
        result.writeframes(b''.join(frames))
    buffer.seek(0)
    return pygame.mixer.Sound(file=buffer)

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
        if not self.enabled or self.channel is None:return False
        self.task=task
        try:
            self.channel.play(complete_prompt(task.question_id,task.due_at))
            return True
        except (pygame.error,OSError,ValueError):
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
