"""Reference tables transcribed from the user's supplied training examples."""
from dataclasses import dataclass,replace

CONTACTS = (
    ('Andrews, Rita','909 Bond Street','London','168-0430','Bond Street'),
    ('Cahall, Peter','101 Wall Street','New York','232-4024','Wall Street'),
    ('Di Pietro, Paul','525 Champs Elysés','Paris','319-2837','Champs Elysés'),
    ('Fredricks, George','800 Rodeo Drive','Los Angeles','434-5467','Rodeo Drive'),
    ('Green, Thomas','212 Chestnut Street','Philadelphia','554-9601','Chestnut Street'),
    ('Marshall, Jeffrey','757 Hirohito Avenue','Tokyo','319-2318','Hirohito Avenue'),
    ('McCann, Janet','550 Confucius Way','Beijing','798-7654','Confucius Way'),
    ('Moore, Paula','305 Main Street','Boston','988-7658','Main Street'),
    ('Newman, Karen','727 Grandview Way','Sydney','833-4852','Grandview Way'),
    ('Norton, Robert','105 Red Square','Moscow','692-8173','Red Square'),
    ('Olinger, Jennifer','23 Bismarck Street','Berlin','231-2435','Bismarck Street'),
    ('Patrick, Bernice','560 Lincoln Avenue','Washington DC','988-3548','Lincoln Avenue'),
    ('Smith, John','202 Spring Street','Dublin','437-2866','Spring Street'),
    ('Stone, William','633 Lake Shore Drive','Chicago','532-4024','Lake Shore Drive'),
    ('Williams, Rachel','488 Elizabeth Way','Toronto','692-1990','Elizabeth Way'),
    ('Wolff, Sharon','211 Hillside Drive','San Francisco','745-4632','Hillside Drive'),
)
CALENDAR = (
    ('Monday',('10:30 — Call Norbert.','Call Charlotte.','Go to the movies.')),
    ('Tuesday',('10:00 — Meeting with Rita Andrews.','Call Mother and confirm for the evening.\nPostpone the appointment with Kurt.','Dinner with Mother.')),
    ('Wednesday',('9:00 — Dentist\n11:30 — Call Jeffrey Marshall.','1:00 — Visit the Sony plant.','Work out at the gym.')),
    ('Thursday',('Call the insurance company.\n11:00 — Meeting with Thomas Green.','Do comparison shopping for a PC.\nCall Mother.','')),
    ('Friday',('Work on suggestions from Rita Andrews.\nMake an appointment for car inspection.','2:00 — Meeting with Rachel Williams.\nPlan for next week.','Go swimming.')),
)

@dataclass(frozen=True)
class Question:
    id: str
    category: str
    prompt: str
    answer: str
    source: str
    operands: tuple = ()
    reference_number: int|None = None
    timed_required: bool = False
    spoken_prompt: str|None = None

def full_name(contact):
    last,first=contact[0].split(', ')
    return f'{first} {last}'

