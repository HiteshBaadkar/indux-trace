"""Support messages between a client's team and the Indux team (December 17, 2026). Stored in the client state DB
(table message, tracer/private/state.db), never sent anywhere: the client writes in its dashboard's Help tab, the team
answers in the console's Support page, and each side sees the other's messages the next time it looks.

A message: client (slug), kind (KINDS), the account it is about (ein and name, for 'account'), body (plain text, up to
BODY_MAX characters), from_team (0 the client, 1 the Indux team), by (the person's name or email; the client always sees a
team message as from "Indux Studio", never a person), at (UTC), seen (when the other side first saw it).
Every value is plain text: the pages escape it when they draw it.
"""
import datetime
from common import state

KINDS = {'question': 'A question', 'account': 'An account looks wrong', 'login': 'Add a colleague',
         'change': 'Change what we watch', 'billing': 'Plan or billing'}
BODY_MAX = 2000
RATE = 20                  # messages a client can send in an hour (a stuck script, or someone pasting in a loop)
TEAM_NAME = 'Indux Studio'


def utc_now(): return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _row(r, for_client):
    d = dict(zip(('id', 'kind', 'ein', 'account', 'body', 'from_team', 'by', 'at', 'seen'), r))
    d['from_team'] = bool(d['from_team'])
    if for_client and d['from_team']: d['by'] = TEAM_NAME
    return d


def thread(client, for_client=True, limit=300):
    """the client's messages, oldest first (the newest `limit`)"""
    S = state()
    try:
        rows = S.execute('SELECT id, kind, ein, account, body, from_team, by, at, seen FROM message WHERE client=? '
                         'ORDER BY id DESC LIMIT ?', (client, limit)).fetchall()
    finally: S.close()
    return [_row(r, for_client) for r in reversed(rows)]


def unread(client, side):
    """messages from the other side not yet seen: side 'client' counts the team's, side 'team' the client's"""
    S = state()
    try:
        return S.execute('SELECT count(*) FROM message WHERE client=? AND from_team=? AND seen IS NULL',
                         (client, 1 if side == 'client' else 0)).fetchone()[0]
    finally: S.close()


def mark_seen(client, side):
    """side 'client': the client has seen the team's messages; side 'team': the team has seen the client's"""
    S = state()
    try:
        with S:
            n = S.execute('UPDATE message SET seen=? WHERE client=? AND from_team=? AND seen IS NULL',
                          (utc_now(), client, 1 if side == 'client' else 0)).rowcount
    finally: S.close()
    return n


def recent(client, seconds=3600):
    """messages the client sent in the last `seconds`"""
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=seconds)).strftime('%Y-%m-%dT%H:%M:%SZ')
    S = state()
    try: return S.execute('SELECT count(*) FROM message WHERE client=? AND from_team=0 AND at>=?', (client, since)).fetchone()[0]
    finally: S.close()


def add(client, kind, body, by, from_team, ein=None, account=None):
    """store one message; returns it as the sender sees it"""
    S = state()
    try:
        with S:
            cur = S.execute('INSERT INTO message(client, kind, ein, account, body, from_team, by, at) VALUES (?,?,?,?,?,?,?,?)',
                            (client, kind, ein, account, body, int(bool(from_team)), by, utc_now()))
            r = S.execute('SELECT id, kind, ein, account, body, from_team, by, at, seen FROM message WHERE id=?', (cur.lastrowid,)).fetchone()
    finally: S.close()
    return _row(r, for_client=not from_team)


def inbox():
    """one row per client that has messages: the latest message, how many, and how many from the client the team hasn't
    seen; newest first"""
    S = state()
    try:
        rows = S.execute('''SELECT client, count(*), sum(from_team=0 AND seen IS NULL), max(id) FROM message GROUP BY client
                            ORDER BY max(id) DESC''').fetchall()
        out = []
        for client, n, unseen, last in rows:
            body, at, from_team, kind = S.execute('SELECT body, at, from_team, kind FROM message WHERE id=?', (last,)).fetchone()
            out.append(dict(client=client, count=n, unread=unseen or 0, last=dict(body=body[:160], at=at, from_team=bool(from_team), kind=kind)))
    finally: S.close()
    return out
