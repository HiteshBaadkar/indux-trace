"""Matching a name on an outside record to an employer in the graph, when the record carries no shared ID (December 18, 2026).
Used by public_events.py (Form D, federal awards, FDA recalls). An ID match is always better: SEC filings match by EIN
(sec_events.py, deepdive.py), nonprofits by EIN. Here the rule is: the whole normalised name must equal the employer's, and
the state must agree. Anything weaker is kept but marked 'needs check' with the reason, so two reviewers see it before a client.

    Names(c).find(name, state, city) -> (ein, confidence, flag) or None
      'name and state'   one employer with this name in this state, and the names differ only by legal form
      'needs check'      a one-word name (unless the city agrees too); several employers with the name in the state (the city
                         picks one, else the largest); the names differ beyond the legal form ('X Company' and 'X America');
                         or the only employer with this name is in another state
      None               no employer has this name
"""
import collections, re
from common import norm

LEGAL = r'\b(INC|INCORPORATED|LLC|L L C|LLP|LP|LTD|LIMITED|CORP|CORPORATION|CO|COMPANY|THE)\b'


def strict(x):
    """a name without its legal form only: 'Hyundai Motor Company' and 'Hyundai Motor America' stay different"""
    return ' '.join(re.sub(LEGAL, ' ', re.sub(r'[^A-Z0-9 ]', ' ', (x or '').upper())).split())


class Names:
    def __init__(self, c):
        self.by = collections.defaultdict(list)
        for ein, name, n, st, city, people in c.execute('select ein, name, norm, state, city, people from company where norm is not null and norm<>""'):
            self.by[n].append((ein, name, st or '', (city or '').upper().strip(), people or 0))

    def find(self, name, state=None, city=None):
        n = norm(name)
        L = self.by.get(n) if n else None
        if not L: return None
        st, cty, one = (state or '').upper().strip(), (city or '').upper().strip(), len(n.split()) == 1
        same = [x for x in L if st and x[2] == st]
        if same:
            here = [x for x in same if cty and x[3] == cty]
            x = here[0] if len(here) == 1 else max(same, key=lambda x: x[4])
            if len(same) > 1 and len(here) != 1: return x[0], 'needs check', 'check: more than one employer has this name in the state'
            if one and len(here) != 1: return x[0], 'needs check', 'check: one-word name matched by state only'
            if strict(name) != strict(x[1]): return x[0], 'needs check', f"check: the record names '{' '.join(str(name).split())[:80]}', the employer on file is '{x[1]}'"
            return x[0], 'name and state', ''
        if len(L) == 1 and not one:
            return L[0][0], 'needs check', f"check: name matched an employer in {L[0][2] or 'another state'}, the record says {st or 'no state'}"
        return None
