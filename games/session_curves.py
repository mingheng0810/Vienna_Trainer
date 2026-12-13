"""Single-session time courses, with explicit denominators and missing-data gaps."""
import html,math

def finite(value):return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)
def average(values):return sum(values)/len(values) if values else None
def percent(n,d):return 100*n/d if d else None
def esc(value):return html.escape(str(value))
def clock(value):return f'{int(value)//60}:{int(value)%60:02d}'

def aggregate(record,seconds=30):
    if seconds not in (30,60):raise ValueError('Only 30- or 60-second windows are supported')
    duration=max(.001,record['duration_seconds'])
    rows=[]
    counters=('correct','misses','false_alarms','correct_deletions','wrong_deletions','missed_deletions',
              'delete_clicks','wrong_delete_clicks','question_correct','question_wrong','question_missed')
    arrays=('rt','hold','question_rt','timing','tilt','outside','not_upright')
    for i in range(math.ceil(duration/seconds)):
        start=i*seconds;end=min(duration,start+seconds)
        rows.append(dict(start_seconds=start,end_seconds=end,**{k:0 for k in counters},**{k:[] for k in arrays}))
    def at(t):
        if not finite(t) or t<0 or t>duration+0.001:return None
        return rows[min(len(rows)-1,int(t//seconds))]
    details=record.get('details',{})
    use_clicks=record['game']=='number_comparison' and any(e['kind']=='selection_on' for e in record['events'])
    pages=details.get('pages',[])
    for e in record['events']:
        row=at(e['time_seconds'])
        if row is None:continue
        kind=e['kind']
        if record['game'] in ('vigil','signal_detection'):
            key={'correct':'correct','miss':'misses','false_alarm':'false_alarms'}.get(kind)
            if key:row[key]+=1
            if kind=='correct' and finite(e.get('reaction_seconds')):row['rt'].append(e['reaction_seconds']*1000)
        if record['game']=='number_comparison':
            key={'correct':'correct_deletions','wrong_delete':'wrong_deletions','missed_delete':'missed_deletions'}.get(kind)
            if key:row[key]+=1
            if kind=='selection_on':
                try:
                    page=pages[e['page']-1];reference=page[e['row']-1]
                    targets={v for v,m in zip(reference['left'],reference['reference_marks']) if m}
                    value=reference['right'][e['column']-1]
                except (IndexError,KeyError,TypeError):continue
                row['delete_clicks']+=1;row['wrong_delete_clicks']+=value not in targets
        key={'question_correct':'question_correct','question_wrong':'question_wrong','question_miss':'question_missed'}.get(kind)
        if key:row[key]+=1
    for item in details.get('inputs',[]):
        row=at(item['pressed_at'])
        if row is not None:row['hold'].append(item['hold_seconds']*1000)
    for q in details.get('questions',[]):
        row=at(q.get('answered_at'))
        if row is None or q['status']!='correct':continue
        if finite(q.get('response_seconds')):row['question_rt'].append(q['response_seconds']*1000)
        if finite(q.get('timing_offset_seconds')):row['timing'].append(abs(q['timing_offset_seconds'])*1000)
    for sample in record.get('samples',[]):
        row=at(sample['time_seconds'])
        if row is None:continue
        if finite(sample.get('tilt_degrees')):row['tilt'].append(abs(sample['tilt_degrees']))
        if isinstance(sample.get('in_zone'),bool):row['outside'].append(int(not sample['in_zone']))
        if isinstance(sample.get('upright'),bool):row['not_upright'].append(int(not sample['upright']))
    for row in rows:
        c,m,f=row['correct'],row['misses'],row['false_alarms']
        row['error_percent']=percent(m+f,c+m+f)
        row['miss_percent']=percent(m,c+m)
        if record['game']=='number_comparison':
            row['error_percent']=percent(row['wrong_delete_clicks'],row['delete_clicks']) if use_clicks else percent(row['wrong_deletions'],row['correct_deletions']+row['wrong_deletions'])
            row['miss_percent']=None # Only the page submission establishes missed deletions.
        row['correct_deletions_per_minute']=row['correct_deletions']*60/(row['end_seconds']-row['start_seconds'])
        qc,qw,qm=row['question_correct'],row['question_wrong'],row['question_missed']
        row['question_error_percent']=percent(qw+qm,qc+qw+qm)
        row['question_miss_percent']=percent(qm,qc+qw+qm)
        for field,key in (('mean_rt_ms','rt'),('mean_hold_ms','hold'),('question_mean_rt_ms','question_rt'),
                          ('question_timing_error_ms','timing'),('mean_tilt_degrees','tilt')):row[field]=average(row[key])
        for field,key in (('outside_sample_percent','outside'),('tilt_exceed_sample_percent','not_upright')):
            mean=average(row[key]);row[field]=mean*100 if mean is not None else None
        row['reaction_count']=len(row['rt']);row['hold_count']=len(row['hold'])
        for key in arrays:row.pop(key)
    return rows

def plot(points,title,duration,unit,maximum=None,raw_points=None):
    valid=[v for t,v in points if finite(v)]
    raw=[(t,v) for t,v in (raw_points or []) if finite(t) and finite(v) and 0<=t<=duration]
    maximum=maximum or max(1,max(valid+[v for t,v in raw],default=1)*1.1)
    duration=max(.001,duration)
    out=[f'<svg viewBox="0 0 1000 275" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title><text x="24" y="28" font-size="18">{esc(title)}</text>']
    for fraction in (0,.5,1):
        y=215-fraction*150
        out.append(f'<line x1="75" y1="{y}" x2="960" y2="{y}" stroke="#d5dfe8"/><text x="12" y="{y+5}" font-size="14">{maximum*fraction:.1f}</text>')
    for i in range(5):
        t=duration*i/4;x=75+885*i/4
        out.append(f'<text x="{x}" y="240" text-anchor="middle" font-size="14">{clock(t)}</text>')
    out.append(f'<text x="24" y="52" font-size="13">{esc(unit)}</text><text x="505" y="264" text-anchor="middle" font-size="14">本局有效時間（分:秒，已扣除暫停）</text>')
    if raw_points is not None:
        out.append('<text x="180" y="52" font-size="14">淡色小點：逐次紀錄　實線／大點：分段平均</text>')
    for t,value in raw:
        x=75+885*t/duration;y=215-150*value/maximum
        out.append(f'<circle class="intra-raw-point" cx="{x:.2f}" cy="{y:.2f}" r="3" fill="#5388ae" fill-opacity="0.4"><title>逐次紀錄 {t:.3f}秒：{value:.2f} {esc(unit)}</title></circle>')
    segment=[];segments=[]
    for t,value in points:
        if not finite(value):
            if segment:segments.append(segment);segment=[]
            continue
        x=75+885*min(duration,max(0,t))/duration;y=215-150*value/maximum
        segment.append((x,y))
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="#00859e"><title>{clock(t)}：{value:.2f} {esc(unit)}</title></circle>')
    if segment:segments.append(segment)
    for part in segments:
        if len(part)>1:out.append('<polyline fill="none" stroke="#00859e" stroke-width="2" points="'+' '.join(f'{x:.2f},{y:.2f}' for x,y in part)+'"/>')
    if not valid and not raw:out.append('<text x="500" y="140" text-anchor="middle" fill="#52677c" font-size="18">這段紀錄沒有足夠資料</text>')
    return ''.join(out)+'</svg>'

def page_misses(record):
    ends={e['page']:e['time_seconds'] for e in record['events'] if e['kind']=='page_submit'}
    points=[];elapsed=0
    for p in record.get('details',{}).get('page_results',[]):
        elapsed=ends.get(p['page'],elapsed+p['duration_seconds'])
        points.append((elapsed,percent(p['missed'],p['correct']+p['missed'])))
    return points

def render(record):
    duration=record['duration_seconds'];game=record['game']
    default=30 if duration<=600 else 60
    out=['<section id="session-curves"><h2>當局反應速度、失誤率與漏按率</h2>',
         '<p>只使用這一局的紀錄，橫軸是扣除暫停的有效練習時間；每個點為該時間區段的統計。沒有觀測值時留白斷線，不以0補值。反應時間越低越快，失誤率與漏按率越低越好。</p>',
         '<div class="intra-controls"><button type="button" data-intra-button="30" onclick="intraChoose(30)">每30秒</button><button type="button" data-intra-button="60" onclick="intraChoose(60)">每1分鐘</button></div>',
         '<style>.intra-grid{display:grid;grid-template-columns:1fr;gap:14px}.intra-controls button[aria-pressed="true"]{background:#073855;color:white}.intra-table{max-height:350px;overflow:auto}.intra-grid svg{min-width:0}</style>']
    if game in ('vigil','signal_detection'):
        out.append('<p class="muted">失誤率＝（漏按＋誤按）／（正確＋漏按＋誤按）；漏按率＝漏按／（正確＋漏按）。依判定時刻分段，尚未判定的目標不納入分母。反應時間圖的小點為每次正確作答，實線為分段平均；誤按、漏按另列，不假造其反應時間。按住時間包含未觀測到放開的時長下限。</p>')
    elif game=='number_comparison':
        out.append('<p class="muted">刪數字以正確劃除速度、誤刪率為主，沒有單一刺激起點，故不編造刪數字反應時間。誤刪率按實際劃除點擊計算，包含之後取消的誤刪；舊紀錄缺點擊資料時使用最終劃除事件。漏刪只能在交頁時確認，另外按頁提交時間顯示。問答的反應時間、失誤率及漏答率分開繪製。</p>')
    else:out.append('<p class="muted">Pizza 為連續控制，沒有單次反應時間或漏按率；改列當局傾倒角度及偏離比例。偏離比例按已記錄的樣本計算，並非精確時間占比。</p>')
    for seconds in (30,60):
        rows=aggregate(record,seconds)
        out.append(f'<div data-intra-interval="{seconds}"><h3>每{seconds}秒的當局變化</h3><div class="intra-grid">')
        specs=[]
        if game in ('vigil','signal_detection'):
            specs=[('mean_rt_ms','平均反應時間','ms',None),('error_percent','失誤率','%',100),('miss_percent','漏按率','%',100),('mean_hold_ms','平均按住時間','ms',None)]
        elif game=='number_comparison':
            specs=[('correct_deletions_per_minute','正確劃除速度','次/分鐘',None),('error_percent','刪數字誤刪率','%',100)]
        else:specs=[('mean_tilt_degrees','平均傾倒角度絕對值','度',None),('outside_sample_percent','位置偏離樣本比例','%',100),('tilt_exceed_sample_percent','傾倒超標樣本比例','%',100)]
        for field,title,unit,maximum in specs:
            raw=None
            if field=='mean_rt_ms':raw=[(e['time_seconds'],e['reaction_seconds']*1000) for e in record['events'] if e['kind']=='correct' and finite(e.get('reaction_seconds'))]
            elif field=='mean_hold_ms':raw=[(p['pressed_at'],p['hold_seconds']*1000) for p in record.get('details',{}).get('inputs',[])]
            elif field=='mean_tilt_degrees':raw=[(s['time_seconds'],abs(s['tilt_degrees'])) for s in record.get('samples',[]) if finite(s.get('tilt_degrees'))]
            out.append(plot([((r['start_seconds']+r['end_seconds'])/2,r[field]) for r in rows],title,duration,unit,maximum,raw))
        if game=='number_comparison':
            out.append(plot(page_misses(record),'逐頁漏刪率（按提交時間）',duration,'%',100))
            if record.get('details',{}).get('questions'):
                out.append('</div><h3>輔助問答：當局反應與失誤</h3><div class="intra-grid">')
                for field,title,unit,maximum in [('question_mean_rt_ms','立即問答平均反應時間','ms',None),('question_error_percent','問答失誤率','%',100),('question_miss_percent','問答漏答率','%',100),('question_timing_error_ms','指定時間平均絕對誤差','ms',None)]:
                    key={'question_mean_rt_ms':'response_seconds','question_timing_error_ms':'timing_offset_seconds'}.get(field)
                    raw=[(q['answered_at'],abs(q[key])*1000) for q in record['details']['questions'] if q['status']=='correct' and finite(q.get('answered_at')) and finite(q.get(key))] if key else None
                    out.append(plot([((r['start_seconds']+r['end_seconds'])/2,r[field]) for r in rows],title,duration,unit,maximum,raw))
        if game=='number_comparison':
            columns=[('correct_deletions_per_minute','正確劃除/分鐘'),('error_percent','誤刪率%'),('missed_deletions','交頁時確認漏刪數'),('question_mean_rt_ms','問答反應ms'),('question_error_percent','問答失誤率%'),('question_miss_percent','問答漏答率%')]
        elif game=='pizza':columns=[('mean_tilt_degrees','傾倒角度'),('outside_sample_percent','位置偏離樣本%'),('tilt_exceed_sample_percent','傾倒超標樣本%')]
        else:columns=[('mean_rt_ms','反應時間ms'),('error_percent','失誤率%'),('miss_percent','漏按率%'),('correct','正確'),('misses','漏按'),('false_alarms','誤按')]
        out.append('</div><details><summary>查看分段數據／下載CSV</summary>'+f'<p><a href="session_curve_{seconds}s.csv">下載每{seconds}秒資料</a></p><div class="intra-table"><table><tr><th>本局時段</th>'+''.join(f'<th>{title}</th>' for field,title in columns)+'</tr>')
        for r in rows:
            fmt=lambda v:'—' if v is None else f'{v:.2f}'
            out.append(f'<tr><td>{clock(r["start_seconds"])}～{clock(r["end_seconds"])}</td>'+''.join(f'<td>{fmt(r[field])}</td>' for field,title in columns)+'</tr>')
        out.append('</table></div></details></div>')
    out.append(f'''<script>function intraChoose(n){{document.querySelectorAll('[data-intra-interval]').forEach(function(e){{e.hidden=Number(e.dataset.intraInterval)!==n}});document.querySelectorAll('[data-intra-button]').forEach(function(b){{b.setAttribute('aria-pressed',String(Number(b.dataset.intraButton)===n))}})}}intraChoose({default});</script></section>''')
    return ''.join(out)

def document(record,style):
    title=record['game_name']+'｜當局表現曲線'
    link_label='返回這一局的完整報告與逐頁回顧' if record['game']=='number_comparison' else '返回這一局的完整報告'
    return '<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+esc(title)+'</title><style>'+style+'</style><main><h1>'+esc(title)+'</h1><p>'+esc(record['completed_at'])+'・有效時間 '+clock(record['duration_seconds'])+'・紀錄 '+esc(record['record_id'])+'</p><p><a href="report.html">'+link_label+'</a></p>'+render(record)+'</main></html>'
