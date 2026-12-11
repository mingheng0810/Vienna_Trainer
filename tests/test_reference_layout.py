import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import copy,random,unittest,wave
from unittest.mock import patch
from types import SimpleNamespace
import pygame
from games import theme,rendering,number_comparison as numbers
from games import multi_capacity_view as view,multi_capacity_data as data
from games import answer_choices as choices,multi_capacity_profile as profile
from games.question_speech import prompt_files,complete_prompt

class GlobalTimerTests(unittest.TestCase):
    def test_manual_next_does_not_reset_global_deadline(self):
        s=numbers.Session(started=0)
        s.submit(100000)
        self.assertEqual(s.page_index,1)
        self.assertFalse(s.advance_if_due(209999))
        self.assertTrue(s.advance_if_due(210000))
        self.assertEqual(s.page_index,2)
        self.assertEqual(s.page_results[-1]['duration_seconds'],110)
        for now in (210000,420000,630000,999999):self.assertFalse(s.advance_if_due(now))
        self.assertEqual(s.page_index,2)
        self.assertIsNone(s.page_remaining(420000))

    def test_3m30_once_advances_last_page_and_finishes(self):
        s=numbers.Session(started=0)
        for n in range(5):s.submit((n+1)*10000)
        self.assertTrue(s.advance_if_due(210000))
        self.assertEqual(s.finished_seconds,210)
        self.assertEqual(len(s.page_results),6)
        self.assertFalse(s.advance_if_due(420000))

class ReferenceLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):pygame.init();pygame.display.set_mode((1000,700))

    def test_popup_blocks_grid_clicks_and_close_preserves_clock(self):
        s=numbers.Session(started=0)
        numbers.handle_click(s,view.PHONE_BUTTON.center)
        self.assertEqual(s.active_tab,2)
        before=[r['marks'][:] for r in s.pages[0]]
        numbers.handle_click(s,view.cell_rect(2,2).center)
        self.assertEqual([r['marks'] for r in s.pages[0]],before)
        numbers.handle_click(s,view.CLOSE_BUTTON.center)
        self.assertEqual(s.active_tab,0)
        numbers.handle_click(s,view.cell_rect(2,2).center)
        self.assertTrue(s.pages[0][2]['marks'][2])

    def test_bank_is_below_grid_and_controls_are_on_right(self):
        self.assertGreater(view.BANK_RECT.top,view.NEXT_BUTTON.bottom)
        self.assertGreater(view.PHONE_BUTTON.left,view.cell_rect(0,4).right)
        for index in range(30):self.assertTrue(view.BANK_RECT.contains(view.bank_option_rect(index)))

    def test_same_session_bank_and_close_distractors(self):
        bank=numbers.Session(random.Random(20)).bank_options()
        self.assertEqual(len(set(bank)),30)
        q=data.QUESTION_BANK[9]
        similar=choices.hard_distractors(q)
        self.assertIn('692-8174',similar)
        self.assertTrue(all(x!=q.answer for x in similar))
        classification=next(q for q in data.QUESTION_BANK if q.answer=='Typewriter')
        selected=[classification]+list(data.QUESTION_BANK[:12])
        bank=choices.build_word_bank(selected,random.Random(9))
        for word in ('Typewriter','Radio','Television','Cassette player'):self.assertIn(word,bank)

    def test_direct_complete_audio_has_no_generic_instruction_prefix(self):
        self.assertEqual(prompt_files(SimpleNamespace(question_id='q35',due_at=None)),['q35.wav'])
        timed=SimpleNamespace(question_id='q35',due_at=85)
        self.assertEqual(prompt_files(timed),['timed_intro.wav','minutes_01.wav','seconds_25.wav','q35.wav'])
        expected=0
        for name in prompt_files(timed):
            with wave.open(str(theme.ASSETS/'audio'/'multi_capacity'/name)) as audio:expected+=audio.getnframes()/audio.getframerate()
        self.assertAlmostEqual(complete_prompt('q35',85).get_length(),expected,delta=0.03)

class ProfileTests(unittest.TestCase):
    def test_no_fabricated_norms_or_small_sample_percentiles(self):
        self.assertEqual(profile.personal_rank(70,[20,30,40,50]),(None,None,4))
        pr,z,n=profile.personal_rank(30,[10,20,30,40,50])
        self.assertEqual(pr,50);self.assertEqual(z,0);self.assertEqual(n,5)
        self.assertEqual(profile.personal_rank(3,[3]*5),(50,None,5))
        self.assertEqual(profile.personal_rank(1,[2,3,4,5,6],higher=False)[0],100)

    def test_history_excludes_current_future_duplicates_and_other_modes(self):
        base={'record_id':'current','game':'number_comparison','status':'completed','cohort':'same',
              'completed_at':'2026-12-11T20:00:00+08:00','duration_seconds':100,'config':{'multi_task':True},
              'scoring':{},'metrics':{'correct':10,'accuracy_percent':90,'hit_rate_percent':80},'details':{}}
        old=copy.deepcopy(base);old.update(record_id='old',completed_at='2026-12-10T20:00:00+08:00')
        future=copy.deepcopy(base);future.update(record_id='future',completed_at='2026-12-12T20:00:00+08:00')
        self.assertEqual(len(profile.prior_records(base,[base,old,old,future])),1)
        report=profile.render(base,[old])
        self.assertIn('Raw score',report)
        self.assertIn('本局原始表現剖面',report)
        self.assertIn('沒有正式測驗的常模',report)
        self.assertIn('至少5局',report)

if __name__=='__main__':unittest.main()
