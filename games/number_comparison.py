"""Six-page mouse-operated number comparison trial."""
import csv
from datetime import datetime
from functools import lru_cache
import json
import math
import random
import uuid

import pygame
from . import theme, session_record, session_settings
from .multi_capacity_data import CONTACTS as REFERENCE_CONTACTS, CALENDAR as REFERENCE_CALENDAR, ANSWER_POOL
from .multi_capacity_tasks import TaskSession, clock_text
from .question_speech import SpeechPlayer


PAGE_COUNT = 6
PAGE_LIMIT_SECONDS = 210
ROWS_PER_PAGE = 10
NUMBERS_PER_SIDE = 5
CELL_WIDTH = 59
ROW_TOP = 238
ROW_HEIGHT = 31
NEXT_BUTTON = pygame.Rect(786, 632, 186, 44)
TAB_RECTS = tuple(pygame.Rect(32 + index * 222, 131, 222, 36) for index in range(3))
PAUSE_BUTTON = pygame.Rect(824, 8, 78, 32)
EXIT_BUTTON = pygame.Rect(910, 8, 66, 32)
WORKSPACE = (250, 251, 253)
TABLE_ALT = (237, 242, 247)
TABLE_LINE = (160, 174, 188)
BANK_RECT = pygame.Rect(720, 210, 252, 340)
PHONE_COLUMNS = ("Name", "Address", "City", "Phone")
PAPER = (222, 237, 245)
PAPER_ALT = (206, 223, 234)
PAPER_INK = (10, 30, 61)
CONTACTS = tuple(contact[:4] for contact in REFERENCE_CONTACTS)
CALENDAR = REFERENCE_CALENDAR
ANSWER_BUTTON = pygame.Rect(730, 590, 232, 35)
DEFAULT_SETTINGS = {'multi_task': True, 'question_count': 0, 'voice': True,
                    'show_text': False, 'timing_tolerance': 2}


def generate_row(rng):
    prefix = str(rng.randint(10, 99))
    suffixes = rng.sample(range(100), 7)
    values = [prefix + f"{suffix:02d}" for suffix in suffixes]
    unique_count = rng.randint(4, 5)
    left = values[:unique_count]
    left += rng.choices(left, k=NUMBERS_PER_SIDE - len(left))
    rng.shuffle(left)
    target_count = rng.randint(2, 3)
    candidates = list(dict.fromkeys(left))
    if target_count == 3:
        candidates = [value for value in candidates if left.count(value) == 1]
    targets = set(rng.sample(candidates, target_count))
    # Every target occurs on the right. At least one non-target remains.
    non_targets = [value for value in values if value not in targets]
    right = sorted(targets) + [rng.choice(non_targets)]
    right += rng.choices(values, k=NUMBERS_PER_SIDE - len(right))
    rng.shuffle(right)
    return {"left": left, "reference_marks": [value in targets for value in left],
            "right": right, "marks": [False] * NUMBERS_PER_SIDE}


def generate_pages(rng=None):
    rng = rng or random.Random()
    return [[generate_row(rng) for _ in range(ROWS_PER_PAGE)] for _ in range(PAGE_COUNT)]


def row_truth(row):
    targets = {value for value, marked in zip(row["left"], row["reference_marks"]) if marked}
    return [value in targets for value in row["right"]]


def score_page(rows):
    correct = wrong = missed = correct_rejections = 0
    for row in rows:
        for marked, target in zip(row["marks"], row_truth(row)):
            if marked and target:
                correct += 1
            elif marked:
                wrong += 1
            elif target:
                missed += 1
            else:
                correct_rejections += 1
    return dict(correct=correct, wrong=wrong, missed=missed, correct_rejections=correct_rejections)


