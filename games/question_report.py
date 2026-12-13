"""Question-specific report content; deletion scores keep their own denominators."""
import html

def render(record,chart):
    questions=record.get('details',{}).get('questions',[])
    if not questions:return ''
    esc=lambda value:html.escape(str(value))
    def timestamp(value):
        return '—' if value is None else f'{int(value)//60}:{int(value)%60:02d} ({value:.2f}s)'
    status={'scheduled':'尚未出題','correct':'正確','wrong':'答錯','missed':'漏答','active':'進行中'}
    rows=[]
    for q in questions:
        due=timestamp(q['due_at']) if q['due_at'] is not None else '立即回答（語音結束後20秒內）'
        offset='—' if q['timing_offset_seconds'] is None else f"{q['timing_offset_seconds']:+.3f} 秒"
        page=f"出題頁 {q.get('announced_page') or '—'} → 作答／結束頁 {q.get('answered_page') or q.get('closed_page') or '—'}"
        rows.append(f"<tr id=\"question-{esc(q['question_id'])}\"><td>{esc(q['question_id'])}<br>{esc(q['category'])}</td><td>{esc(q['prompt'])}<br><small>{esc(q['source'])}<br>{esc(page)}</small></td><td>{esc(q['correct_answer'])}</td><td>{esc(q['selected_answer'] or '—')}</td><td>{esc(due)}</td><td>{esc(timestamp(q['answered_at']))}<br>時間偏差 {esc(offset)}</td><td>{esc(status.get(q['status'],q['status']))}<br>提早 {q['early_attempts']}／逾時 {q.get('late_attempts',0)} 次</td></tr>")
    buckets={}
    for event in record['events']:
        if event['kind'] not in ('question_correct','question_wrong','question_miss'):continue
        row=buckets.setdefault(int(event['time_seconds']//60),[0,0]);row[0]+=event['kind']=='question_correct';row[1]+=1
    curves=chart([(minute+1,correct/total*100) for minute,(correct,total) in sorted(buckets.items())],
                 '問答當局曲線：每分鐘正確占比',maximum=100)
    response=[(q['answered_at']/60,q['response_seconds']) for q in questions if q['status']=='correct' and q['response_seconds'] is not None]
    offsets=[(q['answered_at']/60,abs(q['timing_offset_seconds'])) for q in questions if q['status']=='correct' and q['timing_offset_seconds'] is not None]
    if response:curves+=chart(response,'立即題：正確作答反應時間（分鐘／秒）',' s')
    if offsets:curves+=chart(offsets,'指定時間題：正確作答時間誤差絕對值（分鐘／秒）',' s')
    return '<h2>問答成績與當局曲線</h2><p>問答與刪數字分開計分。未出題不算漏答；提前作答會記錄，但仍可等指定時間再送出。指定時間以扣除暫停的總時鐘為準。指定時間作答窗內的單擊優先對應該題，其他時間對應最近播報的立即題。</p>'+curves+'<p><a href="questions.csv">下載逐題作答 CSV</a></p><div class="scroll"><table><thead><tr><th>題號／類型</th><th>問題與依據</th><th>正確答案</th><th>實際答案</th><th>指定時間</th><th>作答時間</th><th>結果</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
