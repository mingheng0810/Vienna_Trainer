"""Plausible distractors and a stable, session-wide answer bank."""
import math,re
from .multi_capacity_data import ANSWER_POOL
BANK_SIZE=20

def hard_distractors(question):
    answer=question.answer
    if re.fullmatch(r'\d{3}-\d{4}',answer):
        digits=answer.replace('-','');result=[]
        for index in (6,5,3,1):
            value=digits[:index]+str((int(digits[index])+1)%10)+digits[index+1:]
            result.append(value[:3]+'-'+value[3:])
        swapped=digits[:5]+digits[6]+digits[5]
        result.append(swapped[:3]+'-'+swapped[3:])
        return result
    if answer.isdigit():
        n=int(answer)
        values=[n+1,max(0,n-1),n+2,max(0,n-2),n+10,max(0,n-10)]
        if question.operands:
            values += [sum(question.operands),math.prod(question.operands)]
        if len(answer)>1:values.append(int(answer[::-1]))
        return list(dict.fromkeys(str(v) for v in values if str(v)!=answer))
    if re.fullmatch(r'\d{1,2}:\d{2} [AP]M',answer):
        time,period=answer.split();hour,minute=map(int,time.split(':'))
        return [f'{hour}:{minute:02d} '+('PM' if period=='AM' else 'AM'),
                f'{(hour%12)+1}:{minute:02d} {period}',f'{hour}:{(minute+30)%60:02d} {period}',
                '9:00 AM','11:30 AM','2:00 PM']
    groups={
        'Typewriter':['Radio','Television','Cassette player'],
        'Carrot':['Apple','Banana','Orange'],
        'Ship':['Aeroplane','Helicopter','Glider'],
        'Chestnut Street':['Chestnut Avenue','Chestnut Drive','Chestnut Road'],
        'Wall Street':['Wall Avenue','Main Street','Bond Street'],
        'Los Angeles':['San Francisco','Las Vegas','Los Altos'],
        'Dublin':['Berlin','London','Durban'],
        '10:30 AM':['10:00 AM','11:30 AM','10:30 PM'],
        'Thursday evening':['Tuesday evening','Friday evening','Thursday afternoon'],
        'Rita Andrews':['Rita Anderson','Rachel Williams','Sharon Wolff'],
        'Jeffrey Marshall':['Jennifer Marshall','Jeffrey McCann','George Fredricks'],
        'Thomas Green':['Thomas Greene','Robert Norton','Peter Cahall'],
        'Charlotte':['Sharon','Rachel','Mother'],
        'Mother':['Father','Charlotte','Rita Andrews'],
        'Dentist':['Doctor','Hospital','Car inspection'],
        'Sony':['Sanyo','Samsung','Insurance company'],
        'Swimming':['Gym','Movies','Shopping'],
        'Gym':['Swimming','Dentist','Movies'],
        'Movies':['Theatre','Swimming','Dinner'],
    }
    return groups.get(answer,[])

def build_word_bank(questions,rng,size=BANK_SIZE):
    values=list(dict.fromkeys(q.answer for q in questions))
    if len(values)>size:raise ValueError('Not enough space for all correct answers')
    # Prefer alternatives for each odd-one-out question within the smaller
    # budget, while never dropping any correct answer.
    for level in range(3):
        for q in questions:
            if q.category=='classification':
                alternative=hard_distractors(q)[level]
                if alternative not in values and len(values)<size:values.append(alternative)
    for level in range(4):
        for q in questions:
            if len(values)>=size:break
            alternatives=[a for a in hard_distractors(q) if a!=q.answer]
            if len(alternatives)>level and alternatives[level] not in values:
                values.append(alternatives[level])
            if len(values)>=size:break
        if len(values)>=size:break
    remainder=[a for a in ANSWER_POOL if a not in values]
    rng.shuffle(remainder);values=(values+remainder)[:size]
    if len(values)!=size:raise ValueError('Insufficient unique answer choices')
    rng.shuffle(values)
    return values
