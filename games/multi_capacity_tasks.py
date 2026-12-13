"""Deterministic question scheduling and scoring using the active session clock."""
from dataclasses import dataclass,field,asdict
import random
from .multi_capacity_data import QUESTION_BANK,ANSWER_POOL
from .answer_choices import build_word_bank,hard_distractors
IDLE_SHUFFLE_SECONDS=30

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
    announced_page: int|None=None
    answered_page: int|None=None
    closed_page: int|None=None

class TaskSession:
    def __init__(self,rng=None,count=None,tolerance=2,emit=None,previous_first=None):
        rng=rng or random.Random()
        self.rng=rng
        self.last_announced_at=0
        self.last_shuffle_at=0
        count=count or rng.randint(12,15)
        if count not in range(12,16):raise ValueError('Question count must be 12 to 15.')
        self.tolerance=tolerance
        self.emit=emit or (lambda *args,**kwargs:None)
        self.closed=False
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
        self.word_bank_history=[{'time_seconds':0,'page':1,'reason':'initial','options':list(self.word_bank),'locked':[]}]
        timed_indices={i for i,q in enumerate(chosen) if q.timed_required}
        candidates=[i for i in range(1,count) if i not in timed_indices]
        timed_indices.update(rng.sample(candidates,max(0,rng.randint(3,5)-len(timed_indices))))
        # Spread the draw across almost the full session, with decreasing gaps.
        # Fewer questions get a gentler opening; every draw finishes announcing
        # at 5:00–5:10, leaving a timed response window before 6:00.
        first_time=rng.randint(15,20);last_time=rng.randint(300,310)
        gaps=count-1
        weights=[2.2-1.2*i/(gaps-1)+rng.uniform(-.04,.04) for i in range(gaps)]
        total=sum(weights);cumulative=0;announcements=[first_time]
        for weight in weights:
            cumulative+=weight
            announcements.append(round(first_time+(last_time-first_time)*cumulative/total))
        due_times={}
        def assign(indices):
            if not indices:return True
            i=indices[0];start=((announcements[i]+34)//5)*5
            choices=list(range(start,min(355,announcements[i]+50)+1,5));rng.shuffle(choices)
            for due in choices:
                if any(abs(other-due)<=2*tolerance+2 for other in due_times.values()):continue
                due_times[i]=due
                if assign(indices[1:]):return True
                del due_times[i]
            return False
        if not assign(sorted(timed_indices,reverse=True)):raise ValueError('Timed response windows overlap')
        for i,question in enumerate(chosen):
            announce=announcements[i]
            due=due_times.get(i)
            options=list(self.word_bank)
            self.tasks.append(Task(question.id,question.category,question.prompt,question.answer,question.source,
                                   announce,due,due-tolerance if due else announce,
                                   due+tolerance if due else announce+50,options))

    @property
    def active(self):
        return next((t for t in reversed(self.tasks) if t.status=='active'),None)

    def response_task(self,now):
        waiting=[t for t in self.tasks if t.status=='active']
        due=[t for t in waiting if t.due_at is not None and t.opens_at<=now<=t.deadline]
        if due:return min(due,key=lambda t:t.due_at)
        immediate=[t for t in waiting if t.due_at is None]
        return immediate[-1] if immediate else (waiting[-1] if waiting else None)

    def tick(self,now,allow_announce=True):
        announced=[]
        if self.closed:return announced
        for task in self.tasks:
            if task.status!='active' or now<=task.deadline:continue
            task.status='missed'
            self.last_expired=task
            self.emit('question_miss',task.deadline,question_id=task.question_id,
                      expected_answer=task.correct_answer,due_seconds=task.due_at)
            self.feedback='Response window closed.'
        if allow_announce:
            pending=next((t for t in self.tasks if t.status=='scheduled'),None)
            if pending and now>=pending.announce_at:
                pending.status='active';pending.announced_at=now
                self.last_announced_at=now
                self.feedback='';announced.append(pending)
                self.last_expired=None
                self.emit('question_announced',now,question_id=pending.question_id,category=pending.category,
                          prompt=pending.prompt,due_seconds=pending.due_at,
                          response_open_seconds=pending.opens_at,deadline_seconds=pending.deadline)
        return announced

    def reshuffle_if_idle(self,now,page=1):
        if self.closed or self.active is not None:return False
        if now-max(self.last_announced_at,self.last_shuffle_at)<IDLE_SHUFFLE_SECONDS:return False
        return self.reorder_bank(now,page,'idle')

    def reorder_bank(self,now,page,reason,replaced=None,previous_order=None):
        current=list(self.word_bank)
        before=list(previous_order) if previous_order is not None else current
        positions={word:i for i,word in enumerate(before)}
        for attempt in range(8):
            self.rng.shuffle(self.word_bank)
            if all(positions.get(word)!=i for i,word in enumerate(self.word_bank)):break
        else:self.word_bank[:]=current[1:]+current[:1]
        self.last_shuffle_at=now
        entry={'time_seconds':now,'page':page,'reason':reason,'options':list(self.word_bank),'locked':sorted(self.used_answers)}
        if replaced:entry['replacement']=replaced
        self.word_bank_history.append(entry)
        for task in self.tasks:
            if task.status=='scheduled':task.options=list(self.word_bank)
        self.emit('word_bank_shuffle',now,reason=reason,before=before,after=list(self.word_bank),locked=sorted(self.used_answers),replacement=replaced)
        return True

    def refresh_after_answer(self,value,now,page):
        # Preserve all still-available correct answers; replace only the word
        # just consumed, using a fresh unused distractor, then move positions.
        before=list(self.word_bank)
        candidates=list(dict.fromkeys(a for q in QUESTION_BANK for a in hard_distractors(q)[:3]))+list(ANSWER_POOL)
        candidates=list(dict.fromkeys(a for a in candidates if a not in self.word_bank and a not in self.used_answers))
        replacement=self.rng.choice(candidates)
        self.word_bank[self.word_bank.index(value)]=replacement
        self.reorder_bank(now,page,'answer_refresh',{'removed':value,'added':replacement},before)

    def audio_finished(self,task,now):
        if task.audio_finished_at is not None or task.status!='active':return
        task.audio_finished_at=now
        if task.due_at is None:
            task.opens_at=now
            task.deadline=now+20
            self.feedback=''
        self.emit('question_audio_finished',now,question_id=task.question_id,
                  response_open_seconds=task.opens_at,deadline_seconds=task.deadline)

    def answer(self,value,now,page=1):
        self.tick(now,allow_announce=False)
        if value in self.used_answers:
            self.feedback='This answer is already locked for this session.'
            return 'locked'
        if value not in self.word_bank:
            self.feedback='This option is no longer available.'
            return 'unavailable'
        task=self.response_task(now)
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
        self.refresh_after_answer(value,now,page)
        self.feedback='Answer recorded.'
        return task.status

    def finish(self,now):
        if self.closed:return
        for task in self.tasks:
            if task.status!='active':continue
            task.status='missed'
            self.emit('question_miss',now,question_id=task.question_id,
                      expected_answer=task.correct_answer,reason='session_end')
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
