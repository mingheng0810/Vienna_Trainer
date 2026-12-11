"""Enter real game screens using the active SDL video driver and isolated results."""
from pathlib import Path
import importlib,json,sys,tempfile
from unittest.mock import patch
import pygame

def run():
    app=sys.modules.get('__main__')
    if not hasattr(app,'draw_home'):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        app=importlib.import_module('main')
    from games import theme,signal_detection as signal,pizza_trim as pizza,vigil,number_comparison as numbers,results_browser
    original_events=theme.events
    def exit_after_drawing(callback):
        frame=[0]
        def events():
            yield from original_events()
            frame[0]+=1
            if frame[0]>=3:
                yield pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE)
        with patch.object(theme,'events',events):
            return callback()
    with tempfile.TemporaryDirectory() as directory:
        result_root=Path(directory)
        def result_path(name):
            path=result_root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            return path
        with patch.object(theme,'result_path',result_path),patch.object(pygame.joystick,'quit',side_effect=AssertionError('Never quit shared joystick subsystem on game entry')):
            screen=theme.set_display((1000,700))
            app.draw_home();theme.present()
            for _ in range(2):
                app.acquire_joystick()
                signal.Controller();vigil.Controller();pizza.Controller()
            for module in (signal,pizza,vigil,numbers):
                exit_after_drawing(module.run)
                app.restore_home_display()
            exit_after_drawing(lambda:signal.setup_menu(screen,signal.Controller()))
            exit_after_drawing(lambda:pizza.setup_menu(screen))
            exit_after_drawing(lambda:vigil.setup_menu(screen,vigil.Controller()))
            state,stats=signal.run_session(screen,0.2,{'minutes':0.2/60,'move_mode':'steady','light_background':True})
            assert state=='finished' and not stats.session_log.error
            exit_after_drawing(lambda:signal.result_screen(screen,stats))
            settings={'step_interval':1.2,'response_window':1.25,'events_per_hour':225,'consecutive':True,'minutes':0.2/60}
            state,stats=vigil.run_session(screen,0.2,settings=settings)
            assert state=='finished' and not stats.session_log.error
            exit_after_drawing(lambda:vigil.result_screen(screen,stats,settings))
            state,stats,force=pizza.run_test(screen,0.2,pizza.Controller())
            assert state=='finished' and not stats.session_log.error
            exit_after_drawing(lambda:pizza.result_screen(screen,stats,force))
            from games.question_speech import SpeechPlayer
            session=numbers.Session(settings={'show_text':True})
            session.started=pygame.time.get_ticks()-int(session.quiz.tasks[0].announce_at*1000)
            session.speech=SpeechPlayer(True)
            session.update_questions()
            assert session.quiz.active is not None and not session.audio_failed
            session.speech.pause();session.speech.resume()
            for tab in range(3):
                session.active_tab=tab
                numbers.draw_session(screen,session);theme.present()
            session.finish_questions(session.elapsed())
            exit_after_drawing(results_browser.run)
            app.restore_home_display();app.draw_home();theme.present()
            records=list(result_root.rglob('record.json'))
            assert len(records)==3
    info={'ok':True,'platform':sys.platform,'video_driver':pygame.display.get_driver(),
          'framebuffer_pixels':screen.surface.get_size(),'logical_size':screen.get_size(),
          'native_retina_backend':theme._mac_display is not None,'tested':['home','game_entry','settings','signal_gameplay_result','vigil_gameplay_result','pizza_gameplay_result','number_comparison','question_audio','reference_tables','results_browser']}
    if theme._mac_display:
        info['window_points']=theme._window.size
    if '--ui-smoke-test-output' in sys.argv:
        path=Path(sys.argv[sys.argv.index('--ui-smoke-test-output')+1]);path.write_text(json.dumps(info),encoding='utf-8')
    print(json.dumps(info))

if __name__=='__main__':run()
