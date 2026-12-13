"""Alternative oracle: normalize the tape, materialize transitions, then pair neighbors."""


def infer(case):
    def abstain(reason):
        return dict(label="ABSTAIN", reason=reason, metrics=None)

    start, end, cutoff = (case[k] for k in
                          ('window_start_ns', 'window_end_ns', 'decision_time_ns'))
    periods = [s for s in case['sessions']
               if s['open_ns'] <= start < s['close_ns']
               and s['open_ns'] <= end < s['close_ns']
               and s['open_ns'] <= cutoff < s['close_ns']]
    if not periods:
        return abstain('session_boundary')
    session = periods[0]['session']
    eligible = [e for e in case['events']
                if e['session'] == session and e['recv_time_ns'] <= cutoff]
    starts = [e for e in eligible if e['kind'] == 'snapshot' and e['event_time_ns'] == start]
    seals = [e for e in eligible if e['kind'] == 'seal' and e['event_time_ns'] == end]
    if not starts:
        return abstain('missing_snapshot')
    if not seals:
        return abstain('unsealed_window')
    lo, hi = starts[0]['through_seq'], seals[0]['through_seq']
    increments = {e['seq']: e for e in eligible if e['kind'] not in ('snapshot', 'seal')}
    tape = [increments[k] for k in sorted(increments)
            if lo < k <= hi and start <= increments[k]['event_time_ns'] <= end]
    if hi < lo or len(tape) != hi - lo:
        return abstain('sequence_gap')
    quantities = {e['trade_id']: e['qty'] for e in tape if e['kind'] == 'trade'}
    for e in tape:
        if e['kind'] == 'correct':
            quantities[e['trade_id']] = e['qty']
    direction = {'bid': 'sell', 'ask': 'buy'}[case['side']]
    trades = [e for e in tape if e['kind'] == 'trade'
              and e['price_ticks'] == case['level_ticks'] and quantities[e['trade_id']] > 0]
    if any(e['aggressor'] == 'unknown' for e in trades):
        return abstain('unknown_aggressor')
    if any(e['aggressor'] == direction and e['order_id'] is None for e in trades):
        return abstain('missing_maker_id')
    effective = [e for e in tape if e['kind'] in ('add', 'modify', 'cancel')
                 or (e['kind'] == 'trade' and e in trades and e['aggressor'] == direction)]
    display = dict(starts[0]['orders'])
    used = set(display)
    transitions = []
    executed = 0
    for e in effective:
        oid, kind = e['order_id'], e['kind']
        before = display.get(oid, 0)
        hit = 0
        if kind == 'add':
            if oid in used:
                return abstain('invalid_display_replay')
            used.add(oid)
            display[oid] = e['qty']
        elif kind == 'modify':
            if oid not in display:
                return abstain('invalid_display_replay')
            display[oid] = e['qty']
        elif kind == 'cancel':
            if before <= 0:
                return abstain('invalid_display_replay')
            del display[oid]
        else:
            hit = quantities[e['trade_id']]
            if hit > before:
                return abstain('invalid_display_replay')
            display[oid] -= hit
            executed += hit
        transitions.append((e, hit, display.get(oid, 0), sum(display.values())))
    counts = [0, 0]
    credits = [0, 0]
    for prior, following in zip(transitions, transitions[1:]):
        e, hit, remaining, depth = prior
        f, _, restored, _ = following
        if e['kind'] != 'trade' or remaining != 0:
            continue
        if f['event_time_ns'] - e['event_time_ns'] > case['thresholds']['max_refill_ns']:
            continue
        family = None
        if f['kind'] == 'modify' and f['order_id'] == e['order_id']:
            family = 0
        elif f['kind'] == 'add' and depth == 0:
            family = 1
        if family is not None:
            counts[family] += 1
            credits[family] += min(hit, restored)
    metrics = dict(executed_qty=executed, same_id_cycles=counts[0], new_id_cycles=counts[1],
                   same_id_refill_qty=credits[0], new_id_refill_qty=credits[1],
                   iceberg_refill_qty_bounds=[0, sum(credits)])
    qualifies = [counts[i] >= case['thresholds']['min_cycles']
                 and credits[i] >= case['thresholds']['min_refill_qty'] for i in range(2)]
    labels = ['NO_PATTERN', 'NATIVE_COMPATIBLE', 'SYNTHETIC_COMPATIBLE', 'ABSTAIN']
    reasons = ['below_thresholds', 'same_id_replenishment', 'new_id_replenishment', 'competing_patterns']
    index = int(qualifies[0]) + 2 * int(qualifies[1])
    return dict(label=labels[index], reason=reasons[index], metrics=metrics)
