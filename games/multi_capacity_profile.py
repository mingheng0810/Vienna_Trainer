"""Raw performance report and explicitly personal, never official, percentiles."""
from datetime import datetime
import html,math,statistics

MIN_HISTORY=5

def finite(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)

def personal_rank(value,previous,higher=True):
    values=[float(v) for v in previous if finite(v)]
    if not finite(value) or len(values)<MIN_HISTORY:return None,None,len(values)
    better=sum(v<value if higher else v>value for v in values)
    tied=sum(v==value for v in values)
    percentile=100*(better+0.5*tied)/len(values)
    sd=statistics.stdev(values)
    z=((value-statistics.mean(values)) if higher else (statistics.mean(values)-value))/sd if sd>1e-12 else None
    return percentile,z,len(values)

def prior_records(record,history):
    result=[];seen=set()
    for item in history:
        if item.get('game')!='number_comparison' or item.get('status')!='completed' or item.get('record_id')==record.get('record_id'):continue
        if item.get('record_id') in seen:continue
        try:
            if datetime.fromisoformat(item['completed_at'])>=datetime.fromisoformat(record['completed_at']):continue
        except (KeyError,ValueError,TypeError):continue
        result.append(item);seen.add(item.get('record_id'))
    return result

def values(record):
    metrics=record['metrics'];duration=record['duration_seconds']
    result={'speed':metrics.get('correct',0)/(duration/60) if duration>0 else None,
            'accuracy':metrics.get('accuracy_percent'),'hit':metrics.get('hit_rate_percent'),
            'questions':metrics.get('question_accuracy_percent'),
            'response':metrics.get('question_mean_response_seconds'),
            'timing':metrics.get('question_mean_abs_timing_error_seconds')}
    for mode,timed in (('immediate',False),('timed',True)):
        items=[q for q in record.get('details',{}).get('questions',[]) if q.get('status') in ('correct','wrong','missed') and (q.get('due_at') is not None)==timed]
        result[mode]=100*sum(q['status']=='correct' for q in items)/len(items) if items else None
    return result

def profile_svg(rows,title,percentile=False):
    valid=[(label,value) for label,value in rows if finite(value)]
    height=86+len(rows)*42
    content=[f'<svg viewBox="0 0 1000 {height}" role="img" aria-label="{html.escape(title)}">']
    if percentile:content.append(f'<rect x="425" y="40" width="350" height="{height-68}" fill="#e4eaf0"/>')
    for tick in (0,25,50,75,100):
        x=250+7*tick
        content.append(f'<line x1="{x}" y1="34" x2="{x}" y2="{height-32}" stroke="#c8d3df"/><text x="{x}" y="24" text-anchor="middle" font-size="14">{tick}</text>')
    points=[]
    for index,(label,value) in enumerate(rows):
        y=64+index*42
        content.append(f'<text x="12" y="{y+5}" font-size="15">{html.escape(label)}</text>')
        if finite(value):
            x=250+7*max(0,min(100,value));points.append((x,y))
            content.append(f'<circle cx="{x:.2f}" cy="{y}" r="5" fill="#007f9b"><title>{value:.2f}</title></circle>')
        else:content.append(f'<text x="590" y="{y+5}" font-size="14">資料不足</text>')
    if len(points)>1:content.append('<polyline points="'+' '.join(f'{x:.2f},{y}' for x,y in points)+'" fill="none" stroke="#007f9b" stroke-width="2"/>')
    content.append('</svg>')
    return f'<h2>{html.escape(title)}</h2>'+''.join(content)

