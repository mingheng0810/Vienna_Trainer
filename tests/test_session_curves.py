import csv,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from games import session_curves as curves,session_record,theme

def record(game='vigil',duration=120):
    return {'game':game,'game_name':session_record.GAMES[game],'duration_seconds':duration,'events':[],
            'samples':[],'details':{},'completed_at':'2026-12-13T12:00:00+08:00','record_id':'this-session'}

class CalculationTests(unittest.TestCase):
    def test_rates_latency_empty_intervals_and_end_boundary(self):
        r=record(duration=90)
        r['events']=[{'kind':'correct','time_seconds':2,'reaction_seconds':.2},
                     {'kind':'correct','time_seconds':5,'reaction_seconds':.4},
                     {'kind':'miss','time_seconds':8},{'kind':'false_alarm','time_seconds':9},
                     {'kind':'miss','time_seconds':90}]
        rows=curves.aggregate(r,30)
        self.assertEqual(len(rows),3)
        self.assertAlmostEqual(rows[0]['mean_rt_ms'],300)
        self.assertEqual(rows[0]['error_percent'],50)
        self.assertAlmostEqual(rows[0]['miss_percent'],100/3)
        self.assertIsNone(rows[1]['mean_rt_ms']);self.assertIsNone(rows[1]['error_percent'])
        self.assertEqual(rows[2]['misses'],1);self.assertEqual(rows[2]['miss_percent'],100)
        self.assertEqual(len(curves.aggregate(r,60)),2)

    def test_deletion_and_auxiliary_questions_have_separate_denominators(self):
        r=record('number_comparison',75)
        r['details']['pages']=[[{'left':['1201','1202'],'reference_marks':[True,False],'right':['1201','1202'],'marks':[True,False]}]]
        r['events']=[{'kind':'selection_on','time_seconds':2,'page':1,'row':1,'column':1},
                     {'kind':'selection_on','time_seconds':3,'page':1,'row':1,'column':2},
                     {'kind':'selection_off','time_seconds':4,'page':1,'row':1,'column':2},
                     {'kind':'correct','time_seconds':2},
                     {'kind':'missed_delete','time_seconds':75},
                     {'kind':'page_submit','time_seconds':75,'page':1},
                     {'kind':'question_wrong','time_seconds':10}]
        r['details']['page_results']=[{'page':1,'duration_seconds':75,'correct':1,'missed':1}]
        rows=curves.aggregate(r)
        self.assertEqual(rows[0]['error_percent'],50)
        self.assertEqual(rows[0]['question_error_percent'],100)
        self.assertEqual(rows[0]['correct_deletions_per_minute'],2)
        self.assertIsNone(rows[0]['mean_rt_ms']);self.assertIsNone(rows[2]['miss_percent'])
        self.assertEqual(rows[2]['missed_deletions'],1)
        self.assertEqual(curves.page_misses(r),[(75,50)])

    def test_last_partial_window_uses_actual_seconds_and_pizza_does_not_invent_reactions(self):
        r=record('number_comparison',75)
        r['events']=[{'kind':'correct','time_seconds':70}]
        self.assertEqual(curves.aggregate(r)[2]['correct_deletions_per_minute'],4)
        r=record('pizza',60)
        r['samples']=[{'time_seconds':1,'tilt_degrees':-4,'in_zone':True,'upright':True},
                      {'time_seconds':2,'tilt_degrees':2,'in_zone':False,'upright':False}]
        row=curves.aggregate(r)[0]
        self.assertEqual(row['mean_tilt_degrees'],3)
        self.assertEqual(row['outside_sample_percent'],50)
        self.assertIsNone(row['mean_rt_ms']);self.assertIsNone(row['miss_percent'])

    def test_no_line_bridges_an_interval_without_observations(self):
        chart=curves.plot([(15,200),(45,None),(75,400)],'反應',90,'ms')
        self.assertEqual(chart.count('<circle '),2)
        self.assertNotIn('<polyline',chart)
        self.assertIn('1:30',chart)
        chart=curves.plot([(15,200),(45,400)],'反應',90,'ms')
        self.assertEqual(chart.count('<polyline'),1)

    def test_raw_response_dots_and_average_line_share_one_plot(self):
        chart=curves.plot([(15,300),(45,400)],'反應',60,'ms',raw_points=[(1,200),(5,400),(31,400)])
        self.assertEqual(chart.count('class="intra-raw-point"'),3)
        self.assertEqual(chart.count('<polyline'),1)
        r=record();r['events']=[{'kind':'correct','time_seconds':2,'reaction_seconds':.2},
                               {'kind':'false_alarm','time_seconds':3},{'kind':'miss','time_seconds':4}]
        rendered=curves.render(r)
        # The two interval panels each contain one actual reaction dot.
        self.assertEqual(rendered.count('class="intra-raw-point"'),2)

class EntryTests(unittest.TestCase):
    def test_curve_opens_only_the_selected_record_not_history(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'selected'/'record.json';path.parent.mkdir()
            r=record();path.write_text(json.dumps(r),encoding='utf-8')
            with patch.object(session_record,'read_records',side_effect=AssertionError('Must not read other sessions')),patch.object(session_record.webbrowser,'open') as opened:
                session_record.open_record(path,curve=True)
            target=path.parent/'session_curve.html'
            self.assertTrue(target.is_file())
            text=target.read_text(encoding='utf-8')
            self.assertIn('this-session',text)
            self.assertIn('每30秒',text);self.assertIn('每1分鐘',text)
            self.assertNotIn('橫軸為同設定的第幾局',text)
            opened.assert_called_once_with(target.resolve().as_uri())

    def test_completed_session_writes_current_curves_and_csv(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(theme,'result_path',lambda name:Path(folder)/name):
            log=session_record.SessionLog('vigil',{},60)
            log.event('correct',5,reaction_seconds=.25)
            log.event('miss',60)
            self.assertTrue(log.finish({'correct':1,'misses':1},60))
            parent=log.path.parent
            for interval,count in ((30,2),(60,1)):
                with (parent/f'session_curve_{interval}s.csv').open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
                self.assertEqual(len(rows),count)
            self.assertIn('當局反應速度', (parent/'report.html').read_text(encoding='utf-8'))
            with patch.object(session_record.webbrowser,'open') as opened:log.open(curve=True)
            opened.assert_called_once_with((parent/'session_curve.html').resolve().as_uri())

if __name__=='__main__':unittest.main()
