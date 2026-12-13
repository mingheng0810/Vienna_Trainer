import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import unittest
from unittest.mock import patch
import pygame
from games import theme,vigil,signal_detection as signal,session_settings,rendering

class MouseBackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):pygame.init();pygame.display.set_mode((1000,700))

    def test_side_back_down_and_up_are_one_escape_action(self):
        down=pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=pygame.BUTTON_X1,pos=(20,30))
        up=pygame.event.Event(pygame.MOUSEBUTTONUP,button=pygame.BUTTON_X1,pos=(20,30))
        with patch.object(pygame.event,'get',return_value=[down,up]),patch.object(theme,'_canvas',None),patch.object(theme,'_mac_display',None):
            events=list(theme.events())
        self.assertEqual([e.type for e in events],[pygame.KEYDOWN,pygame.KEYUP])
        self.assertTrue(all(e.key==pygame.K_ESCAPE for e in events))
        self.assertEqual(sum(vigil.is_back(e) for e in events),1)
        self.assertEqual(sum(signal.is_back(e) for e in events),1)
        self.assertFalse(any(vigil.is_confirm(e) or signal.is_confirm(e) for e in events))

    def test_wheel_forward_and_normal_clicks_are_not_back(self):
        for button in (1,2,3,4,5,pygame.BUTTON_X2):
            for kind in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
                event=pygame.event.Event(kind,button=button,pos=(20,30))
                self.assertIs(theme.navigation_event(event),event)
        event=pygame.event.Event(pygame.MOUSEWHEEL,x=0,y=1)
        self.assertIs(theme.navigation_event(event),event)

    def test_browser_back_driver_mapping_and_repeat(self):
        for key,mod in ((pygame.K_AC_BACK,0),(pygame.K_LEFT,pygame.KMOD_ALT)):
            event=pygame.event.Event(pygame.KEYDOWN,key=key,mod=mod)
            self.assertEqual(theme.navigation_event(event).key,pygame.K_ESCAPE)
            repeated=pygame.event.Event(pygame.KEYDOWN,key=key,mod=mod,repeat=True)
            self.assertIsNone(theme.navigation_event(repeated))
        left=pygame.event.Event(pygame.KEYDOWN,key=pygame.K_LEFT,mod=0)
        self.assertIs(theme.navigation_event(left),left)

    def test_back_button_closes_settings_without_starting_a_game(self):
        surface=rendering.Canvas((1000,700),pygame.Surface((1000,700)))
        down=pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=pygame.BUTTON_X1,pos=(20,30))
        with patch.object(pygame.event,'get',return_value=[down]),patch.object(theme,'_canvas',None),patch.object(theme,'_mac_display',None),patch.object(theme,'present',lambda:None):
            self.assertIsNone(session_settings.choose(surface,'測試設定',[('minutes','時間',[('1分鐘',1)],0)]))

if __name__=='__main__':unittest.main()
