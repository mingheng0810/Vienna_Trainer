import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import csv,json,random,tempfile,unittest,wave
from pathlib import Path
from unittest.mock import patch
import pygame
from games import multi_capacity_data as data,multi_capacity_tasks as tasks
from games import number_comparison as numbers,session_record,theme,rendering
from games.question_speech import SpeechPlayer

class QuestionBankTests(unittest.TestCase):
    def test_reference_table_and_bank(self):
        self.assertEqual(len(data.QUESTION_BANK),50)
        self.assertEqual(len(data.CONTACTS),16)
        self.assertEqual(len({q.id for q in data.QUESTION_BANK}),50)
        self.assertEqual(data.CONTACTS[9][3],'692-8173')
        self.assertEqual(data.CONTACTS[10][3],'231-2435')
        self.assertEqual(data.CONTACTS[8][3],'833-4852')
        for contact,question in zip(data.CONTACTS,data.QUESTION_BANK[:16]):
            self.assertEqual(contact[3],question.answer)
        self.assertEqual(data.CALENDAR[3][1][2],'')
        expected=[18,21,8,1220,1230,95,40,60,12,220]
        self.assertEqual([int(q.answer) for q in data.QUESTION_BANK if q.category=='arithmetic'],expected)
        for q in data.QUESTION_BANK:
            if q.category=='arithmetic':self.assertLessEqual(len(q.operands),3)

    def test_every_session_has_coverage_and_unique_answer_options(self):
        counts=set()
        for seed in range(100):
            session=tasks.TaskSession(random.Random(seed));counts.add(len(session.tasks))
            self.assertTrue(12<=len(session.tasks)<=15)
            self.assertEqual(len({t.question_id for t in session.tasks}),len(session.tasks))
            self.assertEqual({t.category for t in session.tasks},{'telephone','calendar','arithmetic','sequence','classification'})
            for task in session.tasks:
                self.assertEqual(len(task.options),20)
                self.assertEqual(len(set(task.options)),20)
                self.assertEqual(task.options,session.word_bank)
                self.assertEqual(task.options.count(task.correct_answer),1)
                self.assertLessEqual(task.deadline,360)
                if task.due_at is not None:self.assertEqual(task.due_at%5,0)
        self.assertEqual(counts,{12,13,14,15})

    def test_all_offline_speech_files_exist_and_are_playable(self):
        directory=theme.ASSETS/'audio'/'multi_capacity'
        prompts=json.loads((directory/'prompts.json').read_text(encoding='utf-8'))
        self.assertEqual(len(prompts),87)
        for name in prompts:
            with wave.open(str(directory/name)) as audio:
                self.assertGreater(audio.getnframes(),100)
                self.assertEqual(audio.getnchannels(),1)
                self.assertEqual(audio.getsampwidth(),2)
            if pygame.mixer.get_init():self.assertGreater(pygame.mixer.Sound(str(directory/name)).get_length(),0)

