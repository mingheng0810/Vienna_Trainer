"""Reference-style comparison grid, side controls, bottom word bank and popups."""
import sys
from functools import lru_cache
import pygame
from . import theme
from .multi_capacity_data import CONTACTS,CALENDAR
from .multi_capacity_tasks import clock_text

INK=(13,28,89)
GRAY=(194,194,194)
PAPER=(255,255,255)
BANK=(255,254,219)
ROW_TOP=70
ROW_HEIGHT=44
CELL_WIDTH=72
NEXT_BUTTON=pygame.Rect(849,465,132,65)
CALENDAR_BUTTON=pygame.Rect(849,177,132,62)
PHONE_BUTTON=pygame.Rect(849,264,132,62)
PAUSE_BUTTON=pygame.Rect(824,8,78,32)
EXIT_BUTTON=pygame.Rect(910,8,66,32)
BANK_RECT=pygame.Rect(16,547,966,141)
QUESTION_RECT=pygame.Rect(849,339,132,117)
DIALOG_RECT=pygame.Rect(92,60,724,598)
CLOSE_BUTTON=pygame.Rect(389,608,130,38)

def text(screen,value,position,size=17,color=INK,bold=False,center=False):
    label=theme.ui_font(size,bold).render(str(value),True,color)
    screen.blit(label,label.get_rect(center=position) if center else position)

def wrap(value,width,size,bold=False):
    lines=[]
    for paragraph in value.split('\n'):
        line=''
        for word in paragraph.split():
            candidate=(line+' '+word).strip()
            if line and theme.ui_font(size,bold).render(candidate,True,INK).get_width()>width:
                lines.append(line);line=word
            else:line=candidate
        lines.append(line)
    return lines

def frame(screen,rect,fill=GRAY):
    theme.draw.rect(screen,fill,rect)
    theme.draw.line(screen,(244,244,244),rect.topleft,rect.topright,2)
    theme.draw.line(screen,(244,244,244),rect.topleft,rect.bottomleft,2)
    theme.draw.line(screen,(125,125,125),rect.bottomleft,rect.bottomright,2)
    theme.draw.line(screen,(125,125,125),rect.topright,rect.bottomright,2)

def button(screen,rect,label,size=17):
    frame(screen,rect)
    inner=rect.inflate(-7,-7)
    theme.draw.rect(screen,(174,174,174),inner,1)
    text(screen,label,rect.center,size,(25,25,25),bold=True,center=True)

def cell_rect(row,column,right=True):
    return pygame.Rect((445 if right else 42)+column*CELL_WIDTH,ROW_TOP+row*ROW_HEIGHT,68,34)

def bank_option_rect(index):
    column,row=divmod(index,4)
    return pygame.Rect(25+column*192,571+row*27,182,25)