def render(record,history):
    if record['game']!='number_comparison':return ''
    esc=lambda text:html.escape(str(text))
    previous=prior_records(record,history)
    peers=[item for item in previous if item.get('cohort')==record.get('cohort')]
    raw=values(record)
    descriptors=(('speed','刪數字：正確劃除／分鐘',' 次/min',True),
                 ('accuracy','刪數字：判斷正確率',' %',True),
                 ('hit','刪數字：目標命中率',' %',True),
                 ('questions','問答：正確率',' %',True),
                 ('immediate','立即問答：正確率',' %',True),
                 ('timed','指定時間問答：正確率',' %',True),
                 ('response','立即問答：平均反應時間',' 秒',False),
                 ('timing','指定時間：平均絕對誤差',' 秒',False))
    rows=[];personal=[]
    for key,label,unit,higher in descriptors:
        current=raw[key];pr,z,n=personal_rank(current,[values(item)[key] for item in peers],higher)
        raw_text=f'{current:.2f}{unit}' if finite(current) else '—'
        pr_text=f'{pr:.1f}' if pr is not None else '—'
        z_text=f'{z:+.2f}' if z is not None else '—'
        rows.append(f'<tr><th>{esc(label)}</th><td>{esc(raw_text)}</td><td>{pr_text}</td><td>{z_text}</td><td>{n}</td></tr>')
        personal.append((label.replace('：',' · '),pr))
    shape=('pages','rows_per_page','numbers_per_side','global_advance_seconds','advance_rule','session_limit_seconds')
    baseline=[item for item in previous if item.get('config',{}).get('multi_task') is False
              and item.get('scoring',{}).get('version')==record.get('scoring',{}).get('version')
              and all(item.get('config',{}).get(key)==record.get('config',{}).get(key) for key in shape)]
    baseline_section='<p>尚無相同換頁規則的已完成單項練習；單項基準與多工變化暫不計算。</p>'
    if record.get('config',{}).get('multi_task') and baseline:
        base=max(baseline,key=lambda item:item['completed_at']);b=values(base)
        lines=[]
        for key,label in (('speed','正確劃除／分鐘'),('accuracy','判斷正確率')):
            before,after=b[key],raw[key]
            difference=f'{after-before:+.2f}' if finite(before) and finite(after) else '—'
            before_text=f'{before:.2f}' if finite(before) else '—'
            after_text=f'{after:.2f}' if finite(after) else '—'
            lines.append(f'<tr><th>{label}</th><td>{before_text}</td><td>{after_text}</td><td>{difference}</td></tr>')
        baseline_section=f'<p>單項基準：{esc(base["completed_at"])}。這是個人練習的原始差異，未套用正式壓力耐受評分公式。</p><table><tr><th>指標</th><th>單項基準</th><th>本局多工</th><th>原始差異</th></tr>{"".join(lines)}</table>'
    table='<h2>MH 多工練習成績總表</h2><p>主要成績：刪數字的速度、正確率與命中率。問答為輔助作業，另外列分，不混入刪數字分數。</p><button onclick="window.print()">列印／儲存為 PDF</button><table><thead><tr><th>Test variable／指標</th><th>Raw score</th><th>個人 PR*</th><th>個人 Z*</th><th>歷史 N</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'
    note='<p class="muted">* 本工具沒有正式測驗的常模、同時作業能力或壓力耐受官方換算公式，因此不提供正式 PR／Z。個人 PR 僅與同設定、已完成且早於本局的個人歷史比較，至少5局才顯示；PR用中位秩處理同分，Z=(本局−歷史平均)/樣本標準差。反應時間與誤差改以較小為佳，方向統一為越高越好。Z平均0、標準差1，並非參考圖中的官方量尺。歷史資料無變異時Z留白。</p>'
    raw_chart=profile_svg([(label,raw[key]) for key,label in (('accuracy','刪數字判斷正確率'),('hit','刪數字目標命中率'),('questions','問答正確率'),('immediate','立即問答正確率'),('timed','指定時間問答正確率'))], '本局原始表現剖面（%）')
    personal_chart=profile_svg(personal,'個人歷史 PR 剖面（不是正式常模）',True)
    return table+note+'<h2>單項基準與本局多工比較</h2>'+baseline_section+raw_chart+personal_chart+'<p class="muted">個人PR圖中的陰影僅標示25～75百分位，不是正式常模的平均範圍。</p>'
