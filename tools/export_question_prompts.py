"""Export a reviewable question bank plus a local SAPI audio generation manifest."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from games.multi_capacity_data import QUESTION_BANK
root=Path(__file__).resolve().parents[1]
prompts={q.id+'.wav':q.prompt for q in QUESTION_BANK}
prompts.update({'immediate_intro.wav':'Answer the following question now.',
                'timed_intro.wav':'When the clock reads',
                'timed_end.wav':'answer this question.'})
for n in range(22):prompts[f'minutes_{n:02d}.wav']=f'{n} minute'+('' if n==1 else 's')
for n in range(0,60,5):prompts[f'seconds_{n:02d}.wav']=f'{n} seconds'
output=root/'assets'/'audio'/'multi_capacity';output.mkdir(parents=True,exist_ok=True)
(output/'prompts.json').write_text(json.dumps(prompts,ensure_ascii=False,indent=2),encoding='utf-8')
docs=root/'docs';docs.mkdir(exist_ok=True)
(docs/'MULTI_CAPACITY_50_QUESTIONS.txt').write_text('MH Multi-Capacity — 50-question bank\nReference: user-provided telephone book and calendar.\nTiming is assigned separately for each session.\n\n'+ '\n\n'.join(f'{q.id} [{q.category}]\n{q.prompt}\nAnswer: {q.answer}\nSource: {q.source}' for q in QUESTION_BANK),encoding='utf-8')
print(f'Exported {len(QUESTION_BANK)} questions and {len(prompts)} offline audio prompts.')