def digital_clock(screen,seconds):
    rect=pygame.Rect(849,60,132,60);frame(screen,rect,(170,170,170))
    theme.draw.rect(screen,(0,0,0),rect.inflate(-10,-10))
    value=f'{int(seconds)//60:02d}:{int(seconds)%60:02d}'
    for index,char in enumerate(value):
        x=861+index*23;y=73;w=18;h=32
        if char==':':
            for dy in (10,24):theme.draw.circle(screen,(20,235,35),(x+8,y+dy),2)
            continue
        active={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg',
                '5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg'}[char]
        segments={'a':((x+3,y),(x+w-3,y)),'b':((x+w,y+3),(x+w,y+h//2-3)),
                  'c':((x+w,y+h//2+3),(x+w,y+h-3)),'d':((x+3,y+h),(x+w-3,y+h)),
                  'e':((x,y+h//2+3),(x,y+h-3)),'f':((x,y+3),(x,y+h//2-3)),
                  'g':((x+3,y+h//2),(x+w-3,y+h//2))}
        for name,(start,end) in segments.items():
            theme.draw.line(screen,(20,225,35) if name in active else (0,42,5),start,end,3)

def draw_grid(screen,session):
    frame(screen,pygame.Rect(16,51,812,486))
    theme.draw.rect(screen,PAPER,(31,64,383,456))
    theme.draw.rect(screen,PAPER,(434,64,380,456))
    for row_index,row in enumerate(session.pages[session.page_index]):
        for right,values,marks in ((False,row['left'],row['reference_marks']),(True,row['right'],row['marks'])):
            for column,(value,marked) in enumerate(zip(values,marks)):
                rect=cell_rect(row_index,column,right)
                text(screen,value,rect.center,19,INK,bold=True,center=True)
                if marked:
                    theme.draw.line(screen,(115,115,115),(rect.x+20,rect.bottom-2),(rect.right-16,rect.y+2),2)

def draw_bank(screen,session):
    frame(screen,BANK_RECT,BANK)
    caption='Word bank · one click submits, replaces and reorders · R replay'
    if session.quiz and session.quiz.last_shuffle_at:caption+=f' · shuffled {clock_text(session.quiz.last_shuffle_at)}'
    text(screen,caption,(27,550),12,INK)
    for index,value in enumerate(session.bank_options()):
        rect=bank_option_rect(index)
        size=15
        while size>10 and theme.ui_font(size,True).render(value,True,INK).get_width()>rect.width-4:size-=1
        locked=value in session.answered_words
        text(screen,value,rect.center,size,(115,115,115) if locked else INK,bold=True,center=True)
        if session.selected_word==index or value in session.answered_words:
            theme.draw.line(screen,(105,105,105),(rect.x+3,rect.bottom-1),(rect.right-3,rect.bottom-1),2)

def draw_prompt(screen,session):
    task=session.quiz.response_task(session.elapsed()) if session.quiz else None
    visible=session.settings['show_text'] or not session.settings['voice'] or session.audio_failed
    if task and visible:
        value=(f'At {clock_text(task.due_at)}: ' if task.due_at is not None else '')+task.prompt
        size=13
        lines=wrap(value,130,size)
        while len(lines)*14>QUESTION_RECT.height and size>10:
            size-=1;lines=wrap(value,130,size)
        for i,line in enumerate(lines):text(screen,line,(QUESTION_RECT.x,QUESTION_RECT.y+i*14),size,INK)
    feedback=session.quiz.feedback if session.quiz else ''
    if session.audio_failed:feedback='Audio unavailable. Text enabled.'
    if not (task and visible):
        for i,line in enumerate(wrap(feedback,126,12)[:5]):text(screen,line,(851,350+i*16),12,INK)

def draw_popup(screen,kind):
    frame(screen,DIALOG_RECT,PAPER)
    title='Address and Telephone Book' if kind==2 else 'Appointment calendar for next week:'
    text(screen,title,(454,91),23,(0,0,0),bold=True,center=True)
    if kind==2:
        xs=(108,302,532,678);widths=(190,226,142,126)
        for x,heading in zip(xs,('Name','Address','City','Phone')):text(screen,heading,(x,122),17,(0,0,0),bold=True)
        for row,contact in enumerate(CONTACTS):
            y=151+row*27
            theme.draw.line(screen,(185,185,185),(108,y+23),(800,y+23))
            for x,width,value in zip(xs,widths,contact[:4]):
                size=15
                while size>11 and theme.ui_font(size,True).render(value,True,INK).get_width()>width-4:size-=1
                text(screen,value,(x,y),size,(30,30,30),bold=True)
    else:
        y=125
        for day,entries in CALENDAR:
            theme.draw.line(screen,(30,30,30),(108,y),(800,y),2)
            text(screen,day,(108,y+6),17,(0,0,0),bold=True)
            for period,entry in zip(('AM','PM','Evening'),entries):
                lines=wrap(entry,468,14,bold=True)
                text(screen,period,(258,y+5),14,(0,0,0),bold=True)
                for i,line in enumerate(lines):text(screen,line,(324,y+5+i*17),14,(0,0,0),bold=True)
                y+=max(23,len(lines)*17+5)
            y+=3
    button(screen,CLOSE_BUTTON,'Close')

def draw_session(screen,session):
    screen.fill((250,250,250))
    theme.draw.rect(screen,theme.NAVY,(0,0,1000,42))
    theme.draw_logo(screen,pygame.Rect(14,5,87,31),padding=4)
    text(screen,'MH Multi-Capacity',(460,21),23,theme.TEXT,bold=True,center=True)
    from .session_record import APP_VERSION
    text(screen,APP_VERSION,(690,13),13,theme.MUTED)
    for rect,label in ((PAUSE_BUTTON,'Pause'),(EXIT_BUTTON,'Exit')):text(screen,label,rect.center,16,theme.TEXT,center=True)
    draw_grid(screen,session);draw_bank(screen,session);draw_prompt(screen,session)
    digital_clock(screen,session.elapsed())
    text(screen,f'Page {session.page_index+1} / 6 · 6:00',(915,135),12,INK,center=True)
    if session.quiz:text(screen,f'Questions {session.quiz.metrics()["questions_presented"]} / {len(session.quiz.tasks)}',(915,155),12,INK,center=True)
    button(screen,CALENDAR_BUTTON,'Calendar')
    button(screen,PHONE_BUTTON,'Teleph. book')
    button(screen,NEXT_BUTTON,'Next' if session.page_index<5 else 'Finish')
    if session.active_tab:draw_popup(screen,session.active_tab)

def handle_click(session,position):
    if PAUSE_BUTTON.collidepoint(position) or EXIT_BUTTON.collidepoint(position):return 'pause'
    if CALENDAR_BUTTON.collidepoint(position):session.active_tab=0 if session.active_tab==1 else 1;return None
    if PHONE_BUTTON.collidepoint(position):session.active_tab=0 if session.active_tab==2 else 2;return None
    if session.active_tab:
        if CLOSE_BUTTON.collidepoint(position):session.active_tab=0
        return None
    if NEXT_BUTTON.collidepoint(position):return 'submit'
    for i in range(len(session.bank_options())):
        if bank_option_rect(i).collidepoint(position):
            session.answer_question(i)
            return None
    for row in range(10):
        for column in range(5):
            if cell_rect(row,column).collidepoint(position):session.toggle(row,column);return None
    return None
