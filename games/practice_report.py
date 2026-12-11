"""Portable V-Pizza practice reports; no account credentials or network access."""
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid
import zipfile
from datetime import datetime

import pygame

if __package__:
    from . import theme
else:
    import theme

APP_VERSION = "v0.8.19"


def make_record(stats, duration, max_force, level, saved_at=None):
    stamp = saved_at or datetime.now().astimezone()
    total = stats.time_in_zone + stats.time_out
    return {
        "schema_version": 2,
        "record_id": stats.session_log.record_id if getattr(stats, "session_log", None) else str(uuid.uuid4()),
        "test_id": "v_pizza_trim",
        "test_name": "V-Pizza／立比薩",
        "source_app": "MH Vienna Trainer",
        "app_version": APP_VERSION,
        "completed_at": stamp.isoformat(timespec="microseconds"),
        "difficulty": {"id": level.name.lower(), "label": level.value},
        "planned_duration_seconds": duration,
        "active_duration_seconds": round(total, 3),
        "controls": {**stats.control_settings, "force_model": "magnetic-kick-v1"},
        "metrics": {
            "upright_percent": round(stats.upright_rate * 100, 2) if total else None,
            "weighted_score": round(stats.weighted_score, 2) if total else None,
            "tip_in_zone_percent": round(stats.time_in_zone / total * 100, 2) if total else None,
            "tip_aligned_and_level_percent": round(stats.time_aligned_and_level / total * 100, 2) if total else None,
            "corrections": stats.corrections,
            "mean_correction_seconds": round(stats.mean_correction, 3) if stats.corrections else None,
            "uncorrected": stats.uncorrected,
            "time_in_zone_seconds": round(stats.time_in_zone, 3),
            "time_out_seconds": round(stats.time_out, 3),
            "max_force_multiplier": round(max_force, 3),
        },
        "events": stats.session_log.events if getattr(stats, "session_log", None) else [],
        "samples": stats.session_log.samples if getattr(stats, "session_log", None) else [],
        "scoring": {"version": "perspective3d-magnetic-upright70-position30-v5", "upright_weight": 0.7, "position_weight": 0.3, "tip_radius": 18, "level_tilt_limit_degrees": 1.5, "max_tilt_degrees": 45, "tilt_rate": 46},
        "notes": "",
        "score_note": "自製練習指標，非 SkyTest 總分或正式 Vienna 常模成績。",
    }


def report_directory():
    # Match the existing CSV location; main.py runs with this same working directory.
    return theme.result_path("reports")


def render_html(record):
    esc = lambda value: html.escape(str(value))
    metrics = record["metrics"]
    labels = [
        ("加權總分（立正 70%、位置 30%）", "weighted_score", "分"),
        ("立正時間比例", "upright_percent", "%"),
        ("尖端對準率", "tip_in_zone_percent", "%"),
        ("尖端對準且平穩", "tip_aligned_and_level_percent", "%"),
        ("成功修正次數", "corrections", "次"),
        ("平均修正時間", "mean_correction_seconds", "秒"),
        ("未完成修正次數", "uncorrected", "次"),
        ("尖端在區內", "time_in_zone_seconds", "秒"),
        ("尖端在區外", "time_out_seconds", "秒"),
        ("最大擾動倍率", "max_force_multiplier", "倍"),
    ]
    rows = "".join(
        f"<tr><th>{label}</th><td>{'—' if metrics[key] is None else esc(metrics[key]) + ' ' + unit}</td></tr>"
        for label, key, unit in labels
    )
    bars = "".join(
        f'<div class="barlabel">{label}：{esc(metrics[key])}%</div><div class="track"><div style="width:{max(0, min(100, metrics[key] or 0))}%"></div></div>'
        for label, key in [("尖端對準率", "tip_in_zone_percent"), ("對準且平穩", "tip_aligned_and_level_percent")]
        if metrics[key] is not None
    )
    return f'''<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>V-Pizza 練習報告</title>
<style>body{{font-family:Arial,"Microsoft JhengHei",sans-serif;background:#f0f4f8;color:#243b53;margin:0;padding:30px}}main{{max-width:940px;margin:auto;background:white;border:1px solid #ccd8e4;border-radius:14px;padding:30px}}h1{{margin-top:0}}.context{{line-height:1.9;color:#52677c}}table{{width:100%;border-collapse:collapse;margin:22px 0}}th,td{{border:1px solid #ccd8e4;padding:12px;text-align:left}}tr:nth-child(even){{background:#edf3f9}}th{{width:55%}}.track{{height:18px;background:#e4ebf2;border-radius:10px;overflow:hidden;margin:6px 0 18px}}.track div{{height:100%;background:#406080}}img{{max-width:100%;border:1px solid #ccd8e4}}.notice{{background:#fff4dc;padding:14px;border-radius:8px}}small{{overflow-wrap:anywhere}}@media print{{body{{padding:0;background:white}}main{{border:0;padding:10px}}}}</style>
<main><h1>V-Pizza／立比薩｜練習報告</h1>
<div class="context">完成時間：{esc(record["completed_at"])}<br>難度：{esc(record["difficulty"]["label"])}<br>
設定時長：{esc(record["planned_duration_seconds"])} 秒　實際有效練習：{esc(record["active_duration_seconds"])} 秒<br>
版本：{esc(record["app_version"])}<br>
直立判定：±{esc(record.get("scoring", {}).get("level_tilt_limit_degrees", "未記錄"))}°<br>
操控設定：{esc(record.get("controls", {}))}</div>
<table>{rows}</table>{bars}
<p class="notice">{esc(record["score_note"])}<br>本局另存於本機 results/records/pizza。當次時間軸與學習曲線可從遊戲結果頁或 Results 開啟；要求更新 Excel 時，可讀取 results/index.csv，依 record_id 去除重複紀錄。此 ZIP 可供備份或分享。</p>
<h2>當次狀況</h2><p>{esc(record["notes"]) or "尚未填寫，可傳檔時一併描述手感、疲勞或操作狀況。"}</p>
<h2>結果畫面</h2><img src="result.png" alt="本局 V-Pizza 結果畫面">
<p><small>紀錄編號：{esc(record["record_id"])}<br>原始資料：record.json。新版紀錄包含事件時間與約每秒的 Pizza 狀態抽樣；完整時間軸請開啟本機當次報告。</small></p></main></html>'''


def export_report(record, screen, directory=None):
    target = Path(directory) if directory is not None else report_directory()
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromisoformat(record["completed_at"]).strftime("%Y%m%d_%H%M%S")
    filename = f'V-Pizza_{stamp}_{record["difficulty"]["id"]}_{record["record_id"][:8]}.zip'
    final = target / filename
    # A retry replaces this same session, never creates another record ID.
    with tempfile.TemporaryDirectory(prefix=".report-", dir=target) as work:
        work = Path(work)
        (work / "record.json").write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        (work / "report.html").write_text(render_html(record), encoding="utf-8")
        theme.save_screen(screen, work / "result.png")
        archive = work / "package.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
            for name in ("record.json", "report.html", "result.png"):
                output.write(work / name, name)
        os.replace(archive, final)
    return final.resolve()


def open_report_folder():
    path = report_directory().resolve()
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])
