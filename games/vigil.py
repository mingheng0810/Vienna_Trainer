import csv, math, random, time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
import pygame

if __package__:
    from . import difficulty, session_settings, theme, session_record, response_input
else:
    import difficulty
    import session_settings
    import theme
    import session_record
    import response_input

Difficulty = difficulty.Difficulty

WIDTH, HEIGHT = 1000, 700
FPS = 120
BG = (0, 0, 0)
WHITE = (245, 245, 245)
RING = (155, 160, 168)
pygame.init(); pygame.joystick.init(); clock=pygame.time.Clock()
FONT_L=theme.ui_font(40,bold=True)
FONT_M=theme.ui_font(24,bold=True)
FONT_S=theme.ui_font(18)
BTN_X=0; BTN_O=1
NUM_DOTS=32; CENTER_X=WIDTH//2; CENTER_Y=HEIGHT//2-20; RADIUS=210
BASE_STEP_INTERVAL = 1.2
DOUBLE_JUMPS_PER_LAP=2
RESPONSE_WINDOW = 1.25
VIGIL_TIMING = {
    Difficulty.EASY: (1.5, 1.50),
    Difficulty.STANDARD: (BASE_STEP_INTERVAL, RESPONSE_WINDOW),
    Difficulty.HARD: (25 / NUM_DOTS, 1.00),
    Difficulty.EXPERT: (0.7, 0.80),
}
DIFFICULTY_DETAILS = {
    Difficulty.EASY: "亮點移動較慢，反應時間 1.50 秒",
    Difficulty.STANDARD: "原本的亮點速度，反應時間 1.25 秒",
    Difficulty.HARD: "亮點移動較快，反應時間 1.00 秒",
    Difficulty.EXPERT: "亮點移動最快，反應時間 0.80 秒",
}

@dataclass
class Stats:
    correct:int=0; misses:int=0; false_alarms:int=0; reaction_times:list=field(default_factory=list)
    session_log: object = field(default=None, repr=False)
    input_metrics: dict = field(default_factory=dict)
    @property
    def total_targets(self): return self.correct+self.misses
    @property
    def hit_rate(self): return self.correct/self.total_targets*100.0 if self.total_targets else 0.0
    @property
    def mean_rt(self): return sum(self.reaction_times)/len(self.reaction_times) if self.reaction_times else 0.0
    @property
    def fastest_rt(self): return min(self.reaction_times) if self.reaction_times else 0.0

class Controller:
    def __init__(self): self.joy=None; self.refresh()
    def refresh(self):
        self.joy=None
        if not pygame.joystick.get_init(): pygame.joystick.init()
        if pygame.joystick.get_count()>0:
            self.joy=pygame.joystick.Joystick(0); self.joy.init()
        else: self.joy=None
    def left_y(self):
        try:
            if not self.joy or self.joy.get_numaxes()<2: return 0.0
            pygame.event.pump(); return self.joy.get_axis(1)
        except pygame.error:
            self.joy=None
            return 0.0

def get_screen():
    return theme.set_display((WIDTH, HEIGHT), "VIGIL")

def is_confirm(e): return (e.type==pygame.KEYDOWN and e.key in (pygame.K_RETURN,pygame.K_SPACE)) or (e.type==pygame.JOYBUTTONDOWN and e.button==BTN_X)
def is_back(e): return (e.type==pygame.KEYDOWN and e.key in (pygame.K_ESCAPE,pygame.K_BACKSPACE)) or (e.type==pygame.JOYBUTTONDOWN and e.button==BTN_O)

def dot_positions():
    out=[]
    for i in range(NUM_DOTS):
        a=-math.pi/2+i*(2*math.pi/NUM_DOTS)
        out.append((int(CENTER_X+math.cos(a)*RADIUS),int(CENTER_Y+math.sin(a)*RADIUS)))
    return out
DOTS=dot_positions()

def draw_vigil(screen,active):
    screen.fill(BG)
    for i,(x,y) in enumerate(DOTS):
        if i==active: theme.draw.circle(screen,WHITE,(x,y),9)
        else: theme.draw.circle(screen,RING,(x,y),8,2)

