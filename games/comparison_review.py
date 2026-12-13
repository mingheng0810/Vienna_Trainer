"""Offline, paged reconstruction of saved comparison sheets and question actions."""
import html

def esc(value):return html.escape(str(value))
def clock(value):return f'{int(value)//60}:{int(value)%60:02d}'

def outcomes(row,submitted=True):
    targets={value for value,marked in zip(row['left'],row['reference_marks']) if marked}
    result=[]
    for value,marked in zip(row['right'],row['marks']):
        target=value in targets
        status=('correct' if target else 'wrong') if marked else ('missed' if target else 'keep')
        if not submitted and status=='missed':status='pending'
        result.append((value,marked,status))
    return result

def page_intervals(record):
    details=record.get('details',{});results={r['page']:r for r in details.get('page_results',[])}
    ends={e['page']:e['time_seconds'] for e in record['events'] if e['kind']=='page_submit'}
    intervals=[];start=0
    for page in range(1,len(details.get('pages',[]))+1):
        if page in results:
            end=ends.get(page,start+results[page]['duration_seconds'])
            intervals.append((page,start,end,'submitted'));start=end
        elif details.get('unsubmitted_page')==page:
            intervals.append((page,start,record['duration_seconds'],'unsubmitted'))
        else:intervals.append((page,None,None,'unseen'))
    return intervals

def question_pages(question,intervals):
    # New records carry exact page context. Old records are explicitly inferred
    # from elapsed time, since page-boundary clicks cannot be reconstructed.
    def infer(when):
        if when is None:return None
        return next((p for p,a,b,status in intervals if a is not None and a<=when<=b),None)
    announced=question.get('announced_page') or infer(question.get('announced_at'))
    answered=question.get('answered_page') or infer(question.get('answered_at'))
    closed=question.get('closed_page')
    if closed is None and question.get('status')=='missed':
        end=max((b for p,a,b,s in intervals if b is not None),default=question['deadline'])
        closed=infer(min(question['deadline'],end))
    return announced,answered,closed

STYLE='''<style>
.review-nav{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}.review-nav button[aria-current="page"]{background:#073855;color:white}
.review-sheet{border:1px solid #9aaabd;padding:16px;margin:16px 0}.review-table{width:100%;min-width:850px;table-layout:fixed}
.review-sheet>.scroll{max-height:none;overflow-x:auto}
.review-table td,.review-table th{text-align:center;padding:9px 2px;font-variant-numeric:tabular-nums}
.review-table .row-num{width:30px}.review-table .divider{border-left:5px solid #b4bec8}
.review-number{position:relative;display:inline-block;font-size:18px;font-weight:700}
.review-marked:after{content:"";position:absolute;left:0;right:0;top:50%;border-top:2px solid currentColor;transform:rotate(-28deg)}
.review-table small{display:block;font-size:11px;margin-top:4px}.review-correct{background:#e0f3e8;color:#155831}
.review-wrong{background:#fde5e4;color:#8c2424}.review-missed{background:#fff0cf;color:#805000;outline:1px dashed #bc8300;outline-offset:-3px}
.review-pending{background:#e7ebef;color:#586477}.review-keep{background:white;color:#435266}.review-legend{line-height:2}
.review-bank{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;padding:10px;background:#fffddd}
.review-bank span{text-align:center;font-size:13px}.review-bank .locked{text-decoration:line-through;color:#666}
.review-questions td{font-size:13px}.review-questions .correct{background:#e0f3e8}.review-questions .wrong{background:#fde5e4}.review-questions .missed{background:#fff0cf}
@media print{.review-sheet[hidden]{display:block!important}.review-nav{display:none}.review-sheet{break-before:page}.review-sheet details>*{display:block}}
</style>'''