class Session:
    def __init__(self, rng=None, started=None, settings=None):
        rng = rng or random.Random()
        self.settings = {**DEFAULT_SETTINGS, **(settings or {})}
        self.pages = generate_pages(rng)
        self.page_index = 0
        self.page_results = []
        self.started = pygame.time.get_ticks() if started is None else started
        self.paused_ms = 0
        self.page_started = 0.0
        self.finished_seconds = None
        self.record = None
        self.active_tab = 0
        self.selected_word = None
        self.session_log = session_record.SessionLog("number_comparison",
            {"pages": PAGE_COUNT, "rows_per_page": ROWS_PER_PAGE, "numbers_per_side": NUMBERS_PER_SIDE,
             "page_limit_seconds": PAGE_LIMIT_SECONDS, **self.settings},
            scoring={"version": "multi-capacity-v1", "number_comparison_separate": True,
                     "timed_answer_tolerance_seconds": self.settings['timing_tolerance']})
        self.last_clicks = {}
        self.quiz = TaskSession(rng, count=self.settings['question_count'] or None,
                               tolerance=self.settings['timing_tolerance'],emit=self.session_log.event) if self.settings['multi_task'] else None
        self.presentation_task = None
        self.speech = None
        self.audio_failed = False

    def bank_options(self):
        return self.presentation_task.options if self.presentation_task else ANSWER_POOL[:20]

    def update_questions(self, now=None):
        if not self.quiz or self.finished_seconds is not None:return
        elapsed = self.elapsed(now)
        for task in self.quiz.tick(elapsed):
            self.presentation_task = task
            self.selected_word = None
            if self.speech is None or not self.speech.start(task):
                self.audio_failed = bool(self.settings['voice'])
                self.quiz.audio_finished(task, elapsed)
                if self.audio_failed:
                    self.session_log.event('question_audio_failure',elapsed,question_id=task.question_id)
        if self.speech:
            if self.speech.task is not None and self.speech.task.status != 'active':
                self.speech.stop()
            task = self.speech.update()
            if task:self.quiz.audio_finished(task,elapsed)

    def answer_question(self):
        self.update_questions()
        if self.quiz is None or self.selected_word is None:return
        outcome = self.quiz.answer(self.bank_options()[self.selected_word], self.elapsed())
        if outcome in ('correct','wrong'):
            self.selected_word = None
        return outcome

    def finish_questions(self, elapsed):
        if self.quiz:self.quiz.finish(elapsed)
        if self.speech:self.speech.stop()

    def elapsed(self, now=None):
        if self.finished_seconds is not None:
            return self.finished_seconds
        now = pygame.time.get_ticks() if now is None else now
        return max(0, (now - self.started - self.paused_ms) / 1000)

    def toggle(self, row, column):
        if self.finished_seconds is None:
            marks = self.pages[self.page_index][row]["marks"]
            marks[column] = not marks[column]
            t = self.elapsed()
            self.last_clicks[(self.page_index, row, column)] = t
            self.session_log.event("selection_on" if marks[column] else "selection_off", t,
                page=self.page_index + 1, row=row + 1, column=column + 1,
                value=self.pages[self.page_index][row]["right"][column])

    def page_remaining(self, now=None):
        return max(0.0, PAGE_LIMIT_SECONDS - (self.elapsed(now) - self.page_started))

    def advance_if_due(self, now=None):
        if self.finished_seconds is None and self.page_remaining(now) <= 0:
            self.submit(now, reason="timeout")
            return True
        return False

    def submit(self, now=None, reason="manual"):
        if self.finished_seconds is not None:
            return True
        elapsed = self.elapsed(now)
        for row_index, row in enumerate(self.pages[self.page_index]):
            for column, (marked, target) in enumerate(zip(row["marks"], row_truth(row))):
                details = dict(page=self.page_index + 1, row=row_index + 1, column=column + 1,
                               value=row["right"][column])
                clicked_at = self.last_clicks.get((self.page_index, row_index, column), elapsed)
                if marked and target:
                    self.session_log.event("correct", clicked_at, **details)
                elif marked:
                    self.session_log.event("wrong_delete", clicked_at, **details)
                elif target:
                    self.session_log.event("missed_delete", elapsed, time_is_submission=True, **details)
        self.session_log.event("page_submit", elapsed, page=self.page_index + 1, reason=reason)
        result = score_page(self.pages[self.page_index])
        result.update(page=self.page_index + 1, submission_reason=reason, duration_seconds=round(elapsed - self.page_started, 3))
        self.page_results.append(result)
        self.page_started = elapsed
        if self.page_index == PAGE_COUNT - 1:
            self.finish_questions(elapsed)
            self.finished_seconds = elapsed
            return True
        self.page_index += 1
        return False

    def save_telemetry(self, status="completed", legacy_path=None):
        self.finish_questions(self.elapsed())
        totals = {key: sum(page[key] for page in self.page_results)
                  for key in ("correct", "wrong", "missed", "correct_rejections")}
        targets = totals["correct"] + totals["missed"]
        cells = len(self.page_results) * ROWS_PER_PAGE * NUMBERS_PER_SIDE
        metrics = dict(**totals, pages_completed=len(self.page_results), targets=targets,
            hit_rate_percent=round(totals["correct"] / targets * 100, 3) if targets else None,
            accuracy_percent=round((totals["correct"] + totals["correct_rejections"]) / cells * 100, 3) if cells else None)
        if self.quiz:metrics.update(self.quiz.metrics())
        self.session_log.finish(metrics, self.elapsed(), status, legacy_path,
                                details={"pages": self.pages, "page_results": self.page_results,
                                         "questions": self.quiz.records() if self.quiz else [],
                                         "unsubmitted_page": self.page_index + 1 if status != "completed" else None})

    def make_record(self):
        if self.finished_seconds is None:
            raise ValueError("All six pages must be submitted before saving.")
        if self.record is None:
            totals = {key: sum(page[key] for page in self.page_results)
                      for key in ("correct", "wrong", "missed", "correct_rejections")}
            targets = totals["correct"] + totals["missed"]
            cells = PAGE_COUNT * ROWS_PER_PAGE * NUMBERS_PER_SIDE
            now = datetime.now()
            self.record = dict(
                session_id=self.session_log.record_id, app_version="v0.9.0", date=now.strftime("%Y-%m-%d"),
                time=now.strftime("%H:%M:%S"), duration_seconds=round(self.finished_seconds, 3),
                status="completed", pages_completed=PAGE_COUNT, targets=targets,
                accuracy_percent=round((totals["correct"] + totals["correct_rejections"]) / cells * 100, 2),
                hit_rate_percent=round(totals["correct"] / targets * 100, 2) if targets else 0,
                **totals,
            )
            if self.quiz:self.record.update(self.quiz.metrics())
        return self.record


