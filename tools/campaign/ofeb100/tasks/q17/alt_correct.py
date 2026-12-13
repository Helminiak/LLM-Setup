def nearest(a, b):
    q, r = divmod(a, b)
    return q + int(2*r > b or (2*r == b and q % 2 == 1))


def eligible(groups):
    voters = [v for k, v in groups if k >= 3]
    if len(groups) < 6 or sum(k for k, v in groups) < 30 or not voters:
        return False
    if nearest(100 * sum(v > 0 for v in voters), len(voters)) < 70:
        return False
    for skip in range(-1, len(groups)):
        sample = [row for i, row in enumerate(groups) if i != skip]
        scale = 1000 if skip == -1 else 100
        if nearest(scale * sum(v for k, v in sample), sum(k for k, v in sample)) <= 0:
            return False
    return True


def audit(d):
    streams = {}
    delays = []
    for item in d['trace']:
        when = item['decision_time_ns']
        streams.setdefault((item['session'], item['h']), []).append(when)
        delays.append(item['recv_time_ns'] - when)
    overlap = 0
    discarded = 0
    for stream in streams.values():
        remaining = sorted(stream)
        overlap += sum(b-a < 900*10**9 for a,b in zip(remaining, remaining[1:]))
        while remaining:
            rest = [x for x in remaining if x >= remaining[0] + 120 * 10**9]
            discarded += len(remaining) - len(rest) - 1
            remaining = rest

    corrections = []
    ranks = []
    for s in [8, 12]:
        rows = [x for x in d['tests'] if x['stop'] == s]
        pairs = sorted((max(2 * min(x['tails']), 1), x['h']) for x in rows)
        for i, (_, h) in enumerate(pairs):
            a, b = 1, 1
            for j in range(i, len(pairs)):
                num, den = len(rows) * pairs[j][0], (j + 1) * 2000
                if num * b < a * den:
                    a, b = num, den
            corrections.append([h, s, nearest(a * 10000, b)])
    for h in set(x['h'] for x in d['tests']):
        group = [x for x in d['tests'] if x['h'] == h]
        if len(group) == 2 and all(eligible(x['sessions']) for x in group):
            ranks.append((max(-x['ci'][0] for x in group), h))
    chosen = [h for _, h in sorted(ranks)[:5]]
    frozen = d['last_edit'] <= d['freeze'] < d['first_access']
    correct = d['claimed'] == chosen
    late = sum(delay > 0 for delay in delays)
    return {'overlap': overlap, 'freeze_error': int(not frozen), 'late': late, 'thinned': discarded,
            'bh': sorted(corrections), 'retained': chosen, 'selection_error': int(not correct),
            'clean': int(frozen and correct and late == 0 and discarded == 0)}