class TimingTests(unittest.TestCase):
    def test_answer_windows_and_timing_errors_are_separate(self):
        events=[]
        session=tasks.TaskSession(random.Random(4),count=12,emit=lambda *a,**k:events.append((a,k)))
        first=session.tasks[0]
        self.assertEqual(session.tick(first.announce_at),[first])
        self.assertEqual(session.answer(first.correct_answer,first.announce_at+1),'listening')
        session.audio_finished(first,first.announce_at+5)
        self.assertEqual(session.answer(first.correct_answer,first.announce_at+7),'correct')
        self.assertEqual(first.response_seconds,2)
        timed=next(t for t in session.tasks if t.due_at is not None)
        session.tasks=[timed];session.tick(timed.announce_at)
        session.audio_finished(timed,timed.announce_at+5)
        self.assertEqual(session.answer(timed.correct_answer,timed.due_at-3),'early')
        self.assertIs(session.active,timed)
        self.assertEqual(session.answer(timed.correct_answer,timed.due_at-2),'correct')
        self.assertEqual(timed.timing_offset_seconds,-2)
        other=tasks.TaskSession(random.Random(8),count=12)
        third=other.tasks[0];other.tick(third.announce_at);other.audio_finished(third,third.announce_at+5)
        wrong=next(a for a in third.options if a!=third.correct_answer)
        self.assertEqual(other.answer(wrong,third.announce_at+7),'wrong')
        self.assertIn(wrong,other.used_answers)
        fourth=other.tasks[1];other.tasks=[fourth];other.tick(fourth.announce_at);other.audio_finished(fourth,fourth.announce_at+5)
        other.tick(fourth.deadline+0.01)
        self.assertEqual(fourth.status,'missed')
        available=next(a for a in fourth.options if a not in other.used_answers)
        self.assertEqual(other.answer(available,fourth.deadline+1),'late')
        self.assertEqual(other.metrics()['question_late_attempts'],1)
        session.finish(timed.deadline+2);before=len(events)
        session.finish(1260);session.tick(1260)
        self.assertEqual(len(events),before)

    def test_pause_and_page_advance_share_active_clock(self):
        session=numbers.Session(started=0,settings={'voice':False})
        first=session.quiz.tasks[0].announce_at
        session.update_questions(int(first*1000))
        self.assertIsNotNone(session.quiz.active)
        session.paused_ms=10000
        self.assertEqual(session.elapsed(30000),20)
        self.assertFalse(session.advance_if_due(219999))
        self.assertTrue(session.advance_if_due(220000))
        self.assertEqual(session.page_results[0]['duration_seconds'],210)
        self.assertEqual(session.page_index,1)
        self.assertEqual(session.quiz.tasks[0].announced_at,first)

class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init();pygame.display.set_mode((1000,700))

    def test_complete_session_records_every_question_and_retry_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with patch.object(theme,'result_path',lambda name:root/name):
                session=numbers.Session(random.Random(1),started=0,settings={'question_count':12,'voice':False})
                for second in range(361):
                    session.update_questions(second*1000)
                    task=session.quiz.response_task(second)
                    if task and (task.due_at is None or second==task.due_at):
                        session.quiz.answer(task.correct_answer,second)
                    session.advance_if_due(second*1000)
                    if second in (60,120,180,260,360):session.submit(second*1000)
                    if session.finished_seconds is not None:break
                self.assertEqual(session.finished_seconds,360)
                self.assertEqual(session.quiz.metrics()['question_correct'],12)
                self.assertEqual(session.quiz.metrics()['question_missed'],0)
                numbers.save_session(session);numbers.save_session(session)
                record=json.loads(session.session_log.path.read_text(encoding='utf-8'))
                self.assertEqual(record['metrics']['question_correct'],12)
                self.assertGreater(record['metrics']['missed'],0)
                with (session.session_log.path.parent/'questions.csv').open(encoding='utf-8-sig',newline='') as stream:
                    rows=list(csv.DictReader(stream))
                self.assertEqual(len(rows),12)
                self.assertTrue(all(row['status']=='correct' for row in rows))
                with (root/'index.csv').open(encoding='utf-8-sig',newline='') as stream:self.assertEqual(len(list(csv.DictReader(stream))),1)
                report=(session.session_log.path.parent/'report.html').read_text(encoding='utf-8')
                self.assertIn('問答成績與當局曲線',report)
                self.assertIn('questions.csv',report)
                for row in rows:self.assertIn(row['correct_answer'],report)
                learning=session_record.render_learning_curve([record])
                self.assertIn('問答學習曲線',learning)

    def test_mouse_submission_and_audio_failure_fallback(self):
        session=numbers.Session(random.Random(8),started=0)
        session.speech=SpeechPlayer(False)
        with patch.object(pygame.time,'get_ticks',return_value=int(session.quiz.tasks[0].announce_at*1000)):
            session.update_questions()
            self.assertTrue(session.audio_failed)
            task=session.quiz.active
            index=session.bank_options().index(task.correct_answer)
            numbers.handle_click(session,numbers.bank_option_rect(index).center)
            self.assertEqual(task.status,'correct')
        canvas=rendering.Canvas((1000,700),pygame.Surface((1000,700)))
        for tab in range(3):
            session.active_tab=tab;numbers.draw_session(canvas,session)

if __name__=='__main__':unittest.main()