def save_result(stats, duration, level=Difficulty.STANDARD):
    path = theme.result_path(level.result_filename("vigil"))
    exists = path.exists()
    now = datetime.now()
    with open(path,'a',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        if not exists: w.writerow(['date','time','duration_seconds','correct','misses','false_alarms','hit_rate_percent','mean_reaction_seconds','fastest_reaction_seconds'])
        w.writerow([now.strftime('%Y-%m-%d'),now.strftime('%H:%M:%S'),duration,stats.correct,stats.misses,stats.false_alarms,round(stats.hit_rate,2),round(stats.mean_rt,3),round(stats.fastest_rt,3)])

def intro_screen(screen):
    while True:
        theme.draw_menu_background(screen)
        title=FONT_L.render('VIGIL 專注力測驗',True,theme.TEXT); screen.blit(title,(WIDTH//2-title.get_width()//2,95))
        lines=['亮點會沿著 32 個圓圈順時針移動。','一般情況每次跳 1 格。','跳 2 格時，按空白鍵 / Enter / 手把 X，隨即放開。']
        y=230
        for line in lines:
            t=FONT_S.render(line,True,theme.TEXT); screen.blit(t,(WIDTH//2-t.get_width()//2,y)); y+=55
        c=FONT_S.render('空白鍵 / Enter 繼續　Esc 返回｜長按超過 0.3 秒降低練習分數',True,theme.CYAN); screen.blit(c,(WIDTH//2-c.get_width()//2,470))
        theme.present(); clock.tick(FPS)
        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if e.type==pygame.QUIT: return False
            if is_confirm(e): return True
            if is_back(e): return False

def setup_menu(screen, controller, previous=None):
    return session_settings.choose(screen, "白點繞圈圈｜練習設定", [
        ("step_interval", "每格間隔", [
            ("0.70 秒", 0.7), ("0.78 秒", 25 / 32), ("1.00 秒", 1.0),
            ("1.10 秒", 1.1), ("1.20 秒（預設）", 1.2), ("1.30 秒", 1.3),
            ("1.40 秒", 1.4), ("1.50 秒", 1.5),
        ], 4),
        ("response_window", "反應期限", [
            (f"{n:.2f} 秒", n) for n in (0.8, 1.0, 1.25, 1.5, 2.0)
        ], 2),
        ("events_per_hour", "預期事件率（跳兩格）", [
            (f"{n} 次 / hour", n) for n in range(15, 901, 15)
        ], 14),
        ("consecutive", "允許連續兩次跳兩格", [("關閉", False), ("開啟", True)], 1),
        ("minutes", "練習時間", [(f"{n} 分鐘", n) for n in range(1, 31)], 29),
    ], previous, controller)


def pause_menu(screen):
    pygame.event.clear(); pygame.time.delay(120); selected=0; items=[('繼續','continue'),('重新開始','restart'),('回主頁','home')]
    while True:
        theme.draw_menu_background(screen)
        box=pygame.Rect(WIDTH//2-230,HEIGHT//2-180,460,360); theme.draw.rect(screen,theme.CHARCOAL,box,border_radius=16); theme.draw.rect(screen,theme.TEXT,box,1,border_radius=16)
        title=FONT_L.render('暫停',True,theme.TEXT); screen.blit(title,(WIDTH//2-title.get_width()//2,HEIGHT//2-135))
        for i,(label,_) in enumerate(items):
            r=pygame.Rect(WIDTH//2-145,HEIGHT//2-60+i*72,290,52); theme.draw.rect(screen,theme.SELECTED if i==selected else theme.CHARCOAL,r,border_radius=9)
            if i==selected: theme.draw.rect(screen,theme.CYAN,r,2,border_radius=9)
            t=FONT_M.render(label,True,theme.TEXT); screen.blit(t,(r.centerx-t.get_width()//2,r.centery-t.get_height()//2))
        h=FONT_S.render('上下 = 選擇    X = 確認    O = 繼續',True,theme.MUTED); screen.blit(h,(WIDTH//2-h.get_width()//2,HEIGHT//2+150))
        theme.present(); clock.tick(60)
        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if e.type==pygame.QUIT: return 'home'
            if e.type==pygame.KEYDOWN:
                if e.key==pygame.K_UP: selected=(selected-1)%len(items)
                elif e.key==pygame.K_DOWN: selected=(selected+1)%len(items)
                elif e.key in (pygame.K_RETURN,pygame.K_SPACE): return items[selected][1]
                elif e.key==pygame.K_ESCAPE: return 'continue'
            if e.type==pygame.JOYHATMOTION:
                _,hy=e.value
                if hy>0: selected=(selected-1)%len(items)
                elif hy<0: selected=(selected+1)%len(items)
            if e.type==pygame.JOYBUTTONDOWN:
                if e.button==BTN_X: return items[selected][1]
                if e.button==BTN_O: return 'continue'
                if e.button==11: selected=(selected-1)%len(items)
                elif e.button==12: selected=(selected+1)%len(items)

class JumpGenerator:
    def __init__(self, settings):
        self.probability = settings["events_per_hour"] * settings["step_interval"] / 3600
        self.consecutive = settings["consecutive"]
        self.previous = False

    def next(self):
        if not self.consecutive and self.previous:
            self.previous = False
            return False
        # Compensate for the skipped trial to retain the requested long-run rate.
        probability = self.probability if self.consecutive else self.probability / (1 - self.probability)
        self.previous = random.random() < probability
        return self.previous


def save_configured_result(stats, settings):
    path = theme.result_path("vigil_configured.csv")
    exists = path.exists()
    now = datetime.now()
    with path.open("a", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        if not exists:
            writer.writerow([
                "date", "time", "minutes", "step_seconds", "response_seconds",
                "expected_events_per_hour", "allow_consecutive", "correct", "misses",
                "false_alarms", "hit_rate_percent", "mean_reaction_seconds",
            ])
        writer.writerow([
            now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), settings["minutes"],
            settings["step_interval"], settings["response_window"], settings["events_per_hour"],
            settings["consecutive"], stats.correct, stats.misses, stats.false_alarms,
            round(stats.hit_rate, 2), round(stats.mean_rt, 3),
        ])


def run_session(screen, duration, level=Difficulty.STANDARD, settings=None):
    if settings is None:
        interval, window = VIGIL_TIMING[level]
        settings = dict(step_interval=interval, response_window=window,
                        events_per_hour=225, consecutive=True, minutes=duration / 60)
    step_interval = settings["step_interval"]
    response_window = settings["response_window"]
    generator = JumpGenerator(settings)
    stats = Stats()
    log = stats.session_log = session_record.SessionLog("vigil", settings, duration, {"version": "vigil-hold-v2", **response_input.SCORING})
    inputs=response_input.ResponseInput(log)
    active = 0
    pending = deque()
    start = time.perf_counter()
    next_step = start + step_interval
    end = start + duration

    def finish(status, elapsed):
        inputs.close(elapsed,'session_end' if status=='completed' else status)
        stats.input_metrics=inputs.metrics(stats)
        legacy = None
        if status == "completed":
            try:
                save_configured_result(stats, settings)
                legacy = theme.result_path("vigil_configured.csv")
            except OSError:
                pass
        metrics = session_record.detection_metrics(stats)
        metrics["pending_targets"] = len(pending) if status != "completed" else 0
        log.finish(metrics, elapsed, status, legacy,details={'inputs':inputs.records})

    while True:
        now = time.perf_counter()
        elapsed = min(duration, max(0, now - start - log.paused))
        # At session end, count unanswered targets once, including still-open windows.
        if now >= end:
            for target_time, target_id, stimulus_time in pending:
                log.event("miss", duration, target_id=target_id, stimulus_seconds=stimulus_time,
                          reason="session_end", response_window_seconds=response_window)
            stats.misses += len(pending)
            finish("completed", duration)
            return "finished", stats
        while pending and now - pending[0][0] >= response_window:
            target_time, target_id, stimulus_time = pending.popleft()
            log.event("miss", stimulus_time + response_window, target_id=target_id,
                      stimulus_seconds=stimulus_time, reason="response_timeout")
            stats.misses += 1
        if now >= next_step:
            target = generator.next()
            active = (active + (2 if target else 1)) % NUM_DOTS
            if target:
                target_event = log.event("target", elapsed, dot_position=active, response_window_seconds=response_window)
                pending.append((now, target_event["event_id"], elapsed))
            next_step = now + step_interval

        resume = False
        for event in theme.events():
            response=inputs.handle(event,elapsed)
            if theme.handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                finish("aborted", elapsed)
                return "home", None
            if is_back(event):
                inputs.close(elapsed,'pause')
                pause_started = time.perf_counter()
                log.event("pause", elapsed)
                action = pause_menu(screen)
                if action == "restart":
                    finish("restarted", elapsed)
                    return "restart", None
                if action == "home":
                    finish("aborted", elapsed)
                    return "home", None
                pygame.event.clear()
                pygame.time.delay(120)
                pause_length = time.perf_counter() - pause_started
                log.paused += pause_length
                log.event("resume", elapsed)
                next_step += pause_length
                end += pause_length
                pending = deque((t + pause_length, target_id, active_t) for t, target_id, active_t in pending)
                resume = True
                break
            if response:
                if pending:
                    stats.correct += 1
                    target_time, target_id, stimulus_time = pending.popleft()
                    stats.reaction_times.append(now - target_time)
                    log.event("correct", elapsed, target_id=target_id, stimulus_seconds=stimulus_time,
                              reaction_seconds=now - target_time,press_id=inputs.last_press_id)
                else:
                    stats.false_alarms += 1
                    log.event("false_alarm", elapsed, reason="no_pending_target",press_id=inputs.last_press_id)
        if resume:
            continue
        draw_vigil(screen, active)
        hint=FONT_S.render('Space / Enter 作答後放開　Esc 暫停｜長按超過0.3秒扣練習分數',True,theme.MUTED)
        screen.blit(hint,hint.get_rect(center=(500,655)))
        theme.present()
        clock.tick(FPS)


def result_screen(screen, stats, settings):
    while True:
        theme.draw_menu_background(screen)
        title=FONT_L.render('VIGIL - Result',True,theme.TEXT); screen.blit(title,(WIDTH//2-title.get_width()//2,80))
        summary = FONT_S.render(
            f'{settings["step_interval"]:.2f} 秒/格  |  {settings["events_per_hour"]} 次/hour  |  {settings["minutes"]} 分鐘',
            True, theme.CYAN
        )
        screen.blit(summary, summary.get_rect(center=(500, 160)))
        rows=[('練習分數',f"{stats.input_metrics.get('training_score',0):.1f} / 100"),('平均按住',f"{stats.input_metrics['mean_hold_seconds']*1000:.0f} ms" if stats.input_metrics.get('mean_hold_seconds') is not None else "--"),('Correct',str(stats.correct)),('Miss',str(stats.misses)),('False Alarm',str(stats.false_alarms)),('Hit Rate',f'{stats.hit_rate:.1f} %'),('Mean RT',f'{stats.mean_rt*1000:.0f} ms' if stats.reaction_times else '--'),('Fastest RT',f'{stats.fastest_rt*1000:.0f} ms' if stats.reaction_times else '--')]
        block_w=440; block_left=(WIDTH-block_w)//2; label_x=block_left+170; value_x=block_left+275; y=195
        for label,value in rows:
            lt=FONT_M.render(label,True,theme.TEXT); vt=FONT_M.render(value,True,theme.TEXT); screen.blit(lt,(label_x-lt.get_width(),y)); screen.blit(vt,(value_x,y)); y+=42
        h=FONT_S.render('空白鍵 / Enter 再玩一次　Esc 回主頁',True,theme.MUTED); screen.blit(h,(WIDTH//2-h.get_width()//2,HEIGHT-55))
        session_record.draw_controls(screen, stats.session_log)
        if stats.session_log:
            stats.session_log.capture(screen)
        theme.present(); clock.tick(FPS)
        for e in theme.events():
            if theme.handle_display_event(e):
                continue
            if session_record.handle_event(e, stats.session_log):
                continue
            if e.type==pygame.QUIT: return 'menu'
            if is_confirm(e): return 'again'
            if is_back(e): return 'menu'

def run():
    screen = get_screen()
    controller = Controller()
    if not intro_screen(screen):
        return
    settings = None
    while True:
        settings = setup_menu(screen, controller, settings)
        if settings is None:
            return
        while True:
            state, stats = run_session(screen, settings["minutes"] * 60, settings=settings)
            if state == "restart":
                continue
            if state == "home":
                return
            break
        if result_screen(screen, stats, settings) != "again":
            return


if __name__ == "__main__":
    run()
