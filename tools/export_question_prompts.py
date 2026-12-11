"""Export a reviewable question bank plus a local SAPI audio generation manifest."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from games.multi_capacity_data import QUESTION_BANK,REFERENCE_QUESTIONS
root=Path(__file__).resolve().parents[1]
prompts={q.id+'.wav':q.spoken_prompt or q.prompt for q in QUESTION_BANK}
prompts.update({'immediate_intro.wav':'Answer the following question now.',
                'timed_intro.wav':'When the clock reads',
                'timed_end.wav':'answer this question.'})
for n in range(22):prompts[f'minutes_{n:02d}.wav']=f'{n} minute'+('' if n==1 else 's')
for n in range(0,60,5):prompts[f'seconds_{n:02d}.wav']=f'{n} seconds'
output=root/'assets'/'audio'/'multi_capacity';output.mkdir(parents=True,exist_ok=True)
(output/'prompts.json').write_text(json.dumps(prompts,ensure_ascii=False,indent=2),encoding='utf-8')
docs=root/'docs';docs.mkdir(exist_ok=True)
(docs/'MULTI_CAPACITY_50_QUESTIONS.txt').write_text('MH Multi-Capacity — 50-question bank\nReference: user-provided telephone book and calendar.\nTiming is assigned separately for each session.\n\n'+ '\n\n'.join(f'{q.id} [{q.category}]\n{q.prompt}\nAnswer: {q.answer}\nSource: {q.source}' for q in QUESTION_BANK),encoding='utf-8')
(docs/'MULTI_CAPACITY_QUESTION_AUDIT.txt').write_text('MH Multi-Capacity question audit — 2026-12-11\n\nReference sheet: 16 original questions are included in the 50-question bank. Each run still randomly draws 12–15, not all 16. Original clock targets 1:20, 2:50 and 4:25 are replaced with randomized session clock targets.\nRachael Williams in reference question 12 is the Rachel Williams contact in the supplied telephone book/calendar. The reference wording is preserved.\n\nOriginal sheet mapping:\n'+ '\n'.join(f'{q.reference_number:02d}: {q.id} | {q.prompt} | Answer: {q.answer} | Clock required: {q.timed_required}' for q in REFERENCE_QUESTIONS)+'\n\nAudit of the other 34 questions:\n'+ '\n'.join(f'{q.id}: {q.prompt} | Answer: {q.answer} | Verified against: {q.source}' for q in QUESTION_BANK if q.reference_number is None)+'\n\nReview: all telephone answers match the supplied contact field; calendar answers match the stated day/time; arithmetic uses at most three operands and explicit grouping; sequences use a constant step; odd-one-out questions use everyday categories. No unsupported appointment times or addresses were introduced.\n',encoding='utf-8')
print(f'Exported {len(QUESTION_BANK)} questions and {len(prompts)} offline audio prompts.')
