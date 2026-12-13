"""Local per-session records, event timelines and comparable learning curves."""
import csv
from datetime import datetime
import hashlib
import html
import io
import json
import math
from pathlib import Path
import time
import uuid
import webbrowser

if __package__:
    from . import theme
else:
    import theme

APP_VERSION = "v0.9.10"
GAMES = {"vigil": "白點繞圈圈", "signal_detection": "找正方形", "pizza": "Pizza", "number_comparison": "刪數字"}
STATUS = {"completed": "已完成", "aborted": "提前結束", "restarted": "重新開始"}
KINDS = {"pattern_change": "點位變換", "target": "目標出現", "correct": "正確作答", "miss": "漏按", "false_alarm": "誤按",
         "wrong_delete": "誤刪", "missed_delete": "漏刪", "selection_on": "劃除數字",
         "selection_off": "取消劃除", "page_submit": "提交本頁", "tilt_out": "傾倒超標",
         "tilt_recovered": "恢復直立", "position_out": "偏離目標", "position_recovered": "回到目標",
         "session_end": "結束", "pause": "暫停", "resume": "繼續"}
ERRORS = {"miss", "false_alarm", "wrong_delete", "missed_delete", "tilt_out", "position_out"}
KINDS.update({'question_announced':'播報問題','question_audio_finished':'語音結束',
              'question_correct':'問答正確','question_wrong':'問答答錯','question_miss':'問答漏答',
              'question_early':'問答提早作答','question_late':'問答逾時作答','question_audio_failure':'語音不可用，改顯示文字'})
ERRORS.update(('question_wrong','question_miss','question_early','question_late'))
KINDS.update({'response_down':'按下作答鍵','response_up':'放開作答鍵','response_hold':'按住時間','long_hold':'長按扣分'})
KINDS['word_bank_shuffle']='答案更新／重新排列'
ERRORS.add('long_hold')
LABELS = {"correct": "正確次數", "hits": "命中次數", "misses": "漏按次數", "false_alarms": "誤按次數",
          "pending_targets": "尚待回應目標", "corrections": "回到目標次數", "mean_correction_seconds": "平均回復秒數",
          "uncorrected": "尚未回復次數", "time_in_zone": "目標區內秒數", "time_out": "目標區外秒數",
          "hit_rate_percent": "命中率 %", "mean_reaction_seconds": "平均反應秒數",
          "fastest_reaction_seconds": "最快反應秒數", "weighted_score": "加權分數",
          "upright_percent": "直立時間 %", "tip_in_zone_percent": "位置對準 %",
          "wrong": "誤刪", "missed": "漏刪", "accuracy_percent": "正確率 %",
          "pages_completed": "完成頁數", "targets": "目標總數", "correct_rejections": "正確保留"}
LABELS.update({'question_count':'本局題數','questions_presented':'已出題數','questions_not_presented':'尚未出題數',
               'question_correct':'問答正確','question_wrong':'問答答錯','question_missed':'問答漏答',
               'question_early_attempts':'提早作答次數','question_late_attempts':'逾時作答次數',
               'question_accuracy_percent':'問答正確率 %','question_mean_response_seconds':'立即題平均反應秒數',
               'question_mean_abs_timing_error_seconds':'指定時間題平均絕對誤差秒數'})
LABELS.update({'response_press_count':'實體按鍵次數','long_hold_count':'超過0.3秒的長按次數',
               'incomplete_hold_count':'未觀測到放開的次數','mean_hold_seconds':'平均按住秒數',
               'max_hold_seconds':'最長按住秒數','response_base_score':'扣除誤按的基礎練習分數',
               'hold_penalty_points':'長按扣除分數','training_score':'練習分數（含長按扣分）'})


def stamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def detection_metrics(stats):
    return dict(correct=getattr(stats, "correct", getattr(stats, "hits", 0)), misses=stats.misses,
                false_alarms=stats.false_alarms, hit_rate_percent=round(stats.hit_rate, 3),
                mean_reaction_seconds=round(stats.mean_rt, 6) if stats.reaction_times else None,
                fastest_reaction_seconds=round(stats.fastest_rt, 6) if stats.reaction_times else None,
                **getattr(stats,'input_metrics',{}))