def render(record):
    if record['game']!='number_comparison' or not record.get('details',{}).get('pages'):return ''
    details=record['details'];pages=details['pages'];intervals=page_intervals(record)
    submitted={r['page']:r for r in details.get('page_results',[])}
    labels={'correct':'✓ 刪對','wrong':'✕ 誤刪','missed':'! 漏刪','keep':'· 正確保留','pending':'待劃（未提交）'}
    question_status={'correct':'✓ 答對','wrong':'✕ 答錯','missed':'! 漏答','scheduled':'未出題','active':'進行中'}
    output=[STYLE,'<h2 id="page-review">逐頁回顧</h2><p class="review-legend">✓ 綠色＝刪對　✕ 紅色＝誤刪　! 橙色＝漏刪　· 灰字＝正確保留。左側斜線為原本目標；右側斜線為實際劃除。未提交頁僅供回顧，不加入正式成績；未看到的頁不標示漏刪。</p>',
            '<nav class="review-nav" aria-label="選擇回顧頁"><button type="button" onclick="reviewStep(-1)">← 上一頁</button>']
    output.extend(f'<button type="button" data-review-button="{p}" onclick="reviewShow({p})">第{p}頁</button>' for p in range(1,len(pages)+1))
    output.append('<button type="button" onclick="reviewStep(1)">下一頁 →</button><span id="review-position" aria-live="polite"></span></nav>')
    for page,start,end,state in intervals:
        output.append(f'<section class="review-sheet" id="review-page-{page}" data-review-page="{page}"><h3>第 {page} / {len(pages)} 頁</h3>')
        if state=='unseen':
            output.append('<p>本局未看到這一頁，不列入成績，也不顯示為漏刪。</p></section>');continue
        result=submitted.get(page)
        output.append(f'<p>{clock(start)}～{clock(end)}・'+('已提交' if result else '未提交，不計分')+'</p>')
        if result:output.append(f'<p>刪對 {result["correct"]}　誤刪 {result["wrong"]}　漏刪 {result["missed"]}　正確保留 {result["correct_rejections"]}</p>')
        output.append('<div class="scroll"><table class="review-table"><thead><tr><th class="row-num">列</th><th colspan="5">參照區：原始劃線目標</th><th colspan="5" class="divider">作答區：本頁實際劃除與核對</th></tr></thead><tbody>')
        clicks=[e for e in record['events'] if e.get('page')==page and e['kind'] in ('selection_on','selection_off')]
        for row_index,row in enumerate(pages[page-1],1):
            output.append(f'<tr><th>{row_index:02d}</th>')
            for value,marked in zip(row['left'],row['reference_marks']):
                output.append(f'<td><span class="review-number {"review-marked" if marked else ""}">{esc(value)}</span></td>')
            for column,(value,marked,status) in enumerate(outcomes(row,state=='submitted'),1):
                history=[e for e in clicks if e.get('row')==row_index and e.get('column')==column]
                title='；'.join(f'{e["time_seconds"]:.3f}秒 {e["label"]}' for e in history)
                output.append(f'<td class="review-{status} {"divider" if column==1 else ""}" title="{esc(title)}"><span class="review-number {"review-marked" if marked else ""}">{esc(value)}</span><small>{labels[status]}</small></td>')
            output.append('</tr>')
        output.append('</tbody></table></div>')
        relevant=[]
        for q in details.get('questions',[]):
            if q['status']=='scheduled':continue
            announced,answered,closed=question_pages(q,intervals)
            if page not in (announced,answered,closed):continue
            phases=[]
            if announced==page:phases.append('本頁出題')
            if answered==page:phases.append('本頁作答')
            elif answered is not None:phases.append(f'第{answered}頁作答')
            elif closed==page:phases.append('本頁結束作答窗')
            estimate='（依時間推定頁面）' if q.get('announced_page') is None else ''
            due='立即題' if q['due_at'] is None else '指定 '+clock(q['due_at'])
            relevant.append(f'<tr class="{esc(q["status"])}"><td><a href="#question-{esc(q["question_id"])}">{esc(q["question_id"])}</a><br>{esc("／".join(phases)+estimate)}</td><td>{esc(q["prompt"])}</td><td>{esc(due)}<br>正解：{esc(q["correct_answer"])}</td><td>{esc(q.get("selected_answer") or "未作答")}<br>{question_status.get(q["status"],esc(q["status"]))}</td></tr>')
        output.append('<h4>本頁相關問答</h4>')
        output.append('<table class="review-questions"><tr><th>題號／階段</th><th>題目</th><th>條件／正確答案</th><th>實際答案／結果</th></tr>'+''.join(relevant)+'</table>' if relevant else '<p>這一頁沒有相關的已播報問答。</p>')
        if clicks:
            output.append('<details><summary>逐次點擊紀錄（包含取消劃除）</summary><table><tr><th>時間</th><th>位置</th><th>數字</th><th>操作</th></tr>')
            output.extend(f'<tr><td>{e["time_seconds"]:.3f}秒</td><td>第{e["row"]}列／第{e["column"]}欄</td><td>{esc(e["value"])}</td><td>{esc(e["label"])}</td></tr>' for e in clicks)
            output.append('</table></details>')
        history=details.get('word_bank_history',[])
        prior=[h for h in history if h['time_seconds']<=start]
        previous=[]
        if prior:
            snapshot=dict(prior[-1])
            if start>snapshot['time_seconds']:
                snapshot.update(time_seconds=start,reason='page_start',locked=sorted({q['selected_answer'] for q in details.get('questions',[]) if q.get('selected_answer') is not None and q.get('answered_at') is not None and q['answered_at']<=start}))
            previous=[snapshot]
        snapshots=previous+[h for h in history if start<h['time_seconds']<=end]
        if snapshots:
            output.append('<details><summary>本頁 Word bank 排列與打亂紀錄</summary>')
            for snapshot in snapshots:
                label={'initial':'初始排列','page_start':'本頁開始時排列','idle':'閒置打亂','answer_refresh':'作答後更新並重排'}.get(snapshot['reason'],snapshot['reason'])
                replacement=snapshot.get('replacement') if snapshot['reason']=='answer_refresh' else None
                extra=f'・移除 {esc(replacement["removed"])}，補入 {esc(replacement["added"])}' if replacement else ''
                output.append(f'<p>{clock(snapshot["time_seconds"])}・{esc(label)}{extra}</p><div class="review-bank">')
                output.extend(f'<span class="{"locked" if word in snapshot.get("locked",[]) else ""}">{esc(word)}</span>' for word in snapshot['options'])
                output.append('</div>')
            output.append('</details>')
        output.append('</section>')
    output.append('''<script>
var reviewCurrent=1;
function reviewShow(n){var sheets=document.querySelectorAll('[data-review-page]');if(n<1||n>sheets.length)return;reviewCurrent=n;sheets.forEach(function(s){s.hidden=Number(s.dataset.reviewPage)!==n});document.querySelectorAll('[data-review-button]').forEach(function(b){if(Number(b.dataset.reviewButton)===n)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});document.getElementById('review-position').textContent='第 '+n+' / '+sheets.length+' 頁'}
function reviewStep(delta){reviewShow(reviewCurrent+delta)}
reviewShow(1);
</script>''')
    return ''.join(output)
