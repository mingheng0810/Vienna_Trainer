"""Read existing local CSV results without modifying their contents."""
import csv
import math
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime

import pygame
from . import theme, session_record


GAMES = ("全部", "找正方形", "Pizza", "白點繞圈圈", "刪數字", "蓋房子", "打地鼠")
LABELS = {
    "pending_targets": "尚待回應目標",
    "pages_completed": "完成頁數", "targets": "目標總數", "wrong": "誤刪次數",
    "missed": "漏刪次數", "correct_rejections": "正確保留", "status": "完成狀態",
    "duration_seconds": "練習秒數", "minutes": "練習分鐘",
    "hits": "命中次數", "correct": "正確次數", "incorrect": "錯誤次數",
    "questions": "題目數", "misses": "漏答次數", "false_alarms": "誤按次數",
    "hit_rate_percent": "命中率 %", "accuracy_percent": "正確率 %",
    "mean_reaction_seconds": "平均反應秒數", "fastest_reaction_seconds": "最快反應秒數",
    "mean_solve_seconds": "平均作答秒數", "fastest_solve_seconds": "最快作答秒數",
    "in_zone_percent": "在區比例 %", "tip_in_zone_percent": "尖端在區比例 %",
    "tip_aligned_and_level_percent": "對準且立正比例 %", "upright_percent": "立正比例 %",
    "weighted_score": "加權分數", "upright_weight": "立正權重",
    "corrections": "修正次數", "mean_correction_seconds": "平均修正秒數",
    "uncorrected": "未完成修正", "time_in_zone": "在區秒數", "time_out": "區外秒數",
    "max_force_multiplier": "最大擾動倍率", "sensitivity": "操作靈敏度",
    "depth_range": "深度範圍", "repulsion_multiplier": "斥力倍率",
    "step_seconds": "每格秒數", "response_seconds": "反應時限秒數",
    "expected_events_per_hour": "設定事件數 / 小時", "allow_consecutive": "連續跳格",
}


LABELS.update({key:value for key,value in session_record.LABELS.items() if key.startswith('question') or key in ('training_score','response_base_score','hold_penalty_points','mean_hold_seconds','max_hold_seconds','response_press_count','long_hold_count','incomplete_hold_count')})


def result_directories():
    roots = [theme.result_path(".").resolve(), (Path.cwd() / "results").resolve()]
    if sys.platform != "darwin":
        entry = Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
        base = entry.parent if entry.is_file() else entry
        roots.extend((base / "results", base.parent / "results"))
    return list(dict.fromkeys(path.resolve() for path in roots))


def game_name(filename):
    if filename.startswith("number_comparison"):
        return "刪數字"
    for prefix, name in (("signal", "找正方形"), ("pizza", "Pizza"), ("vigil", "白點繞圈圈"),
                         ("house", "蓋房子"), ("mole", "打地鼠")):
        if filename.startswith(prefix):
            return name
    return None


def level_name(stem):
    if stem.startswith("number_comparison"):
        return "試用"
    if "configured" in stem:
        return "自訂"
    for suffix, label in (("_easy", "入門"), ("_hard", "困難"), ("_expert", "極速")):
        if stem.endswith(suffix):
            return label
    return "標準"


def load_records(directories=None):
    records, errors, seen = [], [], set()
    directories = list(directories if directories is not None else result_directories())
    linked_legacy = set()
    record_ids = set()
    for directory in directories:
        for path, record in session_record.read_records(directory):
            if record["record_id"] in record_ids:
                continue
            record_ids.add(record["record_id"])
            completed = datetime.fromisoformat(record["completed_at"])
            data = dict(date=completed.strftime("%Y-%m-%d"), time=completed.strftime("%H:%M:%S"),
                        **record["metrics"], duration_seconds=record["duration_seconds"], status=record["status"])
            level = record["config"].get("difficulty", "試用" if record["game"] == "number_comparison" else "自訂")
            if record["status"] != "completed":
                level += "・" + session_record.STATUS.get(record["status"], record["status"])
            records.append(dict(game=record["game_name"], level=level, path=path, data=data,
                                index=0, record_path=path, record_id=record["record_id"]))
            if record.get("legacy"):
                linked_legacy.add(((Path(directory) / record["legacy"]["file"]).resolve(), record["legacy"]["row_index"]))
    for directory in directories:
        try:
            files = sorted(Path(directory).glob("*.csv"))
        except OSError as error:
            errors.append(str(error))
            continue
        for path in files:
            path = path.resolve()
            if path in seen or not game_name(path.name):
                continue
            seen.add(path)
            try:
                with path.open(newline="", encoding="utf-8-sig") as stream:
                    reader = csv.DictReader(stream)
                    if not reader.fieldnames or not {"date", "time"} <= set(reader.fieldnames):
                        errors.append(path.name)
                        continue
                    for index, row in enumerate(reader):
                        if (path, index) in linked_legacy:
                            continue
                        if not row.get("date") or not row.get("time"):
                            errors.append(f"{path.name} 第 {index + 2} 列")
                            continue
                        records.append(dict(game=game_name(path.name), level=level_name(path.stem),
                                            path=path, data=row, index=index))
            except (OSError, UnicodeError, csv.Error):
                errors.append(path.name)
    records.sort(key=lambda item: (item["data"]["date"], item["data"]["time"], item["index"]), reverse=True)
    return records, errors