def make_bank():
    questions=[]
    def add(category,prompt,answer,source,operands=()):
        questions.append(Question(f'q{len(questions)+1:02d}',category,prompt,str(answer),source,tuple(operands)))
    for contact in CONTACTS:
        add('telephone',f"What is {full_name(contact)}'s telephone number?",contact[3],f'Telephone book: {contact[0]} / Phone')
    for index,field,question in (
        (4,4,'Which street does Thomas Green live on?'),
        (3,2,'Which city does George Fredricks live in?'),
        (1,4,'Which street does Peter Cahall live on?'),
        (12,2,'Which city does John Smith live in?'),
    ):
        add('telephone',question,CONTACTS[index][field],f'Telephone book: {CONTACTS[index][0]}')
    for prompt,answer,source in (
        ('What time do you have to call Norbert on Monday?','10:30 AM','Monday AM'),
        ('Whom do you have to call on Monday afternoon?','Charlotte','Monday PM'),
        ('What are you going to do on Monday evening?','Movies','Monday Evening'),
        ('Whom will you meet on Tuesday morning?','Rita Andrews','Tuesday AM'),
        ('What time is your meeting with Rita Andrews on Tuesday?','10:00 AM','Tuesday AM'),
        ('With whom are you having dinner on Tuesday evening?','Mother','Tuesday Evening'),
        ("Where do you have to be on Wednesday at nine o'clock?",'Dentist','Wednesday AM'),
        ('Whom do you have to call on Wednesday at eleven thirty?','Jeffrey Marshall','Wednesday AM'),
        ('Which plant are you visiting on Wednesday afternoon?','Sony','Wednesday PM'),
        ('Where will you work out on Wednesday evening?','Gym','Wednesday Evening'),
        ("Whom will you meet on Thursday at eleven o'clock?",'Thomas Green','Thursday AM'),
        ('When do you have a free evening?','Thursday evening','Thursday Evening'),
        ('What time will you meet Rachel Williams on Friday?','2:00 PM','Friday PM'),
        ('What are you going to do on Friday evening?','Swimming','Friday Evening'),
    ):
        add('calendar',prompt,answer,'Calendar: '+source)
    for prompt,answer,expression,operands in (
        ('What is three multiplied by six?',18,'3 × 6',(3,6)),
        ('What is six multiplied by seven, then divided by two?',21,'(6 × 7) ÷ 2',(6,7,2)),
        ('What is four multiplied by two?',8,'4 × 2',(4,2)),
        ('What is nine hundred plus three hundred plus twenty?',1220,'900 + 300 + 20',(900,300,20)),
        ('What is nine hundred plus three hundred plus thirty?',1230,'900 + 300 + 30',(900,300,30)),
        ('What is one hundred twenty minus forty plus fifteen?',95,'120 − 40 + 15',(120,40,15)),
        ('What is eighty plus forty, with the result divided by three?',40,'(80 + 40) ÷ 3',(80,40,3)),
        ('What is fifteen multiplied by four?',60,'15 × 4',(15,4)),
        ('What is one hundred forty-four divided by twelve?',12,'144 ÷ 12',(144,12)),
        ('What is two hundred plus fifty minus thirty?',220,'200 + 50 − 30',(200,50,30)),
    ):
        add('arithmetic',prompt,answer,expression,operands)
    for prompt,answer,source in (
        ('Continue the sequence: two, four, six, eight.',10,'2, 4, 6, 8 → +2'),
        ('Continue the sequence: three, six, nine, twelve.',15,'3, 6, 9, 12 → +3'),
        ('Continue the sequence: five, ten, fifteen, twenty.',25,'5, 10, 15, 20 → +5'),
    ):
        add('sequence',prompt,answer,source)
    for prompt,answer,source in (
        ('Radio, television, cassette player, typewriter. Which one is different from the others?','Typewriter','The other three are audio or audiovisual playback devices.'),
        ('Apple, banana, orange, carrot. Which one is different from the others?','Carrot','The other three are fruits in everyday food classification.'),
        ('Aeroplane, helicopter, glider, ship. Which one is different from the others?','Ship','The other three are aircraft.'),
    ):
        add('classification',prompt,answer,source)
    assert len(questions)==50
    return tuple(questions)

# Preserve the supplied 16-question sheet, including its original wording.
# Its three clock conditions receive a new clock time in each session.
REFERENCE_SPECS=(
    ('q35','What is 3x6?','What is three times six?',False),
    ('q10',"What is Robert Norton's telephone number?",None,False),
    ('q36','Enter the result of (6x7)/2.','Enter the result of six times seven divided by two.',True),
    ('q27',"Where do you have to be on Wednesday at 9 o’clock?","Where do you have to be on Wednesday at nine o'clock?",False),
    ('q37','Enter the result of 4x2.','Enter the result of four times two.',True),
    ('q17','Which street does Thomas Green live at?',None,False),
    ('q18','Which city does George Fredricks live in?',None,False),
    ('q11',"What is Jennifer Olinger's phone number?",None,False),
    ('q09',"What is Karen Newman's phone number?",None,False),
    ('q39','900+300+30=?','Nine hundred plus three hundred plus thirty equals what?',False),
    ('q21','What time do you have to call Norbert?',None,False),
    ('q33','What time will you have your meeting with Rachael Williams on Friday?',None,False),
    ('q45','Continue the sequence of 2 4 6 8.','Continue the sequence of two, four, six, eight.',True),
    ('q32','When will you have free?',None,False),
    ('q34','What are you going to do on Friday evening?',None,False),
    ('q48','Radio, Television, Cassette player, Typewriter, which one is different from the others?',None,False),
)
_reference={qid:(i,prompt,spoken,timed) for i,(qid,prompt,spoken,timed) in enumerate(REFERENCE_SPECS,1)}
QUESTION_BANK=tuple(replace(q,reference_number=_reference[q.id][0],prompt=_reference[q.id][1],
                            spoken_prompt=_reference[q.id][2],timed_required=_reference[q.id][3])
                    if q.id in _reference else q for q in make_bank())
REFERENCE_QUESTIONS=tuple(next(q for q in QUESTION_BANK if q.id==spec[0]) for spec in REFERENCE_SPECS)
ANSWER_POOL=tuple(dict.fromkeys(q.answer for q in QUESTION_BANK))
