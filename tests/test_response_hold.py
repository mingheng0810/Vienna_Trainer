import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import csv,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pygame
from games import response_input as inputs,session_record,theme,rendering,vigil,signal_detection as signal

def key(kind,code=pygame.K_SPACE,**extra):return pygame.event.Event(kind,key=code,**extra)

class HoldTests(unittest.TestCase):
    def tracker(self):return inputs.ResponseInput(session_record.SessionLog('vigil',{}))

    def test_paired_holds_repeat_and_overlapping_keys(self):
        t=self.tracker()
        self.assertTrue(t.handle(key(pygame.KEYDOWN),1))
        self.assertFalse(t.handle(key(pygame.KEYDOWN,repeat=True),1.4))
        self.assertFalse(t.handle(key(pygame.KEYDOWN),1.5))
        self.assertFalse(t.handle(key(pygame.KEYDOWN,pygame.K_RETURN),1.6))
        t.handle(key(pygame.KEYUP,pygame.K_RETURN),1.7)
        t.handle(key(pygame.KEYUP),1.8)
        self.assertEqual(len(t.records),2)
        stats=SimpleNamespace(correct=10,misses=0,false_alarms=0)
        m=t.metrics(stats)
        self.assertAlmostEqual(t.records[-1]['hold_seconds'],0.8)
        self.assertEqual(m['response_base_score'],100)
        self.assertEqual(m['training_score'],50)
        self.assertEqual(m['long_hold_count'],1)
        self.assertEqual(m['incomplete_hold_count'],0)

    def test_longer_hold_strictly_reduces_score_and_short_tap_is_free(self):
        scores=[]
        for duration in (0.05,0.3,0.5,0.8,1.3,2):
            t=self.tracker();t.handle(key(pygame.KEYDOWN),0);t.handle(key(pygame.KEYUP),duration)
            scores.append(t.metrics(SimpleNamespace(hits=1,misses=0,false_alarms=0))['training_score'])
        self.assertEqual(scores,[100,100,80,50,0,0])

    def test_gamepad_release_disconnect_and_incomplete_pause(self):
        t=self.tracker()
        down=pygame.event.Event(pygame.JOYBUTTONDOWN,instance_id=17,button=0)
        self.assertTrue(t.handle(down,0));self.assertFalse(t.handle(down,0.2))
        t.handle(pygame.event.Event(pygame.JOYBUTTONUP,instance_id=17,button=0),0.1)
        t.handle(down,1)
        t.handle(pygame.event.Event(pygame.JOYDEVICEREMOVED,instance_id=17),1.6)
        self.assertEqual(t.records[-1]['end_reason'],'controller_disconnected')
        self.assertIsNone(t.records[-1]['released_at'])
        t.handle(key(pygame.KEYDOWN),2);t.close(3,'pause')
        t.close(5,'pause')
        self.assertEqual(len(t.records),3)
        self.assertEqual(t.records[-1]['hold_seconds'],1)
        self.assertIsNone(t.records[-1]['released_at'])

class GameIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):pygame.init();pygame.display.set_mode((1000,700))

    def exercise(self,module,root):
        class FakeClock:
            now=0
            def tick(self,*args):self.now=round(self.now+0.01,2)
        clock=FakeClock();sent=set()
        def events():
            now=round(clock.now,2)
            if now in sent:return []
            sent.add(now)
            return {0.11:[key(pygame.KEYDOWN)],0.21:[key(pygame.KEYDOWN)],
                    0.62:[key(pygame.KEYUP)],0.71:[key(pygame.KEYDOWN)]}.get(now,[])
        canvas=rendering.Canvas((1000,700),pygame.Surface((1000,700)))
        with patch.object(theme,'result_path',lambda name:root/name),patch.object(module.time,'perf_counter',lambda:clock.now),\
             patch.object(module,'clock',clock),patch.object(theme,'events',events),patch.object(theme,'present',lambda:None):
            if module is vigil:
                with patch.object(vigil.JumpGenerator,'next',return_value=True):
                    state,stats=vigil.run_session(canvas,0.8,settings={'minutes':0.8/60,'step_interval':0.1,
                            'response_window':0.25,'events_per_hour':225,'consecutive':True})
            else:
                with patch.object(signal,'move_interval',return_value=0.1),patch.object(signal,'next_pattern',
                            return_value=({(0,0),(1,0),(0,1),(1,1)},True,None)):
                    state,stats=signal.run_session(canvas,0.8,{'minutes':0.8/60,'move_mode':'steady','light_background':False})
        self.assertEqual(state,'finished')
        self.assertFalse(stats.session_log.error)
        record=stats.session_log.record
        self.assertEqual(record['metrics']['correct'],2)
        self.assertEqual(record['metrics']['response_press_count'],2)
        self.assertEqual(record['metrics']['incomplete_hold_count'],1)
        self.assertLess(record['metrics']['training_score'],record['metrics']['response_base_score'])
        path=stats.session_log.path
        with (path.parent/'inputs.csv').open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[-1]['released_at'],'')
        report=(path.parent/'report.html').read_text(encoding='utf-8')
        self.assertIn('按下至放開紀錄',report)
        self.assertIn('長按扣分',report)
        self.assertIn('inputs.csv',report)
        self.assertTrue(any(e['kind']=='long_hold' for e in record['events']))
        self.assertIn('training_score',(root/'index.csv').read_text(encoding='utf-8-sig'))
        self.assertIn('含長按扣分',session_record.render_learning_curve([record]))

    def test_both_real_games_record_holds_and_do_not_repeat_responses(self):
        for module in (vigil,signal):
            with self.subTest(game=module.__name__),tempfile.TemporaryDirectory() as folder:self.exercise(module,Path(folder))

if __name__=='__main__':unittest.main()