def atomic_text(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def csv_text(rows, fields):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return "\ufeff" + output.getvalue()


def legacy_reference(path, record_id):
    if path is None or not Path(path).is_file():
        return None
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if not rows:
            return None
        index = next((i for i, row in enumerate(rows) if row.get("session_id") == record_id), len(rows) - 1)
        return {"file": Path(path).name, "row_index": index}
    except (OSError, UnicodeError, csv.Error):
        return None


def read_records(root=None):
    root = Path(root) if root is not None else theme.result_path(".")
    records = []
    for path in root.glob("records/*/*/record.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if (data.get("game") in GAMES and data.get("record_id")
                    and data.get("status") in STATUS and isinstance(data.get("completed_at"), str)
                    and all(key in data for key in ("started_at", "duration_seconds", "config", "scoring", "metrics", "events", "samples", "cohort", "app_version"))):
                records.append((path, data))
        except (OSError, ValueError):
            continue
    return sorted(records, key=lambda pair: pair[1]["completed_at"])


def rebuild_index(root):
    rows = []
    for path, record in read_records(root):
        rows.append({"record_id": record["record_id"], "game": record["game"], "game_name": record["game_name"],
                     "status": record["status"], "started_at": record["started_at"],
                     "completed_at": record["completed_at"], "duration_seconds": record["duration_seconds"],
                     "cohort": record["cohort"], "app_version": record["app_version"],
                     "record_path": path.relative_to(root).as_posix(),
                     "config_json": json.dumps(record["config"], ensure_ascii=False, sort_keys=True),
                     **record["metrics"]})
    fields = ["record_id", "game", "game_name", "status", "started_at", "completed_at", "duration_seconds",
              "cohort", "app_version", "record_path", "config_json"]
    fields += sorted({key for row in rows for key in row} - set(fields))
    atomic_text(Path(root) / "index.csv", csv_text(rows, fields))


def write_session_curves(directory,record):
    if __package__:
        from .session_curves import aggregate,document
    else:
        from session_curves import aggregate,document
    directory=Path(directory)
    for seconds in (30,60):
        windows=aggregate(record,seconds)
        atomic_text(directory/f'session_curve_{seconds}s.csv',csv_text(windows,tuple(windows[0])))
    target=directory/'session_curve.html'
    atomic_text(target,document(record,STYLE))
    return target


def open_record(path, curve=False):
    path = Path(path)
    record = json.loads(path.read_text(encoding="utf-8"))
    curve_path=write_session_curves(path.parent,record)
    if curve:
        target=curve_path
    else:
        target=path.parent/'report.html'
        atomic_text(target,render_report(record))
    webbrowser.open(target.resolve().as_uri())


class SessionLog:
    def __init__(self, game, config, planned_seconds=None, scoring=None):
        if game not in GAMES:
            raise ValueError("Unknown game")
        self.game, self.config, self.scoring = game, dict(config), dict(scoring or {})
        self.record_id = str(uuid.uuid4())
        self.started_at = stamp()
        self.started = time.perf_counter()
        self.paused = 0.0
        self.planned_seconds = planned_seconds
        self.events, self.samples = [], []
        self.states = {}
        self.record = None
        self.path = None
        self.error = ""
        self.captured = False
        self.next_sample = 0

    def elapsed(self):
        return max(0, time.perf_counter() - self.started - self.paused)

    def event(self, kind, t=None, **details):
        event = {"event_id": len(self.events) + 1, "time_seconds": round(max(0, self.elapsed() if t is None else t), 4),
                 "kind": kind, "label": KINDS.get(kind, kind), **details}
        self.events.append(event)
        return event

    def state(self, name, outside, t, **details):
        if outside and name not in self.states:
            self.states[name] = self.event(name + "_out", t, **details)
        elif not outside and name in self.states:
            entry = self.states.pop(name)
            entry.update(end_seconds=round(t, 4), duration_seconds=round(max(0, t - entry["time_seconds"]), 4))
            self.event(name + "_recovered", t, duration_seconds=entry["duration_seconds"], **details)

    def sample(self, t, **values):
        if t >= self.next_sample:
            self.samples.append(dict(time_seconds=round(t, 4), **values))
            self.next_sample = t + 1

    def finish(self, metrics, duration=None, status="completed", legacy_path=None, details=None):
        if self.record is None:
            duration = self.elapsed() if duration is None else max(0, duration)
            for entry in self.states.values():
                entry.update(end_seconds=round(duration, 4), duration_seconds=round(max(0, duration - entry["time_seconds"]), 4), open_at_end=True)
            self.event("session_end", duration, status=status)
            legacy = legacy_reference(legacy_path, self.record_id)
            cohort = hashlib.sha256(json.dumps([self.game, self.config, self.scoring], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
            self.record = dict(schema_version=1, record_id=self.record_id, app_version=APP_VERSION,
                               game=self.game, game_name=GAMES[self.game], status=status,
                               started_at=self.started_at, completed_at=stamp(), duration_seconds=round(duration, 4),
                               planned_duration_seconds=self.planned_seconds, config=self.config, scoring=self.scoring,
                               cohort=cohort, metrics=metrics, events=self.events, samples=self.samples,
                               legacy=legacy, details=details or {})
            root = theme.result_path(".")
            name = datetime.fromisoformat(self.started_at).strftime("%Y%m%d_%H%M%S") + "_" + self.record_id
            self.path = root / "records" / self.game / name / "record.json"
        elif legacy_path is not None and not self.record.get("legacy"):
            self.record["legacy"] = legacy_reference(legacy_path, self.record_id)
        return self.persist()

    def persist(self):
        try:
            atomic_text(self.path, json.dumps(self.record, ensure_ascii=False, indent=2, allow_nan=False))
            events = [{**{key: event.get(key, "") for key in ("event_id", "time_seconds", "kind", "label")},
                       "details_json": json.dumps({k: v for k, v in event.items() if k not in ("event_id", "time_seconds", "kind", "label")}, ensure_ascii=False)}
                      for event in self.events]
            atomic_text(self.path.parent / "events.csv", csv_text(events, ("event_id", "time_seconds", "kind", "label", "details_json")))
            questions = self.record.get('details',{}).get('questions',[])
            if 'training_score' in self.record['metrics']:
                fields=('press_id','input_source','response_triggered','pressed_at','released_at','ended_at',
                        'hold_seconds','hold_credit','end_reason')
                atomic_text(self.path.parent/'inputs.csv',csv_text(self.record.get('details',{}).get('inputs',[]),fields))
            if questions:
                fields=('question_id','category','prompt','correct_answer','source','status','announce_at',
                        'announced_at','audio_finished_at','due_at','opens_at','deadline','selected_answer',
                        'answered_at','timing_offset_seconds','response_seconds','early_attempts','late_attempts',
                        'announced_page','answered_page','closed_page')
                atomic_text(self.path.parent/'questions.csv',csv_text(questions,fields))
            if self.samples:
                fields = ["time_seconds"] + sorted({key for row in self.samples for key in row} - {"time_seconds"})
                atomic_text(self.path.parent / "samples.csv", csv_text(self.samples, fields))
            write_session_curves(self.path.parent,self.record)
            atomic_text(self.path.parent / "report.html", render_report(self.record,[r for _,r in read_records(self.path.parents[3])]))
            rebuild_index(self.path.parents[3])
            self.error = ""
            return True
        except (OSError, ValueError, csv.Error) as error:
            self.error = type(error).__name__
            return False

    def capture(self, screen):
        if self.record is not None and not self.captured:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                theme.save_screen(screen, self.path.parent / "result.png")
                self.captured = True
            except (OSError, ValueError):
                pass

    def open(self, curve=False):
        if self.record is None:
            return
        self.persist()
        if curve:
            self.write_session_curve()
        else:
            webbrowser.open((self.path.parent / "report.html").resolve().as_uri())

    def write_session_curve(self):
        path=write_session_curves(self.path.parent,self.record)
        webbrowser.open(path.resolve().as_uri())

    def write_learning_curve(self):
        # Keep callers from older app versions on the current-session view.
        self.write_session_curve()



def esc(value):
    return html.escape(str(value))


STYLE = """body{font:16px system-ui,'Microsoft JhengHei',sans-serif;background:#eef3f8;color:#0a1e3d;margin:0;padding:24px}main{max-width:1100px;margin:auto;background:white;padding:28px;border-radius:12px}h1{font-size:27px;background:#0a1e3d;color:white;padding:20px;border-bottom:4px solid #00e5ff}thead{background:#e6edf4}tbody tr:nth-child(even){background:#f1f4f7}svg{break-inside:avoid}h2{margin-top:32px}table{width:100%;border-collapse:collapse;font-size:14px}th,td{padding:9px;border-bottom:1px solid #dce5ee;text-align:left;overflow-wrap:anywhere}svg{width:100%;height:auto;background:#f4f7fa;border:1px solid #cad7e3}small,.muted{color:#52677c}button{margin:6px;padding:9px 15px;cursor:pointer}.scroll{max-height:420px;overflow:auto}img{max-width:100%}.warn{background:#fff2cc;padding:12px}a{color:#005aa0}summary{cursor:pointer}select{padding:9px;max-width:100%}@media print{.scroll{max-height:none;overflow:visible}button{display:none}}"""


def fmt_time(value):
    return f"{int(value) // 60}:{int(value) % 60:02d}"


def event_details(event):
    labels = {"page": "頁", "row": "列", "column": "欄", "value": "數字", "target_id": "目標編號",
              "stimulus_seconds": "目標出現秒數", "reaction_seconds": "反應秒數",
              "duration_seconds": "持續秒數", "end_seconds": "結束秒數", "tilt_degrees": "傾倒角度",
              "limit_degrees": "直立角度上限", "x": "左右位置", "depth": "深度", "radius": "目標半徑",
              "response_window_seconds": "反應時限秒數", "dot_position": "圓圈位置"}
    labels.update({'question_id':'題號','category':'題型','prompt':'題目','selected_answer':'實際答案',
                   'expected_answer':'正確答案','due_seconds':'指定作答秒數','deadline_seconds':'作答期限秒數',
                   'response_open_seconds':'可作答起始秒數','timing_offset_seconds':'相對指定時間偏差秒數',
                   'response_seconds':'作答反應秒數'})
    labels.update({'press_id':'按鍵編號','input_source':'輸入來源','pressed_at':'按下秒數','released_at':'放開秒數',
                   'hold_seconds':'按住秒數','hold_credit':'長按係數','response_triggered':'是否觸發作答','end_reason':'按住紀錄結束原因'})
    labels.update({'before':'更新前排列','after':'更新後排列','locked':'本局已使用答案','replacement':'替換選項'})
    reasons = {"session_6m":"總時間到6:00，自動提交目前頁並結束", "global_3m30":"總時間到3:30，唯一一次強制換頁","manual":"手動Next",
               "session_end": "測驗結束仍未作答", "response_timeout": "超過反應時限",
               "no_pending_target": "沒有等待回應的跳格目標", "no_active_square": "沒有正方形目標"}
    def readable(value):
        return f"{value:.4f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
    parts = [f"{label}：{readable(event[key])}" for key, label in labels.items() if key in event and key != "reaction_seconds"]
    if "reaction_seconds" in event:
        parts.append(f"反應時間：{event['reaction_seconds'] * 1000:.0f} ms")
    if event.get("reason"):
        parts.append(reasons.get(event["reason"], event["reason"]))
    if event.get("time_is_submission"):
        parts.append("時間標記為該頁提交時間")
    if event.get("open_at_end"):
        parts.append("結束時尚未恢復")
    if event.get("status"):
        parts.append(STATUS.get(event["status"], event["status"]))
    return "；".join(parts)


def line_chart(points, title, unit="%", maximum=None):
    points = [(x, float(y)) for x, y in points if isinstance(y, (int, float)) and math.isfinite(y)]
    if not points:
        return "<p>尚無可繪製資料。</p>"
    maximum = maximum or max(1, max(y for _, y in points) * 1.1)
    x_max = max(1, max(x for x, _ in points))
    coords = [(58 + x / x_max * 875, 200 - y / maximum * 150) for x, y in points]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    dots = "".join(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#00a3bd"><title>{esc(x)}：{esc(round(y, 3))}{unit}</title></circle>' for (x, y), (cx, cy) in zip(points, coords))
    return f'<svg viewBox="0 0 980 245" role="img" aria-label="{esc(title)}"><text x="25" y="25">{esc(title)}</text><path d="M58 45 V200 H940" stroke="#52677c" fill="none"/><text x="4" y="55">{maximum:g}</text><text x="25" y="200">0</text><text x="58" y="229">0</text><text x="830" y="229">{x_max:g}</text><polyline points="{line}" fill="none" stroke="#0a75a0" stroke-width="2"/>{dots}</svg>'


def render_report(record,history=None):
    duration = max(.001, record["duration_seconds"])
    errors = sorted((event for event in record["events"] if event["kind"] in ERRORS), key=lambda e: e["time_seconds"])
    kinds = [kind for kind in KINDS if kind in {e["kind"] for e in errors}]
    timeline = []
    for index, kind in enumerate(kinds):
        y = 48 + index * 30
        timeline.append(f'<text x="8" y="{y + 5}" font-size="13">{esc(KINDS[kind])}</text>')
        for event in (e for e in errors if e["kind"] == kind):
            x = 125 + min(duration, event["time_seconds"]) / duration * 820
            end = 125 + min(duration, event.get("end_seconds", event["time_seconds"])) / duration * 820
            timeline.append(f'<a href="#event-{event["event_id"]}"><rect x="{x:.2f}" y="{y - 7}" width="{max(3, end - x):.2f}" height="14" fill="#d84b47"><title>{fmt_time(event["time_seconds"])} {esc(event["label"])}</title></rect></a>')
    height = max(100, 90 + len(kinds) * 30)
    summary = "".join(f'<tr><th>{esc(LABELS.get(key, key))}</th><td>{esc(value if value is not None else "—")}</td></tr>' for key, value in record["metrics"].items())
    rows = []
    for event in sorted(record["events"], key=lambda e: (e["time_seconds"], e["event_id"])):
        rows.append(f'<tr id="event-{event["event_id"]}" data-error="{int(event["kind"] in ERRORS)}"><td>{event["time_seconds"]:.3f} 秒</td><td>{esc(event["label"])}</td><td>{esc(event_details(event))}</td></tr>')
    if __package__:
        from .session_curves import render as render_session_curves
    else:
        from session_curves import render as render_session_curves
    curves=render_session_curves(record)
    if __package__:
        from .question_report import render as render_questions
    else:
        from question_report import render as render_questions
    question_section=render_questions(record,line_chart)
    if __package__:
        from .multi_capacity_profile import render as render_profile
    else:
        from multi_capacity_profile import render as render_profile
    profile_section=render_profile(record,[r for _,r in read_records()] if history is None else history)
    if __package__:
        from .response_input import render_report as render_inputs
    else:
        from response_input import render_report as render_inputs
    input_section=render_inputs(record,line_chart)
    if __package__:
        from .comparison_review import render as render_review
    else:
        from comparison_review import render as render_review
    review_section=render_review(record)
    report_title='MH Multi-Capacity｜當次練習報告' if record['game']=='number_comparison' else record['game_name']+'｜當次練習報告'
    review_link='<a href="#page-review">逐頁回顧</a>・' if record['game']=='number_comparison' else ''
    quick_nav='<p><a href="#session-curves">當局曲線</a>・'+review_link+'<a href="#session-errors">錯誤時間軸</a></p>'
    summary_section=f'<details><summary>查看所有原始指標</summary><table>{summary}</table></details>' if record['game']=='number_comparison' else f'<table>{summary}</table>'
    return f'''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{esc(record['game_name'])} 當次報告</title><style>{STYLE}</style><main>
<h1>{esc(report_title)}</h1>{quick_nav}<p>{esc(record['completed_at'])}・{esc(STATUS[record['status']])}・有效練習 {fmt_time(duration)}・{esc(record['app_version'])}</p>
<p class="muted">紀錄編號：{esc(record['record_id'])}<br>所有時間皆為扣除暫停的有效練習時間。漏刪以提交該頁的時間標記，並非推測漏看瞬間。Pizza 為偏離狀態，不代表按錯搖桿。</p>
<details><summary>練習設定與評分規則</summary><pre>{esc(json.dumps({'config': record['config'], 'scoring': record['scoring']}, ensure_ascii=False, indent=2))}</pre></details>{summary_section}
{curves}{review_section}{profile_section}{question_section}{input_section}<h2 id="session-errors">錯誤／偏離時間軸</h2><p>紅色標記可點擊查看事件；長條表示長按、持續超標或偏離。共 {len(errors)} 個事件。</p>
<svg viewBox="0 0 980 {height}" role="img" aria-label="錯誤時間軸">{''.join(timeline)}<text x="125" y="{height - 15}">0:00</text><text x="875" y="{height - 15}">{fmt_time(duration)}</text></svg>
<h2>事件明細</h2><button onclick="document.querySelectorAll('tr[data-error=&quot;0&quot;]').forEach(r=>r.hidden=!r.hidden)">切換只看錯誤</button><div class="scroll"><table><thead><tr><th>有效時間</th><th>事件</th><th>細節（含頁、列、數字或反應時間）</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<h2>本機資料</h2><p><a href="record.json">完整紀錄 JSON</a>・<a href="events.csv">事件 CSV</a>・<a href="../../../index.csv">全部遊戲匯入索引 CSV</a></p><p class="muted">Excel 匯入請以 record_id 作唯一鍵；未完成局和不同設定請分開比較。強制斷電或終止程序可能來不及保存，舊版總分不能還原逐事件時間軸。</p><details><summary>結果畫面</summary><img src="result.png" alt="結果畫面；提前結束的局可能沒有截圖"></details></main></html>'''


def render_learning_curve(records):
    """Legacy cross-session export; the L button opens session_curve.html."""
    groups = {}
    for record in records:
        if record["status"] == "completed":
            groups.setdefault((record["game"], record["cohort"]), []).append(record)
    sections = []
    for (game, cohort), history in sorted(groups.items()):
        metric = "weighted_score" if game == "pizza" else "hit_rate_percent"
        points = [(i + 1, record["metrics"].get(metric)) for i, record in enumerate(history)]
        rt = [(i + 1, record["metrics"].get("mean_reaction_seconds")) for i, record in enumerate(history)]
        curves = line_chart(points, "歷次比較：加權分數" if game == "pizza" else "歷次比較：命中率", maximum=100)
        if any(value is not None for _, value in rt):
            curves += line_chart([(i, value * 1000) for i, value in rt if value is not None], "平均反應時間（毫秒）", " ms")
        if any('training_score' in r['metrics'] for r in history):
            curves+=line_chart([(i+1,r['metrics'].get('training_score')) for i,r in enumerate(history)],'歷次練習分數（含長按扣分）',maximum=100)
            curves+=line_chart([(i+1,r['metrics']['mean_hold_seconds']*1000) for i,r in enumerate(history) if r['metrics'].get('mean_hold_seconds') is not None],'平均按住時間（毫秒）',' ms')
        if game=='number_comparison' and any('question_accuracy_percent' in r['metrics'] for r in history):
            curves+=line_chart([(i+1,r['metrics'].get('question_accuracy_percent')) for i,r in enumerate(history)],'歷次問答比較：正確率',maximum=100)
            curves+=line_chart([(i+1,r['metrics'].get('question_mean_response_seconds')) for i,r in enumerate(history)],'立即問答平均反應秒數',' s')
        links = "".join(f'<li>第 {i + 1} 局・{esc(record["completed_at"])}・{esc(record["metrics"].get(metric, "—"))}・ID {esc(record["record_id"])}</li>' for i, record in enumerate(history))
        note = '<p class="muted">目前只有一局，先顯示資料點；累積第二局後會連成曲線。</p>' if len(history) == 1 else ''
        sections.append(f'<section><h2>{esc(GAMES[game])}・同設定 {len(history)} 局</h2><details><summary>查看這組比較設定</summary><pre>{esc(json.dumps(history[0]["config"], ensure_ascii=False, indent=2))}</pre></details>{note}{curves}<ol>{links}</ol></section>')
    return f'<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>MH 歷次成績比較</title><style>{STYLE}</style><main><h1>歷次成績比較</h1><p>橫軸為同設定的第幾局；只納入已完成局，參數與評分規則不同會分圖。舊版只有 CSV 的局暫不納入此曲線。</p>{"".join(sections) or "<p>尚無已完成的新版紀錄。</p>"}</main></html>'


def draw_controls(screen, log, y=585, show_status=True):
    if log is None or log.record is None:
        return
    import pygame
    font = theme.ui_font(16)
    for rect, label in ((pygame.Rect(215, y, 275, 32), "T 當局曲線 / 錯誤時間軸"),
                        (pygame.Rect(510, y, 275, 32), "L 當局反應／失誤曲線")):
        theme.draw.rect(screen, theme.SELECTED, rect, border_radius=5)
        screen.blit(font.render(label, True, theme.TEXT), (rect.x + 10, rect.y + 8))
    text = "紀錄儲存失敗，按 R 重試" if log.error else "本局已儲存至 results / records，按 F 開啟資料夾"
    if show_status:
        screen.blit(font.render(text, True, theme.DANGER if log.error else theme.MUTED), (215, y - 28))


def handle_event(event, log, y=585, report_only=False):
    import pygame
    if log is None or log.record is None:
        return False
    action = None
    if event.type == pygame.KEYDOWN:
        action = {pygame.K_t: "report", pygame.K_l: "curve", pygame.K_f: "folder", pygame.K_r: "retry"}.get(event.key)
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        if pygame.Rect(215, y, 275, 32).collidepoint(event.pos):
            action = "report"
        elif pygame.Rect(510, y, 275, 32).collidepoint(event.pos):
            action = "curve"
    if not action:
        return False
    if report_only and action not in ("report", "curve"):
        return False
    if action == "retry":
        log.persist()
    elif action == "folder":
        from .results_browser import open_folder
        open_folder(log.path.parent)
    else:
        log.open(action == "curve")
    return True
