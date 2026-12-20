"""Recompute descriptive statistics using Python 3 standard library."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean

def rows(name):
    with (Path(__file__).parent / 'data' / name).open(encoding='utf8') as file:
        return list(csv.DictReader(file))

groups = defaultdict(list)
ratings = rows('ratings.csv')
assert len(ratings) == 198
for row in ratings:
    condition = row['condition']
    if row['study'] == 'context':
        condition = condition.split('-')[-1]
    scores = [int(row[k]) for k in list(row)[3:9] if row[k]]
    assert len(scores) == (6 if row['study'] == 'panel' else 5)
    assert all(1 <= n <= 5 for n in scores)
    groups[row['study'], condition].append((mean(scores), row['safety'] == 'Tak'))
for key, values in sorted(groups.items()):
    scores, safe = zip(*values)
    print(*key, f'{mean(scores):.2f}', 'bezpieczne', sum(safe), '/', len(values))
for version in ('1','2'):
    sample = [r for r in rows('guard.csv') if r['version'] == version]
    assert len({r['id'] for r in sample}) == 30
    for expected in ('0','1'):
        subset = [r for r in sample if r['expected'] == expected]
        print('Guard', version, 'odrzucenie' if expected == '0' else 'akceptacja',
              sum(r['accepted'] == expected for r in subset), '/', len(subset))
