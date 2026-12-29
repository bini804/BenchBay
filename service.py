"""Transactional equipment booking. Times are half-hour slots from 08:00."""
import re
import sqlite3
from contextlib import contextmanager
from datetime import date

GEAR = ['Laser cutter', 'PCB mill', 'Resin printer', 'CNC router', 'Test bench']
DEMO = [(0,'Atlas',1,6),(0,'Orbit',9,14),(1,'Kite',3,10),(2,'Delta',0,7),
        (2,'Atlas',10,16),(3,'Nova',6,12),(4,'Orbit',1,5),(4,'Kite',11,15),
        (0,'Ember',2,5),(3,'Delta',8,10)]


class Conflict(Exception):
    pass


@contextmanager
def transaction(path, write=False):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db
    finally:
        db.close()


def initialize(path):
    with transaction(path, True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id INTEGER PRIMARY KEY, day TEXT, gear INTEGER, team TEXT,
            start INTEGER, end INTEGER, status TEXT)""")
        db.execute('CREATE INDEX IF NOT EXISTS schedule ON jobs(day, gear, status)')
        db.execute("""CREATE TABLE IF NOT EXISTS history(
            revision INTEGER PRIMARY KEY, job INTEGER, action TEXT,
            stamp TEXT DEFAULT CURRENT_TIMESTAMP)""")


def validate(day, gear, team, start, end):
    if not isinstance(day,str) or not re.fullmatch(r'\d{4}-\d\d-\d\d', day):
        raise ValueError('Choose a date.')
    date.fromisoformat(day)
    if not isinstance(team,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _-]{0,19}',team):
        raise ValueError('Use a team code of 1–20 letters, digits, spaces, _ or -.')
    if not all(type(v) is int for v in (gear,start,end)) or not (
            0 <= gear < len(GEAR) and 0 <= start < end <= 16):
        raise ValueError('Choose a resource and a positive interval within 08:00–16:00.')


def available(db, day, gear, start, end):
    return not db.execute("""SELECT 1 FROM jobs WHERE day=? AND gear=?
        AND status='Booked' AND start < ? AND end > ?""",(day,gear,end,start)).fetchone()


def record(db, job, action):
    db.execute('INSERT INTO history(job,action) VALUES (?,?)',(job,action))


def insert(db, day, gear, team, start, end):
    validate(day,gear,team,start,end)
    if db.execute("""SELECT 1 FROM jobs WHERE day=? AND gear=? AND team=? COLLATE NOCASE
            AND start=? AND end=? AND status!='Cancelled'""",(day,gear,team,start,end)).fetchone():
        raise Conflict('This request already exists.')
    status = 'Booked' if available(db,day,gear,start,end) else 'Waiting'
    job = db.execute('INSERT INTO jobs VALUES(NULL,?,?,?,?,?,?)',
                     (day,gear,team,start,end,status)).lastrowid
    record(db,job,status)
    return status


def cancel(db, day, job):
    row = db.execute("SELECT * FROM jobs WHERE id=? AND day=? AND status!='Cancelled'",
                     (job,day)).fetchone()
    if not row:
        raise Conflict('Request is no longer active.')
    db.execute("UPDATE jobs SET status='Cancelled' WHERE id=?",(job,))
    record(db,job,'Cancelled')
    waiting = db.execute("""SELECT * FROM jobs WHERE day=? AND gear=?
                          AND status='Waiting' ORDER BY id""",(day,row['gear'])).fetchall()
    promoted = []
    for req in waiting:
        if available(db,day,req['gear'],req['start'],req['end']):
            db.execute("UPDATE jobs SET status='Booked' WHERE id=?",(req['id'],))
            record(db,req['id'],'Promoted')
            promoted.append(req['team'])
    return 'Cancelled' + ('. Promoted ' + ', '.join(promoted) if promoted else '')


def handle(path, data):
    if not isinstance(data,dict):
        raise ValueError('Expected an object.')
    day = data.get('day')
    validate(day,0,'Team',0,1)
    op = data.get('op','view')
    with transaction(path,op!='view') as db:
        message = ''
        if op=='book':
            message = insert(db,day,*(data.get(k) for k in ('gear','team','start','end')))
        elif op=='cancel' and type(data.get('id')) is int:
            message = cancel(db,day,data['id'])
        elif op=='demo':
            if db.execute('SELECT 1 FROM jobs WHERE day=?',(day,)).fetchone():
                raise Conflict('Examples require a date with no history.')
            for req in DEMO:
                insert(db,day,*req)
            message = 'Example added'
        elif op!='view':
            raise ValueError('Unknown operation.')
        jobs = [dict(r) for r in db.execute("SELECT * FROM jobs WHERE day=? AND status!='Cancelled' ORDER BY id",(day,))]
        history = [dict(r) for r in db.execute("""SELECT h.*, j.team, j.gear FROM history h
                    JOIN jobs j ON h.job=j.id WHERE j.day=? ORDER BY revision DESC""",(day,))]
        return dict(day=day,gear=GEAR,jobs=jobs,history=history,message=message)