def summary(record):
    row = record["data"]
    for key, label in (("training_score", "練習分數"), ("weighted_score", "加權分數"), ("hit_rate_percent", "命中率"),
                       ("accuracy_percent", "正確率"), ("tip_in_zone_percent", "尖端在區"),
                       ("in_zone_percent", "在區比例")):
        if row.get(key) not in (None, ""):
            unit = "" if key in ("weighted_score","training_score") else "%"
            return f"{label} {row[key]}{unit}"
    return "查看詳細紀錄"


def metrics(record):
    return [(LABELS.get(key, key), "開啟" if value == "True" else "關閉" if value == "False" else session_record.STATUS.get(value, value) if isinstance(value, str) else value)
            for key, value in record["data"].items()
            if key not in (None, "date", "time", "session_id") and value not in (None, "")]


def open_folder(path):
    path = Path(path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(path))
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def label(screen, text, position, size=18, color=theme.TEXT, max_width=None):
    font = theme.ui_font(size)
    if max_width is not None:
        while text and font.render(text, True, color).get_width() > max_width:
            text = text[:-2] + "…" if len(text) > 2 else ""
    screen.blit(font.render(text, True, color), position)


def draw_screen(screen, records, game_filter=0, selected=0, metric_page=0, status=""):
    theme.draw_menu_background(screen)
    label(screen, "Results｜練習紀錄", (32, 76), 30)
    label(screen, "依時間由新到舊排列・不同難度及版本請分別比較", (32, 118), 16, theme.MUTED)
    tab_width = (936 - 8 * (len(GAMES) - 1)) // len(GAMES)
    tabs = [pygame.Rect(32 + i * (tab_width + 8), 151, tab_width, 40) for i in range(len(GAMES))]
    for index, rect in enumerate(tabs):
        theme.draw.rect(screen, theme.SELECTED if index == game_filter else theme.CHARCOAL, rect, border_radius=6)
        if index == game_filter:
            theme.draw.rect(screen, theme.CYAN, rect, 2, border_radius=6)
        label(screen, GAMES[index], (rect.x + 12, rect.y + 9), 18)
    filtered = [r for r in records if game_filter == 0 or r["game"] == GAMES[game_filter]]
    selected = max(0, min(selected, len(filtered) - 1))
    page = selected // 5
    rows = []
    if not filtered:
        label(screen, "尚無練習紀錄", (58, 275), 26)
        label(screen, "完成測驗後，成績會出現在這裡。", (58, 326), 18, theme.MUTED)
    for index in range(page * 5, min(len(filtered), (page + 1) * 5)):
        record = filtered[index]
        rect = pygame.Rect(32, 214 + (index % 5) * 72, 450, 64)
        rows.append((rect, index))
        theme.draw.rect(screen, theme.SELECTED if index == selected else theme.CHARCOAL, rect, border_radius=6)
        if index == selected:
            theme.draw.rect(screen, theme.CYAN, rect, 2, border_radius=6)
        label(screen, record["game"] + "・" + record["level"], (rect.x + 12, rect.y + 6), 20)
        label(screen, record["data"]["date"] + " " + record["data"]["time"], (rect.x + 12, rect.y + 36), 16, theme.MUTED)
        label(screen, summary(record), (rect.x + 242, rect.y + 37), 15, theme.CYAN, 198)
    panel = pygame.Rect(502, 214, 466, 352)
    theme.draw.rect(screen, theme.CHARCOAL, panel, border_radius=8)
    metric_pages = 1
    if filtered:
        record = filtered[selected]
        label(screen, record["game"] + "｜" + record["level"], (520, 224), 23)
        label(screen, record["data"]["date"] + " " + record["data"]["time"], (520, 258), 16, theme.MUTED)
        items = metrics(record)
        metric_pages = max(1, math.ceil(len(items) / 8))
        metric_page = min(metric_page, metric_pages - 1)
        for index, (key, value) in enumerate(items[metric_page * 8:(metric_page + 1) * 8]):
            y = 292 + index * 27
            label(screen, key, (520, y), 17, theme.MUTED, 270)
            label(screen, str(value), (809, y), 17, theme.TEXT, 142)
        label(screen, record["path"].name, (520, 534), 14, theme.MUTED, 327)
    prev_metrics = pygame.Rect(856, 532, 44, 27)
    next_metrics = pygame.Rect(908, 532, 44, 27)
    if metric_pages > 1:
        for rect, text in ((prev_metrics, "<"), (next_metrics, ">")):
            theme.draw.rect(screen, theme.SELECTED, rect, border_radius=4)
            label(screen, text, (rect.x + 15, rect.y + 2), 17, theme.CYAN)
    label(screen, f"共 {len(filtered)} 筆・第 {page + 1} / {max(1, math.ceil(len(filtered) / 5))} 頁", (32, 579), 16, theme.MUTED)
    for rect, caption in ((pygame.Rect(502, 574, 225, 28), "T 當次報告 / 時間軸"),
                          (pygame.Rect(740, 574, 228, 28), "L 當局反應／失誤曲線")):
        theme.draw.rect(screen, theme.SELECTED, rect, border_radius=4)
        label(screen, caption, (rect.x + 9, rect.y + 4), 15)
    buttons = [pygame.Rect(32 + i * 238, 610, 226, 39) for i in range(4)]
    for rect, text in zip(buttons, ("上一頁", "下一頁", "成績資料夾", "報告資料夾")):
        theme.draw.rect(screen, theme.SELECTED, rect, border_radius=6)
        label(screen, text, (rect.x + 20, rect.y + 8), 18)
    label(screen, status or "↑↓ 紀錄  ←→ 分類  PgUp/PgDn 翻頁  F 成績  R 報告  Esc / O 返回", (32, 661), 15, theme.MUTED, 930)
    return filtered, rows, tabs, buttons, (prev_metrics, next_metrics), metric_pages


