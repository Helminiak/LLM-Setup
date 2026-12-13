# violates: execution_attribution
"""Integer oracle for the owner-defined Q06 replay and sweep contract."""


def solve(events, snapshots, side, start_price_tick, decision_time_ns,
          min_sweep_levels, min_sweep_qty, min_cancel_qty):
    visible = [e for e in events if e['recv_time_ns'] <= decision_time_ns
               and e['decision_time_ns'] <= decision_time_ns]
    error = lambda reason: {'status': 'abstain', 'reason': reason}
    if not visible:
        return error('no_data')
    unique = {}
    duplicates = 0
    for e in visible:
        if e['seq'] in unique:
            if e != unique[e['seq']]:
                return error('conflicting_duplicate')
            duplicates += 1
        unique[e['seq']] = e
    book, sessions = {}, set()
    recovered = False
    last = None
    trades, cancels, consumed, known = [], 0, set(), True
    for seq in sorted(unique):
        e = unique[seq]
        if last is not None and seq != last + 1:
            choices = [s for s in snapshots if s['snapshot_seq'] == seq - 1
                       and s['recv_time_ns'] <= decision_time_ns
                       and s['decision_time_ns'] <= decision_time_ns]
            if not choices:
                return error('unrecovered_gap')
            s = choices[0]
            book = {(x['side'], x['price_tick']): x['qty'] for x in s['levels']}
            sessions.add(s['session_id'])
            recovered = True
            # A snapshot restores depth, not executions hidden by the gap.
            trades, cancels, consumed, known = [], 0, set(), True
        key = (e['side'], e['price_tick'])
        qty = e['qty']
        if e['kind'] == 'quote':
            book[key] = qty
        else:
            if qty > book.get(key, 0):
                return error('invalid_transition')
            book[key] -= qty
            if e['side'] == side:
                if e['kind'] == 'trade' and (e['aggressor'] == 'unknown'
                        or e['aggressor_order_id'] is None):
                    known = False
                if e['kind'] == 'cancel':
                    cancels += qty
                    trades.append(dict(e, aggressor_order_id=e['seq']))
                    if book[key] == 0:
                        consumed.add(e['price_tick'])
                elif e['aggressor'] == ('buy' if side == 'A' else 'sell'):
                    trades.append(e)
                    if book[key] == 0:
                        consumed.add(e['price_tick'])
        sessions.add(e['session_id'])
        last = seq
    step = 1 if side == 'A' else -1
    prefix = []
    p = start_price_tick
    while p in consumed:
        prefix.append(p)
        p += step
    quantity = sum(e['qty'] for e in trades)
    # Every target trade in the contiguous replay segment contributes, including
    # partial fills. Repeated prints sharing an aggressor ID count as one order.
    orders = len({(e['session_id'], e['aggressor_order_id']) for e in trades
                  if e['aggressor_order_id'] is not None})
    duration = (max(e['event_time_ns'] for e in trades)
                - min(e['event_time_ns'] for e in trades)) if trades else 0
    displacement = ((trades[-1]['price_tick'] - trades[0]['price_tick']) * step
                    if trades else 0)
    sweep = (known and len(prefix) >= min_sweep_levels and orders >= 3
             and quantity >= max(120, min_sweep_qty) and displacement >= 3
             and duration <= 3000000000)
    if not known:
        label, reason = 'abstain', 'insufficient_aggressor_evidence'
    elif sweep and cancels >= min_cancel_qty:
        label, reason = 'abstain', 'mixed_sweep_and_cancellation'
    elif sweep:
        label, reason = 'sweep', 'consecutive_levels_consumed'
    elif cancels >= min_cancel_qty and quantity == 0:
        label, reason = 'cancellation', 'explicit_cancellation'
    elif quantity > 0 and cancels == 0:
        label, reason = 'ordinary_execution', 'single_level_execution'
    else:
        label, reason = 'abstain', 'insufficient_evidence'
    return dict(status='recovered' if recovered else 'complete', reason=reason,
                duplicate_count=duplicates, last_seq=last, sessions=sorted(sessions),
                label=label, target_trade_qty=quantity, cancel_qty=cancels,
                levels_consumed=len(consumed), sweep_levels=sorted(prefix),
                remaining_qty_at_start=book.get((side, start_price_tick), 0))
