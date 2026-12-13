import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import json,random,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import pygame
from games import multi_capacity_data as data,multi_capacity_tasks as tasks
from games import number_comparison as numbers,multi_capacity_view as view,theme

class AnswerLockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):pygame.init();pygame.display.set_mode((1000,700))

    def test_single_wrong_click_consumes_future_answer_and_cannot_be_reused(self):
        s=numbers.Session(random.Random(7),started=0,settings={'voice':False})
        first,second=s.quiz.tasks[:2]
        # Use the next question's actual answer, as in the user's example.
        index=s.bank_options().index(second.correct_answer)
        with patch.object(pygame.time,'get_ticks',return_value=int(first.announce_at*1000)):
            view.handle_click(s,view.bank_option_rect(index).center)
            self.assertEqual(first.status,'wrong')
            self.assertIn(second.correct_answer,s.answered_words)
        self.assertNotIn(second.correct_answer,s.bank_options())
        s.quiz.tick(second.announce_at);s.quiz.audio_finished(second,second.announce_at)
        self.assertEqual(s.quiz.answer(second.correct_answer,second.due_at or second.announce_at),'locked')
        self.assertEqual(second.status,'active')
        self.assertIsNone(second.selected_answer)
        s.quiz.tick(second.deadline+0.01)
        self.assertEqual(second.status,'missed')
        self.assertEqual(len(s.quiz.used_answers),1)

    def test_early_click_does_not_consume_and_popups_toggle_on_same_button(self):
        s=numbers.Session(random.Random(4),started=0,settings={'voice':False})
        timed=next(t for t in s.quiz.tasks if t.due_at is not None)
        s.quiz.tasks=[timed]
        with patch.object(pygame.time,'get_ticks',return_value=int(timed.announce_at*1000)):
            view.handle_click(s,view.bank_option_rect(s.bank_options().index(timed.correct_answer)).center)
        self.assertFalse(s.answered_words)
        for button,tab in ((view.CALENDAR_BUTTON,1),(view.PHONE_BUTTON,2)):
            view.handle_click(s,button.center);self.assertEqual(s.active_tab,tab)
            view.handle_click(s,button.center);self.assertEqual(s.active_tab,0)

class RandomScheduleTests(unittest.TestCase):
    def test_random_order_times_and_response_gaps(self):
        orders=set();times=set()
        by_id={q.id:q for q in data.QUESTION_BANK}
        for seed in range(200):
            s=tasks.TaskSession(random.Random(seed),tolerance=(1,2,3,5)[seed%4])
            orders.add(tuple(t.question_id for t in s.tasks))
            times.add(tuple(t.announce_at for t in s.tasks))
            self.assertIsNone(s.tasks[0].due_at)
            self.assertTrue(3<=sum(t.due_at is not None for t in s.tasks)<=5)
            self.assertEqual(len(s.word_bank),20)
            self.assertEqual(len({t.correct_answer for t in s.tasks}),len(s.tasks))
            for t in s.tasks:
                if by_id[t.question_id].timed_required:self.assertIsNotNone(t.due_at)
                self.assertLessEqual(t.deadline,360)
                if t.due_at:self.assertTrue(30<=t.due_at-t.announce_at<=80)
            self.assertTrue(300<=s.tasks[-1].announce_at<=310)
            gaps=[b.announce_at-a.announce_at for a,b in zip(s.tasks,s.tasks[1:])]
            self.assertGreater(sum(gaps[:3]),sum(gaps[-3:]))
            for before,after in zip(s.tasks,s.tasks[1:]):
                self.assertTrue(10<=after.announce_at-before.announce_at<=40)

        self.assertEqual(len(orders),200);self.assertEqual(len(times),200)

    def test_default_launch_remembers_first_question_without_touching_scores(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            with patch.object(theme,'result_path',lambda name:root/name):
                first=numbers.Session().quiz.tasks[0].question_id
                self.assertEqual(json.loads((root/'multi_capacity_draw.json').read_text())['first_question'],first)
                second=numbers.Session().quiz.tasks[0].question_id
                self.assertNotEqual(first,second)
                self.assertEqual([p.name for p in root.iterdir()],['multi_capacity_draw.json'])

class QuestionAuditTests(unittest.TestCase):
    def test_reference_sixteen_answers_and_required_clock_questions(self):
        self.assertEqual([q.answer for q in data.REFERENCE_QUESTIONS],
                         ['18','692-8173','21','Dentist','8','Chestnut Street','Los Angeles',
                          '231-2435','833-4852','1230','10:30 AM','2:00 PM','10','Thursday evening','Swimming','Typewriter'])
        self.assertEqual([q.reference_number for q in data.REFERENCE_QUESTIONS],list(range(1,17)))
        self.assertEqual([q.reference_number for q in data.REFERENCE_QUESTIONS if q.timed_required],[3,5,13])
        spoken=json.loads((theme.ASSETS/'audio'/'multi_capacity'/'prompts.json').read_text(encoding='utf-8'))
        for q in data.QUESTION_BANK:self.assertEqual(spoken[q.id+'.wav'],q.spoken_prompt or q.prompt)

if __name__=='__main__':unittest.main()
