"""Paired physical response presses, active-time holds and training penalties."""
import pygame

FREE_HOLD_SECONDS=0.3
PENALTY_RAMP_SECONDS=1.0
SCORING={'hold_free_seconds':FREE_HOLD_SECONDS,'hold_penalty_ramp_seconds':PENALTY_RAMP_SECONDS,
         'training_score_formula':'100*correct/(correct+misses+false_alarms)*mean(hold_credit for response_triggered presses)',
         'hold_credit_formula':'max(0,1-max(0,hold_seconds-0.3)/1.0)',
         'response_keys':['Space','Enter'],'held_key_repeat_counts':False}

def credit(seconds):return max(0.0,1.0-max(0.0,seconds-FREE_HOLD_SECONDS)/PENALTY_RAMP_SECONDS)

def render_report(record,chart):
    if 'training_score' not in record['metrics']:return ''
    import html
    holds=record.get('details',{}).get('inputs',[])
    reasons={'released':'已放開','session_end':'結束時仍按住','pause':'暫停前仍按住',
             'focus_lost':'切換視窗','controller_disconnected':'手把中斷','aborted':'提前結束','restarted':'重新開始'}
    rows=[]
    for row in holds:
        release='未觀測到放開' if row['released_at'] is None else f"{row['released_at']:.3f} 秒"
        rows.append(f"<tr><td>{row['press_id']}</td><td>{html.escape(row['input_source'])}</td><td>{row['pressed_at']:.3f} 秒</td><td>{release}</td><td>{row['hold_seconds']*1000:.0f} ms</td><td>{html.escape(reasons.get(row['end_reason'],row['end_reason']))}</td></tr>")
    curve=chart([(r['pressed_at']/60,r['hold_seconds']*1000) for r in holds],'每次按住時間（橫軸：分鐘；縱軸：毫秒）',' ms') if holds else ''
    return '<h2>按下至放開紀錄與長按扣分</h2><p>空白鍵／Enter／手把X皆記錄按住時間。0.3秒內不扣分，超過後每多1秒，該次作答的長按係數減少1，最低為0。練習分數＝100×正確／（正確＋漏按＋誤按）×有效作答按鍵的平均長按係數；命中率與反應時間保留原始值。此為訓練用評分，非正式測驗常模。重複KeyDown與同時按另一鍵不會多次作答。未放開就暫停、切換視窗或結束時，時長為已觀測下限，仍參與扣分。</p>'+curve+'<p><a href="inputs.csv">下載逐次按鍵 CSV</a></p><table><tr><th>按鍵編號</th><th>輸入</th><th>按下</th><th>放開</th><th>按住時長</th><th>狀態</th></tr>'+''.join(rows)+'</table>'

class ResponseInput:
    def __init__(self,log):
        self.log=log;self.active={};self.records=[];self.last_press_id=None

    def handle(self,event,now):
        if event.type==getattr(pygame,'WINDOWFOCUSLOST',-1):
            self.close(now,'focus_lost');return False
        if event.type==getattr(pygame,'JOYDEVICEREMOVED',-1):
            for token in list(self.active):
                if token[0]=='gamepad' and token[1]==getattr(event,'instance_id',None):self.release(token,now,'controller_disconnected')
            return False
        if event.type in (pygame.KEYDOWN,pygame.KEYUP) and event.key in (pygame.K_SPACE,pygame.K_RETURN):
            token=('keyboard',event.key);source='Space' if event.key==pygame.K_SPACE else 'Enter'
            down=event.type==pygame.KEYDOWN
            if down and getattr(event,'repeat',False):return False
        elif event.type in (pygame.JOYBUTTONDOWN,pygame.JOYBUTTONUP) and event.button==0:
            token=('gamepad',getattr(event,'instance_id',getattr(event,'joy',0)),event.button)
            source='Gamepad X';down=event.type==pygame.JOYBUTTONDOWN
        else:return False
        if not down:
            self.release(token,now,'released');return False
        if token in self.active:return False
        triggered=not self.active
        event=self.log.event('response_down',now,input_source=source,response_triggered=triggered)
        self.active[token]={'press_id':event['event_id'],'input_source':source,'pressed_at':now,
                            'response_triggered':triggered}
        if triggered:self.last_press_id=event['event_id']
        return triggered

    def release(self,token,now,reason):
        entry=self.active.pop(token,None)
        if entry is None:return
        end=max(entry['pressed_at'],now);duration=round(end-entry['pressed_at'],6)
        row={**entry,'ended_at':end,'released_at':end if reason=='released' else None,
             'hold_seconds':round(duration,6),'hold_credit':round(credit(duration),6),'end_reason':reason}
        self.records.append(row)
        if reason=='released':self.log.event('response_up',end,press_id=entry['press_id'],input_source=entry['input_source'])
        self.log.event('long_hold' if duration>FREE_HOLD_SECONDS else 'response_hold',entry['pressed_at'],
                       end_seconds=end,**row)

    def close(self,now,reason):
        for token in list(self.active):self.release(token,now,reason)

    def metrics(self,stats):
        hits=getattr(stats,'correct',getattr(stats,'hits',0))
        attempts=hits+stats.misses+stats.false_alarms
        base=100*hits/attempts if attempts else 0.0
        responses=[r for r in self.records if r['response_triggered']]
        factor=sum(r['hold_credit'] for r in responses)/len(responses) if responses else 1.0
        lengths=[r['hold_seconds'] for r in self.records]
        return {'response_press_count':len(self.records),
                'long_hold_count':sum(s>FREE_HOLD_SECONDS for s in lengths),
                'incomplete_hold_count':sum(r['released_at'] is None for r in self.records),
                'mean_hold_seconds':round(sum(lengths)/len(lengths),6) if lengths else None,
                'max_hold_seconds':max(lengths) if lengths else None,
                'response_base_score':round(base,3),'hold_penalty_points':round(base*(1-factor),3),
                'training_score':round(base*factor,3)}
