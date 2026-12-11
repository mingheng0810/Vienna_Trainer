"""Exercise game logic and native-resolution drawing without user data writes."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import json
from pathlib import Path
import random
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from games import theme,rendering,signal_detection as signal,number_comparison as numbers

def run():
    pygame.init()
    pygame.display.set_mode((1000,700))
    canvas=rendering.Canvas((1000,700),pygame.Surface((1000,700)))
    assert theme.window_icon().get_width()>0
    assert theme.logo().get_width()>0
    theme.draw_menu_background(canvas)
    for text in ('找正方形','白點繞圈圈','刪數字','成績紀錄'):
        label=theme.ui_font(22).render(text,True,theme.TEXT)
        canvas.blit(label,(100,150))
    for f in (theme.ASSETS/'previews').glob('*.png'):
        assert pygame.image.load(f).get_width()>0
    from games.multi_capacity_data import QUESTION_BANK
    assert len(QUESTION_BANK)==50
    directory=theme.ASSETS/'audio'/'multi_capacity'
    prompts=json.loads((directory/'prompts.json').read_text(encoding='utf-8'))
    assert len(prompts)==87
    for name in prompts:
        assert (directory/name).is_file()
        if pygame.mixer.get_init():assert pygame.mixer.Sound(str(directory/name)).get_length()>0
    random.seed(2026)
    points=signal.create_initial_points();missing=None
    for i in range(250):
        before=set(points);old_missing=missing
        points,target,missing=signal.next_pattern(points,missing,i%7==0)
        assert points!=before and len(points) in (20,21)
        assert signal.square_count(points)==int(target)
        if old_missing is not None:assert old_missing not in points
    for light in (False,True):
        signal.draw_points(canvas,{(0,0)},light)
        expected=(0,0,0) if light else (255,255,255)
        assert canvas.surface.get_at(signal.pos_to_xy((0,0)))[:3]==expected
    assert signal.CELL_X==signal.CELL_Y
    session=numbers.Session(random.Random(3),started=0)
    assert not session.advance_if_due(209999)
    assert session.advance_if_due(210000)
    assert session.page_results[0]['missed']>0
    numbers.draw_session(canvas,session)
    if '--smoke-test-output' in sys.argv:
        out=Path(sys.argv[sys.argv.index('--smoke-test-output')+1])
        out.write_text(json.dumps({'ok':True,'platform':sys.platform,'pygame':pygame.version.ver}),encoding='utf-8')
    print('SMOKE_TEST_OK')
    pygame.quit()

if __name__=='__main__':run()
