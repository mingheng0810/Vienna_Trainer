import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import random,unittest,wave
from games import multi_capacity_tasks as tasks,number_comparison as numbers
from games.question_speech import SpeechPlayer,prompt_files
from games import theme

class SixMinuteTests(unittest.TestCase):
    def test_new_prompts_do_not_wait_for_timed_answers_and_click_priority_is_time_based(self):
        q=tasks.TaskSession(random.Random(8))
        immediate=q.tasks[0];timed=next(t for t in q.tasks if t.due_at)
        immediate.announce_at=20;immediate.deadline=70
        timed.announce_at=10;timed.due_at=40;timed.opens_at=38;timed.deadline=42
        q.tasks=[timed,immediate]
        self.assertEqual(q.tick(10),[timed]);q.audio_finished(timed,15)
        self.assertEqual(q.tick(20),[immediate]);q.audio_finished(immediate,25)
        self.assertEqual(timed.status,'active')
        # Even with the newer immediate question still open, a click at the
        # promised clock time belongs to the timed task, independent of value.
        self.assertIs(q.response_task(40),timed)
        self.assertEqual(q.answer(immediate.correct_answer,40),'wrong')
        self.assertEqual(timed.selected_answer,immediate.correct_answer)
        self.assertEqual(immediate.status,'active')
        self.assertEqual(q.answer(immediate.correct_answer,41),'locked')

    def test_audio_busy_defers_new_voice_but_not_expiry(self):
        q=tasks.TaskSession(random.Random(9))
        first,second=q.tasks[:2]
        q.tick(first.announce_at)
        self.assertEqual(q.tick(second.announce_at,allow_announce=False),[])
        self.assertEqual(second.status,'scheduled')
        self.assertEqual(q.tick(second.announce_at+1),[second])

    def test_all_random_draws_fit_and_are_answerable_before_six_minutes(self):
        for seed in range(100):
            q=tasks.TaskSession(random.Random(seed))
            for second in range(361):
                for t in q.tick(second):q.audio_finished(t,second)
                target=q.response_task(second)
                if target and (target.due_at is None or second==target.due_at):q.answer(target.correct_answer,second)
            self.assertEqual(q.metrics()['question_correct'],len(q.tasks))

    def test_timer_saves_only_presented_pages_and_stops_exactly_at_360(self):
        s=numbers.Session(random.Random(3),started=0,settings={'voice':False})
        s.advance_if_due(210000)
        self.assertTrue(s.advance_if_due(360020))
        self.assertEqual(s.finished_seconds,360)
        record=s.make_record()
        self.assertEqual(record['duration_seconds'],360)
        self.assertEqual(record['pages_completed'],2)
        self.assertEqual(len(s.page_results),2)
        self.assertEqual(s.page_results[-1]['submission_reason'],'session_6m')
        self.assertFalse(s.advance_if_due(400000))

    def test_disabled_audio_does_not_hold_later_questions(self):
        s=numbers.Session(random.Random(3),started=0,settings={'voice':False})
        s.speech=SpeechPlayer(False)
        for second in range(361):s.update_questions(second*1000)
        self.assertEqual(s.quiz.metrics()['questions_presented'],len(s.quiz.tasks))
        self.assertIsNone(s.speech.task)

    def test_real_wav_durations_do_not_overlap_or_lose_questions(self):
        class SimulatedAudio:
            task=None;now=0;ends=0
            def __init__(self):self.starts=[]
            def start(self,task):
                assert self.task is None,'Previous voice was interrupted'
                self.task=task;duration=0
                for name in prompt_files(task):
                    with wave.open(str(theme.ASSETS/'audio'/'multi_capacity'/name)) as audio:
                        duration+=audio.getnframes()/audio.getframerate()
                self.ends=self.now+duration;self.starts.append(self.now)
                return True
            def update(self):
                if self.task is not None and self.now>=self.ends:
                    task=self.task;self.task=None;return task
            def stop(self):
                assert self.task is None or self.now>=self.ends,'Voice stopped before completion'
                self.task=None
        for seed in range(10):
            s=numbers.Session(random.Random(seed),started=0)
            s.speech=SimulatedAudio()
            for frame in range(1441):
                now=frame/4;s.speech.now=now;s.update_questions(int(now*1000))
                task=s.quiz.response_task(now)
                if task and task.audio_finished_at is not None and (task.due_at is None or now==task.due_at):
                    s.quiz.answer(task.correct_answer,now)
            self.assertEqual(s.quiz.metrics()['question_correct'],len(s.quiz.tasks))
            self.assertEqual(len(s.speech.starts),len(s.quiz.tasks))

if __name__=='__main__':unittest.main()