CSV_FIELDS = ("date", "time", "duration_seconds", "pages_completed", "correct", "wrong", "missed",
              "correct_rejections", "targets", "hit_rate_percent", "accuracy_percent", "status", "session_id")


def _save_legacy_session(session):
    record = session.make_record()
    csv_path = theme.result_path("number_comparison.csv")
    # A second export after an interrupted save must not duplicate the CSV row.
    exists = csv_path.is_file() and csv_path.stat().st_size > 0
    recorded = False
    if exists:
        with csv_path.open(newline="", encoding="utf-8-sig") as stream:
            recorded = any(row.get("session_id") == record["session_id"] for row in csv.DictReader(stream))
    if not recorded:
        with csv_path.open("a", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, extrasaction="ignore")
            if not exists:
                writer.writeheader()
            writer.writerow(record)
    directory = theme.result_path("comparison_details")
    directory.mkdir(parents=True, exist_ok=True)
    detail = dict(record=record, page_results=session.page_results, pages=session.pages)
    (directory / (record["session_id"] + ".json")).write_text(
        json.dumps(detail, ensure_ascii=False, indent=2), encoding="utf-8")


def save_session(session):
    legacy = None
    try:
        _save_legacy_session(session)
        legacy = theme.result_path("number_comparison.csv")
    finally:
        session.save_telemetry(legacy_path=legacy)
    if session.session_log.error:
        raise OSError(session.session_log.error)


