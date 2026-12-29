"""Capacity-aware, dependency-aware local calendar proposal engine."""
from datetime import datetime, time, timedelta
from graphlib import TopologicalSorter, CycleError
import re


def allocate(tasks, busy, now, budget, config=None):
    """Return proposals and reasons. No external calendar writes."""
    config = config or {}
    if not 0 <= budget <= 1440:
        raise ValueError('Daily focus budget must be 0–1440 minutes')
    opening = time.fromisoformat(config.get('start', '09:00'))
    closing = time.fromisoformat(config.get('end', '17:00'))
    if closing <= opening:
        raise ValueError('Work window must end after it starts')
    by_name = {t['text']: t for t in tasks}
    dependencies = config.get('dependencies', {})
    graph = {name: set(dependencies.get(name, [])) for name in by_name}
    unknown = set().union(*graph.values()) - by_name.keys() if graph else set()
    if unknown:
        raise ValueError('Unknown task dependencies: ' + ', '.join(sorted(unknown)))
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError as error:
        raise ValueError('Task dependency cycle') from error
    reservations = list(busy)
    used, placed, rejected = {}, {}, {}
    pending = set(by_name)
    while pending:
        ready = [n for n in pending if graph[n] <= (placed.keys() | rejected.keys())]
        def rank(n):
            match = re.search(r'\b20\d\d-\d\d-\d\d\b', n)
            return by_name[n]['priority'], match[0] if match else '9999', n
        for name in sorted(ready, key=rank):
            pending.remove(name)
            task = by_name[name]
            if any(d in rejected for d in graph[name]):
                rejected[name] = 'Dependency could not be scheduled'
                continue
            if task['group'] == 'Someday':
                rejected[name] = 'Someday list'
                continue
            minutes = task['minutes']
            if minutes <= 0:
                raise ValueError('Task duration must be positive')
            earliest = max([now, *[placed[d][1] for d in graph[name]]])
            duration = timedelta(minutes=minutes)
            for offset in range(7):
                day = now.date() + timedelta(days=offset)
                if day.weekday() >= 5 or used.get(day, 0) + minutes > budget:
                    continue
                start = max(datetime.combine(day, opening, now.tzinfo), earliest)
                stop = datetime.combine(day, closing, now.tzinfo)
                while start + duration <= stop:
                    end = start + duration
                    conflicts = [(a,b) for a,b in reservations if start < b and a < end]
                    if not conflicts:
                        placed[name] = start, end
                        reservations.append((start,end))
                        used[day] = used.get(day,0) + minutes
                        break
                    start = max(b for _,b in conflicts)
                if name in placed:
                    break
            if name not in placed:
                rejected[name] = 'No feasible slot within seven days'
    return placed, rejected