def run():
    screen = theme.set_display((1000, 700), "Results")
    records, errors = load_records()
    selected = game_filter = metric_page = 0
    status = f"有 {len(errors)} 個檔案或資料列無法讀取，其他紀錄仍可查看。" if errors else ""
    clock = pygame.time.Clock()
    while True:
        count = sum(game_filter == 0 or r["game"] == GAMES[game_filter] for r in records)
        selected = max(0, min(selected, count - 1))
        filtered, rows, tabs, buttons, metric_buttons, metric_pages = draw_screen(
            screen, records, game_filter, selected, metric_page, status)
        theme.present()
        clock.tick(60)
        for event in theme.events():
            if theme.handle_display_event(event):
                continue
            if event.type == pygame.QUIT:
                return
            dx = dy = 0
            folder = None
            report_action = None
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    return
                dx = (event.key == pygame.K_RIGHT) - (event.key == pygame.K_LEFT)
                dy = (event.key == pygame.K_DOWN) - (event.key == pygame.K_UP)
                dy += 5 * ((event.key == pygame.K_PAGEDOWN) - (event.key == pygame.K_PAGEUP))
                if event.key in (pygame.K_f, pygame.K_r):
                    folder = "reports" if event.key == pygame.K_r else "results"
                if event.key in (pygame.K_t, pygame.K_l):
                    report_action = event.key == pygame.K_l
            elif event.type == pygame.JOYBUTTONDOWN:
                if event.button == 1:
                    return
                dy = (event.button == 12) - (event.button == 11)
                dx = (event.button == 14) - (event.button == 13)
                if event.button in (2, 3):
                    folder = "results" if event.button == 2 else "reports"
            elif event.type == pygame.JOYHATMOTION:
                dx, vertical = event.value
                dy = -vertical
            elif event.type == pygame.MOUSEWHEEL:
                if theme.mouse_pos()[0] > 500:
                    metric_page = (metric_page - event.y) % metric_pages
                else:
                    dy = -event.y
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if pygame.Rect(502, 574, 225, 28).collidepoint(event.pos):
                    report_action = False
                if pygame.Rect(740, 574, 228, 28).collidepoint(event.pos):
                    report_action = True
                for rect, index in rows:
                    if rect.collidepoint(event.pos):
                        selected, metric_page = index, 0
                for index, rect in enumerate(tabs):
                    if rect.collidepoint(event.pos):
                        game_filter, selected, metric_page = index, 0, 0
                for index, rect in enumerate(buttons):
                    if rect.collidepoint(event.pos):
                        if index < 2:
                            dy = -5 if index == 0 else 5
                        else:
                            folder = "results" if index == 2 else "reports"
                for index, rect in enumerate(metric_buttons):
                    if rect.collidepoint(event.pos):
                        metric_page = (metric_page + (1 if index else -1)) % metric_pages
            if dx:
                game_filter = (game_filter + dx) % len(GAMES)
                selected = metric_page = 0
            if dy:
                selected = max(0, min(len(filtered) - 1, selected + dy))
                metric_page = 0
            if folder:
                filtered = [r for r in records if game_filter == 0 or r["game"] == GAMES[game_filter]]
                selected = max(0, min(selected, len(filtered) - 1))
                chosen = filtered[selected] if filtered else None
                directory = chosen["path"].parent if chosen else result_directories()[0]
                try:
                    open_folder(directory / "reports" if folder == "reports" and not (chosen and chosen.get("record_path")) else directory)
                    status = "已開啟報告資料夾" if folder == "reports" else "已開啟此筆成績所在的資料夾"
                except OSError:
                    status = "無法開啟資料夾，請檢查存取權限。"
            if report_action is not None and filtered:
                chosen = filtered[max(0, min(selected, len(filtered) - 1))]
                if chosen.get("record_path"):
                    try:
                        session_record.open_record(chosen["record_path"], report_action)
                    except (OSError, ValueError):
                        status = "報告讀取失敗，原始紀錄仍保留在本機。"
                else:
                    status = "這是舊版摘要，沒有逐事件時間軸；新版完成或提前結束後會自動記錄。"