def time_text(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def text(screen, content, position, size=18, color=theme.TEXT, center=False, bold=False):
    label = theme.ui_font(size, bold).render(content, True, color)
    screen.blit(label, label.get_rect(center=position) if center else position)


def button(screen, rect, content):
    theme.draw.rect(screen, theme.SELECTED, rect, border_radius=6)
    theme.draw.rect(screen, theme.CYAN, rect, 1, border_radius=6)
    text(screen, content, rect.center, 20, center=True, bold=True)


def cell_rect(row, column, right=True):
    return pygame.Rect((385 if right else 65) + column * CELL_WIDTH,
                       ROW_TOP + row * ROW_HEIGHT, CELL_WIDTH - 3, ROW_HEIGHT - 3)


def crossed_number(screen, value, rect, marked, interactive=False):
    ink = PAPER_INK
    text(screen, value, rect.center, 18, ink, center=True, bold=True)
    if marked:
        theme.draw.line(screen, ink, (rect.x + 4, rect.centery + 7), (rect.right - 4, rect.centery - 7), 2)


def bank_option_rect(index):
    return pygame.Rect(BANK_RECT.x + 5 + (index % 2) * 122,
                       BANK_RECT.y + 7 + (index // 2) * 33, 120, 31)


@lru_cache(maxsize=1)
def clock_font():
    return theme.rendering.system_font("Consolas", 29)


def draw_comparison(screen, session):
    text(screen, "左側已劃線的是目標；點擊右側相同數字劃除。", (365, 194), 17, PAPER_INK, center=True)
    text(screen, "參照區", (206, 225), 16, PAPER_INK, center=True)
    text(screen, "作答區", (531, 225), 16, PAPER_INK, center=True)
    for row_index, row in enumerate(session.pages[session.page_index]):
        y = ROW_TOP + row_index * ROW_HEIGHT
        theme.draw.rect(screen, WORKSPACE if row_index % 2 == 0 else TABLE_ALT, (32, y, 664, ROW_HEIGHT))
        text(screen, str(row_index + 1).zfill(2), (36, y + 7), 12, PAPER_INK)
        for column in range(NUMBERS_PER_SIDE):
            crossed_number(screen, row["left"][column], cell_rect(row_index, column, False), row["reference_marks"][column])
            crossed_number(screen, row["right"][column], cell_rect(row_index, column), row["marks"][column], True)
    theme.draw.line(screen, TABLE_LINE, (368, ROW_TOP), (368, ROW_TOP + ROWS_PER_PAGE * ROW_HEIGHT))
    marked = sum(sum(row["marks"]) for row in session.pages[session.page_index])
    text(screen, f"本頁已劃除 {marked} 個・3:30 自動換頁，可提前繼續", (32, 550), 13, PAPER_INK)


def fitted_text(screen, content, rect, size=12, color=PAPER_INK, bold=False):
    while size > 8 and theme.ui_font(size,bold).render(content,True,color).get_width() > rect.width - 4:
        size -= 1
    label = theme.ui_font(size,bold).render(content,True,color)
    screen.blit(label, label.get_rect(midleft=(rect.x+2,rect.centery)))


def draw_calendar(screen):
    text(screen, "Appointment calendar for next week", (365, 194), 19, PAPER_INK, center=True, bold=True)
    for day_index, (day, entries) in enumerate(CALENDAR):
        y = 221 + day_index * 66
        theme.draw.line(screen, TABLE_LINE, (40,y-4),(696,y-4))
        text(screen,day,(42,y+2),14,PAPER_INK,bold=True)
        for period,(part,entry) in enumerate(zip(('AM','PM','Evening'),entries)):
            fitted_text(screen,part,pygame.Rect(151,y+period*22,64,22),12)
            fitted_text(screen,entry,pygame.Rect(220,y+period*22,476,22),13)


def draw_phone_book(screen):
    text(screen,"Address and Telephone Book",(365,194),20,PAPER_INK,center=True,bold=True)
    columns=(40,204,420,566)
    widths=(160,212,142,130)
    for x,width,heading in zip(columns,widths,PHONE_COLUMNS):
        fitted_text(screen,heading,pygame.Rect(x,216,width,22),13,bold=True)
    for row_index,row in enumerate(CONTACTS):
        y=242+row_index*19
        theme.draw.line(screen,TABLE_LINE,(40,y-1),(696,y-1))
        for x,width,value in zip(columns,widths,row):
            fitted_text(screen,value,pygame.Rect(x,y,width,19),13)


def wrapped_lines(content,width,size=14):
    lines=[];line=''
    for word in content.split():
        proposed=(line+' '+word).strip()
        if line and theme.ui_font(size).render(proposed,True,PAPER_INK).get_width()>width:
            lines.append(line);line=word
        else:line=proposed
    if line:lines.append(line)
    return lines


def draw_question_panel(screen,session):
    rect=pygame.Rect(32,572,664,56)
    theme.draw.rect(screen,(232,241,247),rect,border_radius=4)
    if not session.quiz:
        caption='Number comparison only. Calendar and telephone book remain available.'
    elif session.presentation_task is None:
        caption='Keep comparing numbers. Listen for the first question at 0:20.'
    else:
        task=session.presentation_task
        show_text=session.settings['show_text'] or not session.settings['voice'] or session.audio_failed
        if task.status=='active':
            timing=f'When the clock reads {clock_text(task.due_at)}, ' if task.due_at is not None else 'Answer now: '
            caption=timing+task.prompt if show_text else 'Listen to the question. Answer at the requested time.'
        else:caption='This question is closed. Keep comparing numbers and wait for the next question.'
    for i,line in enumerate(wrapped_lines(caption,644,size=13)[:3]):
        text(screen,line,(42,575+i*16),13,PAPER_INK)
    feedback=session.quiz.feedback if session.quiz else ''
    if session.audio_failed:feedback='Audio unavailable; showing question text.'
    if feedback:
        for i,line in enumerate(wrapped_lines(feedback,248,size=12)[:3]):
            text(screen,line,(720,121+i*15),12,PAPER_INK)


def draw_session(screen, session):
    screen.fill(WORKSPACE)
    theme.draw.rect(screen,theme.NAVY,(0,0,1000,49))
    text(screen,'Time: '+time_text(session.elapsed()),(24,12),18)
    text(screen,'MH Multi-Capacity｜刪數字與問答',(500,24),22,center=True,bold=True)
    for rect,caption in ((PAUSE_BUTTON,'Pause'),(EXIT_BUTTON,'Exit')):
        text(screen,caption,rect.center,17,center=True)
    clock_rect=pygame.Rect(32,79,112,39)
    theme.draw.rect(screen,(25,30,35),clock_rect)
    theme.draw.rect(screen,TABLE_LINE,clock_rect,2)
    clock_label=clock_font().render(time_text(session.elapsed()),True,(244,250,255))
    screen.blit(clock_label,clock_label.get_rect(center=clock_rect.center))
    text(screen,f'第 {session.page_index+1} / {PAGE_COUNT} 頁',(165,88),19,PAPER_INK)
    text(screen,f'本頁剩餘 {time_text(math.ceil(session.page_remaining()))}',(380,88),19,PAPER_INK)
    presented=session.quiz.metrics()['questions_presented'] if session.quiz else 0
    total=len(session.quiz.tasks) if session.quiz else 0
    text(screen,f'問答 {presented} / {total}',(720,89),18,PAPER_INK)
    text(screen,session_record.APP_VERSION,(720,65),12,PAPER_INK)
    for index,(rect,caption) in enumerate(zip(TAB_RECTS,('Comparison Task','Calendar','Telephone book'))):
        theme.draw.rect(screen,(44,92,159) if session.active_tab==index else theme.NAVY,rect)
        theme.draw.rect(screen,TABLE_LINE,rect,1)
        text(screen,caption,rect.center,18,center=True,bold=session.active_tab==index)
    if session.active_tab==0:draw_comparison(screen,session)
    elif session.active_tab==1:draw_calendar(screen)
    else:draw_phone_book(screen)
    text(screen,'Word bank / Answer options',(846,194),17,PAPER_INK,center=True,bold=True)
    theme.draw.rect(screen,(230,234,238),BANK_RECT)
    theme.draw.rect(screen,TABLE_LINE,BANK_RECT,1)
    options=session.bank_options()
    for index,value in enumerate(options):
        rect=bank_option_rect(index)
        selected=session.selected_word==index
        if selected:theme.draw.rect(screen,theme.SELECTED,rect,border_radius=3)
        fitted_text(screen,value,rect,12,theme.TEXT if selected else PAPER_INK,bold=True)
    slot=pygame.Rect(730,557,232,28)
    theme.draw.rect(screen,(30,34,40),slot)
    if session.selected_word is not None:
        fitted_text(screen,options[session.selected_word],slot,15,theme.TEXT)
    button(screen,ANSWER_BUTTON,'Answer / 送出')
    caption=('完成六頁' if session.page_index==PAGE_COUNT-1 else 'Continue →') if session.active_tab==0 else '回到刪數字'
    button(screen,NEXT_BUTTON,caption)
    draw_question_panel(screen,session)
    text(screen,'Esc 暫停   F11 全螢幕   Enter 送出答案   R 重播語音',(32,637),14,PAPER_INK)
    text(screen,'依左上總時鐘回答；刪數字與問答分開計分。提前完成六頁會結束本局。',(32,664),13,PAPER_INK)


def handle_click(session, position):
    """Only the comparison grid and its Continue button can change scored answers."""
    if PAUSE_BUTTON.collidepoint(position):
        return "pause"
    if EXIT_BUTTON.collidepoint(position):
        return "pause"
    for index, rect in enumerate(TAB_RECTS):
        if rect.collidepoint(position):
            session.active_tab = index
            return None
    for index in range(len(session.bank_options())):
        if bank_option_rect(index).collidepoint(position):
            session.selected_word = None if session.selected_word == index else index
            return None
    if ANSWER_BUTTON.collidepoint(position):
        session.answer_question()
        return None
    if NEXT_BUTTON.collidepoint(position):
        if session.active_tab != 0:
            session.active_tab = 0
            return None
        return "submit"
    if session.active_tab == 0:
        for row in range(ROWS_PER_PAGE):
            for column in range(NUMBERS_PER_SIDE):
                if cell_rect(row, column).collidepoint(position):
                    session.toggle(row, column)
    return None


def draw_preview(screen, rect):
    theme.draw.rect(screen, WORKSPACE, rect, border_radius=6)
    samples = (("5421", "5428", "5436", "5471", "5485"),
               ("8362", "8316", "8329", "8381", "8314"),
               ("2718", "2793", "2742", "2705", "2766"))
    left_width = rect.width * 0.70
    bank_left = rect.x + left_width + 12
    theme.draw.rect(screen, theme.NAVY, (rect.x + 8, rect.y + 10, left_width, 29))
    text(screen, "Comparison  |  Calendar  |  Phone book", (rect.x + 16, rect.y + 17), 12)
    text(screen, "參照區", (rect.x + 18, rect.y + 49), 14, PAPER_INK, bold=True)
    text(screen, "點擊劃除", (rect.x + left_width / 2 + 10, rect.y + 49), 14, PAPER_INK, bold=True)
    text(screen, "Word bank", (bank_left + 5, rect.y + 18), 14, PAPER_INK, bold=True)
    theme.draw.rect(screen, (230, 234, 238), (bank_left, rect.y + 48, rect.width - left_width - 22, rect.height - 66))
    for index, caption in enumerate(("London  168-0430", "Dentist  10:30 AM", "Sony  1220", "Swimming  21", "Typewriter  10")):
        text(screen, caption, (bank_left + 6, rect.y + 65 + index * 31), 12, PAPER_INK)
    for row_index, values in enumerate(samples):
        for side in range(2):
            displayed = values if side == 0 else tuple(values[index] for index in (2, 4, 0, 3, 1))
            for column, value in enumerate(displayed):
                x = rect.x + 8 + side * (left_width / 2) + column * (left_width / 10 - 1)
                cell = pygame.Rect(x, rect.y + 83 + row_index * 53, left_width / 10 - 3, 35)
                text(screen, value, cell.center, 12, PAPER_INK, center=True, bold=True)
                if value in (values[0], values[2]):
                    theme.draw.line(screen, PAPER_INK, (cell.x + 3, cell.centery + 5), (cell.right - 3, cell.centery - 5), 2)
    theme.draw.line(screen, TABLE_LINE, (rect.x + left_width / 2, rect.y + 77), (rect.x + left_width / 2, rect.bottom - 24))


def intro(screen):
    clock = pygame.time.Clock()
    start = pygame.Rect(310, 580, 380, 52)
    while True:
        theme.draw_menu_background(screen)
        text(screen, "Multi-Capacity｜刪數字與問答", (500, 114), 33, center=True, bold=True)
        draw_preview(screen, pygame.Rect(210, 161, 580, 267))
        text(screen, "每列左右各五個數字，找出右側與左側劃線目標相同的數字。", (500, 462), 19, center=True)
        text(screen, "同一列前兩位固定；每頁 10 列，共六頁；每頁限時 3:30，空白也換頁。", (500, 501), 19, center=True)
        text(screen, "50 題題庫，每局抽 12～15 題；英文語音，題目文字可選擇顯示。", (500, 540), 17, theme.MUTED, center=True)
        button(screen, start, "前往練習設定")
        text(screen, "Enter 開始    Esc 返回", (500, 662), 17, theme.MUTED, center=True)
        theme.present()
        clock.tick(60)
        for event in theme.events():
            if theme.handle_display_event(event):
                continue
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                return False
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and start.collidepoint(event.pos):
                return True


def pause(screen, session):
    clock = pygame.time.Clock()
    paused_seconds = session.elapsed()
    resume = pygame.Rect(285, 420, 195, 48)
    leave = pygame.Rect(520, 420, 195, 48)
    while True:
        theme.draw_menu_background(screen)
        text(screen, "練習已暫停", (500, 230), 34, center=True, bold=True)
        text(screen, f"目前 {time_text(paused_seconds)}・第 {session.page_index + 1} / 6 頁", (500, 294), 24, center=True)
        text(screen, "返回選單會保存為提前結束；未提交頁不列入分數。", (500, 350), 19, theme.MUTED, center=True)
        button(screen, resume, "繼續練習")
        button(screen, leave, "放棄並返回")
        theme.present()
        clock.tick(60)
        for event in theme.events():
            if theme.handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                    return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if resume.collidepoint(event.pos):
                    return True
                if leave.collidepoint(event.pos):
                    return False


def draw_results(screen, session, status):
    record = session.make_record()
    theme.draw_menu_background(screen)
    text(screen, "Multi-Capacity｜六頁完成", (500, 108), 34, center=True, bold=True)
    text(screen, f"總時間 {time_text(record['duration_seconds'])}    命中率 {record['hit_rate_percent']:.2f}%", (500, 166), 25, theme.CYAN, center=True)
    text(screen, f"正確劃除 {record['correct']}    誤刪 {record['wrong']}    漏刪 {record['missed']}", (500, 211), 22, center=True)
    if session.quiz:
        metric=session.quiz.metrics()
        text(screen,f"問答：正確 {metric['question_correct']}　答錯 {metric['question_wrong']}　漏答 {metric['question_missed']}",(500,246),19,theme.CYAN,center=True)
        text(screen,f"提早作答 {metric['question_early_attempts']} 次；尚未出題 {metric['questions_not_presented']} 題（不列入分數）",(500,530),16,theme.MUTED,center=True)
    else:
        text(screen,"刪數字單項模式；每頁 50 個判斷，六頁共 300 個。",(500,251),17,theme.MUTED,center=True)
    for index, heading in enumerate(("頁數", "本頁時間", "正確劃除", "誤刪", "漏刪")):
        text(screen, heading, (140 + index * 180, 300), 19, theme.CYAN, center=True)
    for index, page in enumerate(session.page_results):
        y = 334 + index * 34
        theme.draw.rect(screen, theme.CHARCOAL, (58, y - 14, 884, 31), border_radius=4)
        values = (str(page["page"]), time_text(page["duration_seconds"]), str(page["correct"]), str(page["wrong"]), str(page["missed"]))
        for column, value in enumerate(values):
            text(screen, value, (140 + column * 180, y), 19, center=True)
    text(screen, status, (500, 554), 16, theme.MUTED, center=True)
    for rect, caption in ((pygame.Rect(220, 573, 280, 25), "T 當次報告 / 錯誤時間軸"),
                          (pygame.Rect(510, 573, 270, 25), "L 學習曲線")):
        theme.draw.rect(screen, theme.SELECTED, rect, border_radius=4)
        text(screen, caption, rect.center, 15, theme.CYAN, center=True)
    button(screen, pygame.Rect(84, 602, 245, 46), "再練一局")
    button(screen, pygame.Rect(378, 602, 245, 46), "成績資料夾")
    button(screen, pygame.Rect(672, 602, 245, 46), "返回主選單")
    text(screen, "Enter 再練    F 開啟成績資料夾    R 重試儲存    Esc 返回", (500, 664), 16, theme.MUTED, center=True)


def result_screen(screen, session):
    clock = pygame.time.Clock()
    def save():
        try:
            save_session(session)
            return "成績已儲存，可從主選單 Results 查看。"
        except (OSError, UnicodeError, csv.Error):
            return "儲存失敗，請關閉正在使用的 CSV，按 R 重試。"
    status = save()
    while True:
        draw_results(screen, session, status)
        session.session_log.capture(screen)
        theme.present()
        clock.tick(60)
        action = None
        for event in theme.events():
            if theme.handle_display_event(event):
                continue
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_t, pygame.K_l):
                session.session_log.open(event.key == pygame.K_l)
                continue
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key == pygame.K_RETURN:
                    return True
                if event.key == pygame.K_r:
                    status = save()
                if event.key == pygame.K_f:
                    action = "folder"
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if pygame.Rect(220, 573, 280, 25).collidepoint(event.pos):
                    session.session_log.open()
                    continue
                if pygame.Rect(510, 573, 270, 25).collidepoint(event.pos):
                    session.session_log.open(True)
                    continue
                if pygame.Rect(84, 602, 245, 46).collidepoint(event.pos):
                    return True
                if pygame.Rect(378, 602, 245, 46).collidepoint(event.pos):
                    action = "folder"
                if pygame.Rect(672, 602, 245, 46).collidepoint(event.pos):
                    return False
            if action == "folder":
                from .results_browser import open_folder
                try:
                    open_folder(theme.result_path("."))
                    status = "已開啟成績資料夾。"
                except OSError:
                    status = "無法開啟成績資料夾。"


def run():
    screen = theme.set_display((1000, 700), "Comparison")
    if not intro(screen):
        return
    settings = session_settings.choose(screen,"Multi-Capacity｜練習設定",[
        ('multi_task','練習模式',[('刪數字＋語音問答',True),('只練刪數字',False)],0),
        ('question_count','每局問題數',[('隨機 12～15 題',0)]+[(f'{n} 題',n) for n in range(12,16)],0),
        ('voice','英文語音',[('開啟',True),('關閉（文字練習）',False)],0),
        ('show_text','顯示題目文字',[('關閉',False),('開啟',True)],0),
        ('timing_tolerance','指定時間容許誤差',[(f'前後 {n} 秒',n) for n in (1,2,3,5)],1),
    ])
    if settings is None:return
    clock = pygame.time.Clock()
    while True:
        session = Session(settings=settings)
        session.speech = SpeechPlayer(settings['voice'])
        complete = False
        while not complete:
            session.update_questions()
            if session.advance_if_due():
                complete = session.finished_seconds is not None
                # Discard clicks aimed at the page that has just expired.
                pygame.event.clear((pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP))
                if complete:
                    break
            draw_session(screen, session)
            theme.present()
            clock.tick(60)
            for event in theme.events():
                if session.advance_if_due():
                    complete = session.finished_seconds is not None
                    pygame.event.clear((pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP))
                    break
                if theme.handle_display_event(event):
                    continue
                if event.type == pygame.QUIT:
                    session.save_telemetry("aborted")
                    return
                action = None
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    action = "pause"
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    action = handle_click(session, event.pos)
                if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    session.answer_question()
                if event.type == pygame.KEYDOWN and event.key == pygame.K_r and session.quiz and session.quiz.active:
                    if session.speech:session.speech.start(session.quiz.active)
                if action == "pause":
                    if session.speech:session.speech.pause()
                    paused_at = pygame.time.get_ticks()
                    if not pause(screen, session):
                        session.paused_ms += pygame.time.get_ticks() - paused_at
                        session.save_telemetry("aborted")
                        return
                    session.paused_ms += pygame.time.get_ticks() - paused_at
                    if session.speech:session.speech.resume()
                    # Ignore clicks queued before/during the pause transition.
                    break
                if action == "submit":
                    complete = session.submit()
                    # One click advances one page, even with queued double-clicks.
                    pygame.event.clear((pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP))
                    break
        if not result_screen(screen, session):
            return
