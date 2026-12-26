from .models import Ball
from .scoring import summarise
from .simulator import FIELDS, message

def balls_since(match_id, since):
    """Every ball after `since`, each with the score as it stood at that ball."""
    new = list(Ball.objects.filter(match_id=match_id, seq__gt=since).order_by("seq"))
    if not new:
        return []
    history = {}
    out = []
    for b in Ball.objects.filter(match_id=match_id, cycle__gte=new[0].cycle).order_by("seq"):
        so_far = history.setdefault((b.cycle, b.innings), [])
        so_far.append({f: getattr(b, f) for f in FIELDS})
        if b.seq > since:
            first = history.get((b.cycle, 1))
            target = summarise(first)["runs"] + 1 if b.innings == 2 and first else None
            out.append(message(b, so_far, target))
    return out
