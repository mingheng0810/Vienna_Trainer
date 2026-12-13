import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import random,unittest
from unittest.mock import patch
import pygame
from games import multi_capacity_tasks as tasks,number_comparison as numbers

class AnswerRefreshTests(unittest.TestCase):
    def test_answer_is_replaced_and_every_remaining_word_changes_position(self):
        q=tasks.TaskSession(random.Random(12))
        task=q.tasks[0];q.tick(task.announce_at);q.audio_finished(task,task.announce_at)
        before=list(q.word_bank);value=task.correct_answer
        self.assertEqual(q.answer(value,task.announce_at+1,page=2),'correct')
        self.assertEqual(len(q.word_bank),20);self.assertEqual(len(set(q.word_bank)),20)
        self.assertNotIn(value,q.word_bank);self.assertIn(value,q.used_answers)
        self.assertEqual(len(set(q.word_bank)-set(before)),1)
        for word in set(before)&set(q.word_bank):self.assertNotEqual(before.index(word),q.word_bank.index(word))
        for future in q.tasks[1:]:self.assertIn(future.correct_answer,q.word_bank)
        change=q.word_bank_history[-1]
        self.assertEqual(change['reason'],'answer_refresh');self.assertEqual(change['page'],2)
        self.assertEqual(change['replacement']['removed'],value)
        self.assertEqual(q.answer(value,task.announce_at+2),'locked')

    def test_wrong_answer_refreshes_but_early_or_inactive_click_does_not(self):
        q=tasks.TaskSession(random.Random(9))
        task=q.tasks[0];before=list(q.word_bank)
        self.assertEqual(q.answer(before[0],0),'inactive');self.assertEqual(q.word_bank,before)
        q.tick(task.announce_at)
        self.assertEqual(q.answer(task.correct_answer,task.announce_at),'listening')
        self.assertEqual(q.word_bank,before)
        q.audio_finished(task,task.announce_at+1)
        wrong=next(a for a in q.word_bank if a!=task.correct_answer)
        self.assertEqual(q.answer(wrong,task.announce_at+2),'wrong')
        self.assertNotIn(wrong,q.word_bank)
        self.assertIn(wrong,q.used_answers)

    def test_session_locks_the_clicked_value_not_the_replacement_at_that_index(self):
        s=numbers.Session(random.Random(2),started=0,settings={'voice':False})
        task=s.quiz.tasks[0];value=task.correct_answer;index=s.bank_options().index(value)
        with patch.object(pygame.time,'get_ticks',return_value=int(task.announce_at*1000)):
            self.assertEqual(s.answer_question(index),'correct')
        self.assertEqual(s.answered_words,{value})
        self.assertNotIn(value,s.bank_options())
        self.assertNotIn(s.bank_options()[index],s.answered_words)

    def test_progressive_schedule_stays_fixed_when_answers_refresh(self):
        q=tasks.TaskSession(random.Random(4),count=15,tolerance=5)
        times=[t.announce_at for t in q.tasks]
        gaps=[b-a for a,b in zip(times,times[1:])]
        self.assertGreater(sum(gaps[:3])/3,sum(gaps[-3:])/3)
        self.assertTrue(300<=times[-1]<=310)
        self.assertTrue(all(t.deadline<=360 for t in q.tasks))
        first=q.tasks[0];q.tick(first.announce_at);q.audio_finished(first,first.announce_at)
        q.answer(first.correct_answer,first.announce_at+1)
        self.assertEqual([t.announce_at for t in q.tasks],times)

if __name__=='__main__':unittest.main()
