import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import json,random,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import pygame
from games import multi_capacity_tasks as tasks,number_comparison as numbers
from games import comparison_review as review,session_record,theme

class IdleBankTests(unittest.TestCase):
    def test_idle_shuffle_preserves_answers_locks_and_active_tasks(self):
        q=tasks.TaskSession(random.Random(5))
        for t in q.tasks:t.announce_at+=100
        original=list(q.word_bank)
        q.used_answers.add(original[0])
        self.assertFalse(q.reshuffle_if_idle(29.99))
        self.assertTrue(q.reshuffle_if_idle(30,page=2))
        self.assertNotEqual(q.word_bank,original)
        self.assertCountEqual(q.word_bank,original)
        self.assertEqual(q.used_answers,{original[0]})
        self.assertTrue(all(t.options==q.word_bank for t in q.tasks))
        self.assertFalse(q.reshuffle_if_idle(59.99))
        first=q.tasks[0];q.tick(first.announce_at)
        before=list(q.word_bank)
        self.assertFalse(q.reshuffle_if_idle(first.announce_at+100))
        self.assertEqual(q.word_bank,before)
        first.status='correct'
        self.assertFalse(q.reshuffle_if_idle(first.announce_at+29.99))
        self.assertTrue(q.reshuffle_if_idle(first.announce_at+30))
        q.finish(300)
        self.assertFalse(q.reshuffle_if_idle(360))

    def test_click_does_not_reshuffle_the_displayed_answer_positions(self):
        s=numbers.Session(random.Random(3),started=0)
        s.quiz.tasks=[]
        before=list(s.bank_options())
        with patch.object(pygame.time,'get_ticks',return_value=31000):s.answer_question(0)
        self.assertEqual(s.bank_options(),before)
        s.update_questions(31000)
        self.assertNotEqual(s.bank_options(),before)
        self.assertIsNone(s.selected_word)
        self.assertEqual(s.session_log.events[-1]['kind'],'word_bank_shuffle')
        self.assertEqual(s.session_log.events[-1]['page'],1)

class ReviewTests(unittest.TestCase):
    def test_cell_classification_matches_actual_scoring(self):
        row={'left':['1201','1202','1203','1204','1205'],'reference_marks':[True,False,True,False,False],
             'right':['1201','1202','1203','1204','1201'],'marks':[True,True,False,False,False]}
        self.assertEqual([s for v,m,s in review.outcomes(row)],['correct','wrong','missed','keep','missed'])
        self.assertEqual([s for v,m,s in review.outcomes(row,False)],['correct','wrong','pending','keep','pending'])
        score=numbers.score_page([row])
        self.assertEqual((score['correct'],score['wrong'],score['missed'],score['correct_rejections']),(1,1,2,1))

    def test_cross_page_question_context_and_full_paged_report_persist(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(theme,'result_path',lambda name:Path(folder)/name):
            s=numbers.Session(random.Random(2),started=0,settings={'voice':False})
            task=s.quiz.tasks[0];s.quiz.tasks=[task]
            task.announce_at=10;task.due_at=110;task.opens_at=108;task.deadline=112
            s.update_questions(10000)
            s.toggle(0,0);s.toggle(0,0)
            s.submit(60000)
            with patch.object(pygame.time,'get_ticks',return_value=110000):
                s.answer_question(s.bank_options().index(task.correct_answer))
            self.assertEqual((task.announced_page,task.answered_page,task.closed_page),(1,2,2))
            with patch.object(pygame.time,'get_ticks',return_value=120000):s.save_telemetry('aborted')
            record=s.session_log.record
            html=(s.session_log.path.parent/'report.html').read_text(encoding='utf-8')
            self.assertEqual(html.count('data-review-page='),6)
            self.assertIn('reviewShow(1)',html)
            self.assertIn('未提交，不計分',html)
            self.assertIn('本局未看到這一頁',html)
            self.assertIn('逐次點擊紀錄',html)
            self.assertIn('取消劃除',html)
            self.assertIn('本頁出題',html);self.assertIn('本頁作答',html)
            self.assertIn('Word bank 排列',html)
            self.assertIn('announced_page',(s.session_log.path.parent/'questions.csv').read_text(encoding='utf-8-sig'))
            self.assertEqual(record['details']['questions'][0]['answered_page'],2)
            old=json.loads(json.dumps(record))
            for q in old['details']['questions']:
                for key in ('announced_page','answered_page','closed_page'):q.pop(key,None)
            self.assertIn('依時間推定頁面',session_record.render_report(old))

    def test_six_minute_miss_keeps_page_that_was_actually_visible(self):
        s=numbers.Session(random.Random(2),started=0)
        task=s.quiz.tasks[0];task.status='active';task.deadline=500
        s.quiz.tasks=[task]
        s.advance_if_due(360000)
        self.assertEqual(task.closed_page,1)
        self.assertEqual(s.session_log.events[-1]['page'],1)

if __name__=='__main__':unittest.main()
