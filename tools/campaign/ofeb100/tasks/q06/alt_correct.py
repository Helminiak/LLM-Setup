"""Alternative: first isolate the recovered segment, then reduce book/evidence."""


def solve(events, snapshots, side, start_price_tick, decision_time_ns,
          min_sweep_levels, min_sweep_qty, min_cancel_qty):
    def fail(reason):
        return dict(status='abstain', reason=reason)
    records = {}
    duplicate_count = 0
    for event in events:
        if max(event['recv_time_ns'], event['decision_time_ns']) > decision_time_ns:
            continue
        n = event['seq']
        if n in records:
            if records[n] != event:
                return fail('conflicting_duplicate')
            duplicate_count += 1
        records[n] = event
    if not records:
        return fail('no_data')
    depth, sessions, completions = {}, set(), set()
    evidence = []
    removed = 0
    uncertain = False
    previous = None
    recovered = False
    for n, event in sorted(records.items()):
        if previous is not None and n - previous != 1:
            snapshot = next((x for x in snapshots if x['snapshot_seq'] == n - 1
                             and max(x['recv_time_ns'], x['decision_time_ns']) <= decision_time_ns), None)
            if snapshot is None:
                return fail('unrecovered_gap')
            depth.clear()
            depth.update(((x['side'], x['price_tick']), x['qty']) for x in snapshot['levels'])
            sessions.add(snapshot['session_id'])
            evidence.clear()
            completions.clear()
            removed, uncertain, recovered = 0, False, True
        sessions.add(event['session_id'])
        k = (event['side'], event['price_tick'])
        action, size = event['kind'], event['qty']
        available = depth.get(k, 0)
        if action == 'quote':
            depth[k] = size
        else:
            if size > available:
                return fail('invalid_transition')
            depth[k] = available - size
            if k[0] == side:
                if action == 'cancel':
                    removed += size
                else:
                    uncertain |= (event['aggressor'] == 'unknown' or event['aggressor_order_id'] is None)
                    if event['aggressor'] == {'A': 'buy', 'B': 'sell'}[side]:
                        evidence.append(event)
                        if size == available:
                            completions.add(k[1])
        previous = n
    direction = {'A': 1, 'B': -1}[side]
    contiguous = []
    for offset in range(len(completions)):
        tick = start_price_tick + offset * direction
        if tick not in completions:
            break
        contiguous.append(tick)
    total = sum(t['qty'] for t in evidence)
    count = len({(t['session_id'], t['aggressor_order_id']) for t in evidence if t['aggressor_order_id'] is not None})
    times = [t['event_time_ns'] for t in evidence]
    span = max(times) - min(times) if times else 0
    move = direction * (evidence[-1]['price_tick'] - evidence[0]['price_tick']) if evidence else 0
    qualified = all((not uncertain, len(contiguous) >= min_sweep_levels,
                     count >= 3, total >= 120, total >= min_sweep_qty,
                     move >= 3, span <= 3000000000))
    choices = [
        (uncertain, 'abstain', 'insufficient_aggressor_evidence'),
        (qualified and removed >= min_cancel_qty, 'abstain', 'mixed_sweep_and_cancellation'),
        (qualified, 'sweep', 'consecutive_levels_consumed'),
        (removed >= min_cancel_qty and total == 0, 'cancellation', 'explicit_cancellation'),
        (total > 0 and removed == 0, 'ordinary_execution', 'single_level_execution'),
        (True, 'abstain', 'insufficient_evidence')]
    _, label, reason = next(row for row in choices if row[0])
    return {'status': 'recovered' if recovered else 'complete', 'label': label,
            'reason': reason, 'duplicate_count': duplicate_count, 'last_seq': previous,
            'sessions': sorted(sessions), 'target_trade_qty': total, 'cancel_qty': removed,
            'levels_consumed': len(completions), 'sweep_levels': sorted(contiguous),
            'remaining_qty_at_start': depth.get((side, start_price_tick), 0)}
