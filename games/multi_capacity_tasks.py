"""Deterministic question scheduling and scoring using the active session clock."""
from dataclasses import dataclass,field,asdict
import random
from .multi_capacity_data import QUESTION_BANK,ANSWER_POOL
from .answer_choices import build_word_bank

def clock_text(seconds):
    seconds=int(seconds)
    return f'{seconds//60}:{seconds%60:02d}'

@dataclass
class Task:
    question_id: str
    category: str
    prompt: str
    correct_answer: str
    source: str
    announce_at: float
    due_at: float|None
    opens_at: float
    deadline: float
    options: list
    status: str='scheduled'
    selected_answer: str|None=None
    answered_at: float|None=None
    announced_at: float|None=None
    audio_finished_at: float|None=None
    timing_offset_seconds: float|None=None
    response_seconds: float|None=None
    early_attempts: int=0
    late_attempts: int=0

class TaskSession:
    def __init__(self,rng=None,count=None,tolerance=2,emit=None,previous_first=None):
        rng=rng or random.Random()
        count=count or rng.randint(12,15)
        if count not in range(12,16):raise ValueError('Question count must be 12 to 15.')
        self.tolerance=tolerance
        self.emit=emit or (lambda *args,**kwargs:None)
        self.closed=False
        self.active=None
        self.last_expired=None
        self.tasks=[]
        self.feedback=''
        self.used_answers=set()
        chosen=[]
        for category,n in (('telephone',3),('calendar',3),('arithmetic',3),('sequence',1),('classification',1)):
            chosen+=rng.sample([q for q in QUESTION_BANK if q.category==category],n)
        chosen+=rng.sample([q for q in QUESTION_BANK if q not in chosen],count-len(chosen))
        rng.shuffle(chosen)
        # Avoid repeating the first spoken question across consecutive launches.
        first=next(i for i,q in enumerate(chosen) if not q.timed_required and q.id!=previous_first)
        chosen[0],chosen[first]=chosen[first],chosen[0]
        self.word_bank=build_word_bank(chosen,rng)
        timed_indices={i for i,q in enumerate(chosen) if q.timed_required}
        candidates=[i for i in range(1,count) if i not in timed_indices]
        timed_indices.update(rng.sample(candidates,max(0,rng.randint(4,5)-len(timed_indices))))
        announce=rng.randrange(15,36,5)
        for i,question in enumerate(chosen):
            # At least 65 seconds between prompts; even 15 questions finish
            # before 21 minutes. Each immediate answer gets 20s after speech.
            if i:announce+=rng.randrange(65,81,5)
            due=announce+rng.randrange(30,46,5) if i in timed_indices else None
            options=list(self.word_bank)
            self.tasks.append(Task(question.id,question.category,question.prompt,question.answer,question.source,
                                   announce,due,due-tolerance if due else announce,
                                   due+tolerance if due else announce+50,options))

    def tick(self,now):
        announced=[]
        if self.closed:return announced
        if self.active and now>self.active.deadline:
            task=self.active;task.status='missed';self.active=None
            self.last_expired=task
            self.emit('question_miss',task.deadline,question_id=task.question_id,
                      expected_answer=task.correct_answer,due_seconds=task.due_at)
            self.feedback='Response window closed.'
        if self.active is None:
            pending=next((t for t in self.tasks if t.status=='scheduled'),None)
            if pending and now>=pending.announce_at:
                pending.status='active';pending.announced_at=now
                self.active=pending;self.feedback='';announced.append(pending)
                self.last_expired=None
                self.emit('question_announced',now,question_id=pending.question_id,category=pending.category,
                          prompt=pending.prompt,due_seconds=pending.due_at,
                          response_open_seconds=pending.opens_at,deadline_seconds=pending.deadline)
        return announced

    def audio_finished(self,task,now):
        if task.audio_finished_at is not None or task.status!='active':return
        task.audio_finished_at=now
        if task.due_at is None:
            task.opens_at=now
            task.deadline=now+20
            self.feedback=''
        self.emit('question_audio_finished',now,question_id=task.question_id,
                  response_open_seconds=task.opens_at,deadline_seconds=task.deadline)

    def answer(self,value,now):
        self.tick(now)
        if value in self.used_answers:
            self.feedback='This answer is already locked for this session.'
            return 'locked'
        task=self.active
        if task is None:
            if self.last_expired:
                expired=self.last_expired;expired.late_attempts+=1
                self.emit('question_late',now,question_id=expired.question_id,selected_answer=value,
                          due_seconds=expired.due_at,deadline_seconds=expired.deadline)
                self.feedback='Too late. The response window has closed.'
                return 'late'
            return 'inactive'
        if task.due_at is None and task.audio_finished_at is None:
            self.feedback='Wait until the question finishes.'
            return 'listening'
        if now<task.opens_at:
            task.early_attempts+=1
            self.emit('question_early',now,question_id=task.question_id,selected_answer=value,due_seconds=task.due_at)
            self.feedback='Not yet. Answer at the requested time.'
            return 'early'
        task.selected_answer=value;task.answered_at=now
        self.used_answers.add(value)
        task.status='correct' if value==task.correct_answer else 'wrong'
        if task.due_at is not None:task.timing_offset_seconds=round(now-task.due_at,4)
        else:task.response_seconds=round(now-(task.audio_finished_at if task.audio_finished_at is not None else task.announced_at),4)
        self.emit('question_'+task.status,now,question_id=task.question_id,category=task.category,
                  selected_answer=value,expected_answer=task.correct_answer,due_seconds=task.due_at,
                  timing_offset_seconds=task.timing_offset_seconds,response_seconds=task.response_seconds)
        self.active=None
        self.feedback='Answer recorded.'
        return task.status

    def finish(self,now):
        if self.closed:return
        if self.active:
            self.active.status='missed'
            self.emit('question_miss',now,question_id=self.active.question_id,
                      expected_answer=self.active.correct_answer,reason='session_end')
            self.active=None
        self.closed=True

    def metrics(self):
        counts={status:sum(t.status==status for t in self.tasks) for status in ('correct','wrong','missed')}
        presented=sum(t.status not in ('scheduled',) for t in self.tasks)
        rt=[t.response_seconds for t in self.tasks if t.status=='correct' and t.response_seconds is not None]
        offsets=[abs(t.timing_offset_seconds) for t in self.tasks if t.status=='correct' and t.timing_offset_seconds is not None]
        return {'question_count':len(self.tasks),'questions_presented':presented,
                'questions_not_presented':sum(t.status=='scheduled' for t in self.tasks),
                'question_correct':counts['correct'],'question_wrong':counts['wrong'],'question_missed':counts['missed'],
                'question_early_attempts':sum(t.early_attempts for t in self.tasks),
                'question_late_attempts':sum(t.late_attempts for t in self.tasks),
                'question_accuracy_percent':round(counts['correct']/presented*100,3) if presented else None,
                'question_mean_response_seconds':round(sum(rt)/len(rt),4) if rt else None,
                'question_mean_abs_timing_error_seconds':round(sum(offsets)/len(offsets),4) if offsets else None}

    def records(self):return [asdict(t) for t in self.tasks]
