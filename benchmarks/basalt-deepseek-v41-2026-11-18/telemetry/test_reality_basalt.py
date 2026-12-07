"""Unit tests for the BASALT adapter in llama-swap-reality. No network, no GPU, no service access."""
import importlib.util, json, sys, time, unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location("lr", str(Path(__file__).with_name("llama-swap-reality.py")))
lr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lr)

BASALT_ARGS = ["/usr/bin/python3", "-m", "serve.server", "--engine-bin",
               "/home/joe/models/basalt/engine/basalt-v0.4.1-linux-x64/bin/basalt",
               "--config", "/home/joe/models/basalt/config/basalt_config.json", "--port", "10100", "--host", "127.0.0.1"]


class Detection(unittest.TestCase):
    def test_basalt_server_recognised(self):
        with mock.patch.object(lr, "_cmdline", return_value=BASALT_ARGS), mock.patch.object(lr, "_comm", return_value="python3"):
            self.assertTrue(lr.is_basalt_server(1))
            self.assertTrue(lr.is_model_server(1))

    def test_unrelated_python_not_a_model(self):
        args = ["/usr/bin/python3", "-m", "http.server", "8000"]
        with mock.patch.object(lr, "_cmdline", return_value=args), mock.patch.object(lr, "_comm", return_value="python3"):
            self.assertFalse(lr.is_basalt_server(2))
            self.assertFalse(lr.is_model_server(2))

    def test_llama_server_still_recognised(self):
        with mock.patch.object(lr, "_cmdline", return_value=["llama-server", "-m", "x.gguf"]), mock.patch.object(lr, "_comm", return_value="llama-server"):
            self.assertTrue(lr.is_model_server(3))
            self.assertFalse(lr.is_basalt_server(3))

    def test_unrelated_cuda_process_not_a_model(self):
        with mock.patch.object(lr, "_cmdline", return_value=["/usr/bin/some-cuda-tool"]), mock.patch.object(lr, "_comm", return_value="some-cuda-tool"):
            self.assertFalse(lr.is_model_server(4))


class GpuAttribution(unittest.TestCase):
    def test_descendants_summed_once_and_unrelated_ignored(self):
        parents = {600: [300], 601: [300], 900: []}          # 600 and 601 are engine children of server 300
        gpu = {600: {0: 1000}, 601: {1: 2000}, 900: {0: 5000}}
        with mock.patch.object(lr, "ancestors", side_effect=lambda p: parents[p]):
            out = lr.attribute_gpu({300}, gpu)
        self.assertEqual(out, {300: {0: 1000, 1: 2000}})     # 5000 from the unrelated CUDA process is not counted

    def test_server_own_gpu_pid_is_not_double_counted(self):
        with mock.patch.object(lr, "ancestors", return_value=[]):
            out = lr.attribute_gpu({300}, {300: {0: 17380, 1: 16906}})
        self.assertEqual(out, {300: {0: 17380, 1: 16906}})


class SlotStep(unittest.TestCase):
    def test_counts_only_while_decoding(self):
        t = 100.0
        prev = None
        rows = [({"state": "prefill", "generated": 0}, t),
                ({"state": "decoding", "generated": 5}, t + 1),
                ({"state": "decoding", "generated": 12}, t + 2),
                ({"state": "idle", "generated": 12}, t + 3)]
        total = 0
        for row, now in rows:
            dn, dt, prev = lr.basalt_slot_step(prev, row, now)
            total += dn
        self.assertEqual(total, 7)        # 5 on the first decoding sample is not counted (no previous point); then 12-5 = 7

    def test_counter_reset_starts_new_request(self):
        dn, dt, nxt = lr.basalt_slot_step(("basalt", 200, 10.0), {"state": "decoding", "generated": 3}, 11.0)
        self.assertEqual(dn, 3)
        self.assertEqual(nxt, ("basalt", 3, 11.0))

    def test_idle_clears_state(self):
        dn, dt, nxt = lr.basalt_slot_step(("basalt", 9, 10.0), {"state": "idle", "generated": 9}, 11.0)
        self.assertEqual((dn, nxt), (0, None))


class Payload(unittest.TestCase):
    def test_missing_metrics_are_none_and_zero_is_zero(self):
        self.assertIsNone(lr.summ([])["now"])
        now = time.time()
        zeros = [(now - 2, 0.0, 0.0, 0.0), (now - 1, 0.0, 0.0, 0.0)]
        self.assertEqual(lr.summ(zeros)["now"], 0.0)

    def test_last_completed_request_exposed_when_present(self):
        now = time.time()
        pts = [(now - 1, 31.0, 31.0, 1.0)]
        with lr.LOCK:
            lr.SAMPLES.clear(); lr.SAMPLES["basalt-deepseek-v41"] = __import__("collections").deque(pts)
        lr.LAST.clear(); lr.LAST["basalt-deepseek-v41"] = {"predicted_per_second": 31.1, "prompt_per_second": 26.1, "at": now}
        out = lr.tps_payload(120)
        self.assertEqual(out["stats"]["basalt-deepseek-v41"]["last"]["predicted_per_second"], 31.1)
        self.assertNotIn("basalt-deepseek-v41", [k for k in out["stats"] if k == "absent"])


class SamplingFreshness(unittest.TestCase):
    def setUp(self):
        lr.ACC.clear(); lr.SLOT_STATE.clear(); lr.SAMPLES.clear(); lr.LAST.clear(); lr.LAST_T.clear(); lr.PORT_OWNER.clear()

    def test_failed_read_does_not_create_zero_or_reuse_slot_counter(self):
        server = {"alias": "model", "port": 10100, "basalt": False}
        lr.ACC["model"] = [time.time() - 2, 0.0, 0.0]
        lr.SLOT_STATE[(10100, 0)] = ("basalt", 17, time.time() - 1)
        with mock.patch.object(lr, "get_slots", return_value=None):
            lr.sample_once([server])
        self.assertNotIn("model", lr.ACC)
        self.assertNotIn((10100, 0), lr.SLOT_STATE)
        self.assertNotIn("model", lr.SAMPLES)

    def test_removed_server_expires_accumulator(self):
        lr.ACC["removed"] = [time.time() - 2, 0.0, 0.0]
        lr.sample_once([])
        self.assertNotIn("removed", lr.ACC)
        self.assertNotIn("removed", lr.SAMPLES)

    def test_observed_idle_is_zero_but_stale_is_unavailable(self):
        server = {"alias": "idle", "port": 10100, "basalt": False}
        lr.ACC["idle"] = [time.time() - 2, 0.0, 0.0]
        with mock.patch.object(lr, "get_slots", return_value=[]):
            lr.sample_once([server])
        self.assertEqual(lr.tps_payload(30)["stats"]["idle"]["now"], 0.0)
        lr.SAMPLES["idle"].append((time.time() - 3, 0.0, 0.0, 0.0))
        lr.SAMPLES["idle"].popleft()
        self.assertIsNone(lr.tps_payload(30)["stats"]["idle"]["now"])

    def test_removed_port_resets_counters_before_replacement(self):
        old = {"alias": "old", "port": 10100, "pid": 21, "basalt": False}
        new = {"alias": "new", "port": 10100, "pid": 22, "basalt": True}
        with mock.patch.object(lr, "get_slots", return_value=[{"id": 0, "state": "decoding", "generated": 100}]):
            lr.sample_once([old])
        self.assertIn((10100, 0), lr.SLOT_STATE)
        lr.sample_once([])
        self.assertNotIn((10100, 0), lr.SLOT_STATE)
        with mock.patch.object(lr, "get_slots", return_value=[{"id": 0, "state": "decoding", "generated": 3}]), mock.patch.object(lr, "basalt_last", return_value=None):
            lr.sample_once([new])
        self.assertEqual(lr.ACC["new"][1], 0.0)
        self.assertNotIn("old", lr.ACC)

    def test_same_port_new_process_resets_counters(self):
        lr.PORT_OWNER[10100] = (21, "same")
        lr.SLOT_STATE[(10100, 0)] = ("basalt", 100, time.time() - 1)
        server = {"alias": "same", "port": 10100, "pid": 22, "basalt": False}
        with mock.patch.object(lr, "get_slots", return_value=[{"id": 0, "state": "decoding", "generated": 3}]):
            lr.sample_once([server])
        self.assertEqual(lr.ACC["same"][1], 0.0)

    def test_mixed_fresh_stale_total_excludes_stale_now(self):
        from collections import deque
        now = time.time()
        lr.SAMPLES["stale"] = deque([(now - 3, 30.0, 30.0, 1.0)])
        lr.SAMPLES["fresh"] = deque([(now - 0.5, 5.0, 5.0, 1.0)])
        out = lr.tps_payload(30)
        self.assertIsNone(out["stats"]["stale"]["now"])
        self.assertEqual(out["stats"]["fresh"]["now"], 5.0)
        self.assertEqual(out["stats"]["__total__"]["now"], 5.0)
        self.assertEqual(out["stats"]["__total__"]["tokens"], 35)

    def test_http_errors_and_invalid_schema_are_unavailable(self):
        server = {"alias": "model", "port": 10100, "basalt": False}
        class Response:
            def __init__(self, status, body): self.status, self.body = status, body
            def read(self): return self.body
        class Conn:
            def __init__(self, *args, **kwargs): pass
            def request(self, method, path): self.method = method
            def getresponse(self): return response
            def close(self): pass
        cases = [(503, b'{"error":"loading"}', None), (503, b'[]', None),
                 (200, b'{"error":"disabled"}', None), (200, b'invalid', None), (200, b'[]', [])]
        with mock.patch.object(lr.http.client, "HTTPConnection", Conn):
            for code, body, expected in cases:
                response = Response(code, body)
                with self.subTest(code=code, body=body):
                    self.assertEqual(lr.get_slots(10100), expected)
                    lr.ACC["model"] = [time.time() - 2, 0.0, 0.0]
                    lr.SLOT_STATE[(10100, 0)] = ("basalt", 100, time.time() - 1)
                    lr.SAMPLES.clear()
                    lr.sample_once([server])
                    if expected is None:
                        self.assertNotIn("model", lr.SAMPLES)
                        self.assertNotIn((10100, 0), lr.SLOT_STATE)
                    else:
                        self.assertEqual(lr.tps_payload(30)["stats"]["model"]["now"], 0.0)

    def test_all_stale_total_has_no_current_rate(self):
        from collections import deque
        lr.SAMPLES["stale"] = deque([(time.time() - 3, 30.0, 30.0, 1.0)])
        out = lr.tps_payload(30)
        self.assertIsNone(out["stats"]["stale"]["now"])
        self.assertIsNone(out["stats"]["__total__"]["now"])

    def test_process_replacement_clears_last_request(self):
        lr.PORT_OWNER[10100] = (21, "same")
        lr.LAST["same"] = {"predicted_per_second": 40.9}
        server = {"alias": "same", "port": 10100, "pid": 22, "basalt": False}
        with mock.patch.object(lr, "get_slots", return_value=[]):
            lr.sample_once([server])
        self.assertNotIn("same", lr.LAST)

class Ownership(unittest.TestCase):
    def test_direct_wrapped_and_unrelated_parentage(self):
        with mock.patch.object(lr, "ancestors", side_effect=lambda pid: {21: [10], 22: [11, 10], 23: [12, 1]}[pid]):
            self.assertTrue(lr.managed_ancestor(21, 10))
            self.assertTrue(lr.managed_ancestor(22, 10))
            self.assertFalse(lr.managed_ancestor(23, 10))
            self.assertFalse(lr.managed_ancestor(22, None))

class SwapMap(unittest.TestCase):
    def test_port_to_model_mapping(self):
        body = json.dumps({"running": [{"model": "basalt-deepseek-v41", "proxy": "http://127.0.0.1:10100", "state": "ready"}]}).encode()

        class FakeResp:
            def read(self): return body

        class FakeConn:
            def __init__(self, *a, **k): pass
            def request(self, *a, **k): pass
            def getresponse(self): return FakeResp()
            def close(self): pass

        with mock.patch.object(lr.http.client, "HTTPConnection", FakeConn):
            m = lr.swap_running_ports()
        self.assertEqual(m[10100]["model"], "basalt-deepseek-v41")


# ---------------------------------------------------------------------------------------------
# Fleet monitor (from PR #34 067f6d0), re-executed against the reconciled module. Offline only.
# ---------------------------------------------------------------------------------------------
m = lr
_mspec = importlib.util.spec_from_file_location("mini_probe", str(Path(__file__).with_name("mini-runtime-probe.py")))
mini = importlib.util.module_from_spec(_mspec)
_mspec.loader.exec_module(mini)
patch = mock.patch


def slot(count=4, task=7, busy=True):
    return {'id': 0, 'is_processing': busy, 'id_task': task,
            'next_token': [{'n_decoded': count}]}


class FleetAcceptance(unittest.TestCase):
    def setUp(self):
        m.SNAPSHOTS.clear()
        mini.ALLOCATION.clear()

    def test_idle_retained_task_counters_never_produce_activity(self):
        self.assertEqual(m.phases([slot(999, busy=False)], {0: (7, 1, 9)}, 10),
                         ('idle', None, {}))

    def test_first_generation_sample_has_no_invented_rate(self):
        state, rate, _ = m.phases([slot()], {}, 10)
        self.assertEqual(state, 'generating')
        self.assertIsNone(rate)

    def test_same_task_positive_delta_is_measured(self):
        self.assertEqual(m.phases([slot(14)], {0: (7, 4, 9)}, 10)[1], 10.0)

    def test_reset_task_unchanged_and_stale_counters_do_not_measure(self):
        for current, prior in [(slot(14, task=8), (7, 4, 9)),
                               (slot(2), (7, 4, 9)),
                               (slot(4), (7, 4, 9)),
                               (slot(14), (7, 4, 1))]:
            with self.subTest(current=current, prior=prior):
                self.assertIsNone(m.phases([current], {0: prior}, 10)[1])

    def test_zero_generated_is_prefill_and_bool_is_not_counter(self):
        self.assertEqual(m.phases([slot(0)], {}, 10)[0], 'prefill')
        self.assertEqual(m.phases([slot(True)], {}, 10)[0], 'unavailable')

    def test_missing_and_invalid_slots_fail_closed(self):
        for data in [None, [], {}, [None]]:
            with self.subTest(data=data):
                self.assertEqual(m.phases(data, {}, 10), ('unavailable', None, {}))

    def test_stale_host_suppresses_models_gpus_and_active(self):
        m.SNAPSHOTS['mac-air'] = {'at': 1, 'health': 'online',
            'models': [{'model': 'x', 'allocation': 'GPU', 'rate': 12}],
            'gpus': [{'index': 0}], 'counters': {}}
        with patch.object(m.time, 'monotonic', return_value=20):
            payload = m.fleet_payload()
        host = next(h for h in payload['hosts'] if h['key'] == 'mac-air')
        self.assertEqual((host['health'], host['models'], host['gpus']), ('unavailable', [], []))
        self.assertEqual(payload['active'], [])

    def test_direct_backend_rejects_proxy_credentials_remote_and_upstream(self):
        for url in ['http://evil.test:9000', 'http://127.0.0.1:8080',
                    'http://user:pass@127.0.0.1:9000', 'http://127.0.0.1:9000/path',
                    'http://127.0.0.1:9000?x=1', 'https://127.0.0.1:9000']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                m.loopback_backend(url)
        self.assertEqual(m.loopback_backend('http://localhost:9000'), 'http://127.0.0.1:9000')

    def test_network_helper_rejects_mutation_paths_before_connecting(self):
        with patch.object(m.http.client, 'HTTPConnection', side_effect=AssertionError('network forbidden')):
            with self.assertRaises(ValueError):
                m.request_json('http://127.0.0.1:9999', '/v1/chat/completions')

    def test_retired_models_cannot_appear_active(self):
        row = {'model': m.RETIRED[0], 'id': 'x', 'allocation': 'GPU', 'state': None,
               'slots': [slot()]}
        m.publish('5090fe', ('online', [row], []))
        self.assertEqual(m.SNAPSHOTS['5090fe']['models'], [])

    def test_mini_reduces_prompt_and_generation_text(self):
        def read(port, path, bearer):
            if path == '/running':
                return {'running': [{'model': 'x', 'state': 'ready', 'proxy': 'http://127.0.0.1:9000'}]}
            return [dict(slot(), prompt='PRIVATE', generated='PRIVATE', params={'secret': 'PRIVATE'})]
        with patch.object(mini.Path, 'read_text', return_value='{"model_key":"DUMMY"}'), \
             patch.object(mini, 'read', side_effect=read), \
             patch.object(mini, 'allocation', return_value=('42', 'GPU 0')):
            _, rows, _ = mini.sample()
        self.assertNotIn('PRIVATE', repr(rows))
        self.assertNotIn('DUMMY', repr(rows))

    def test_loading_backend_is_not_idle_or_generating(self):
        with patch.object(m, 'request_json', side_effect=[(503, {}),
             (503, {'error': {'message': 'Loading model'}})]):
            self.assertEqual(m.backend_sample('http://127.0.0.1:9000'), (None, 'loading'))

    def test_starting_inventory_does_not_probe_model_backend(self):
        with patch.object(m, 'backend_sample', side_effect=AssertionError('must not probe')):
            row = m.row_for_swap({'model': 'x', 'state': 'starting'}, 'GPU 0')
        self.assertEqual(row['state'], 'loading')
        self.assertNotIn('slots', row)

    def test_generated_text_must_not_escape_monitor_allowlist(self):
        reduced = m.normalize_slot(dict(slot(), generated='PRIVATE_OUTPUT', prompt='PRIVATE_PROMPT'))
        self.assertNotIn('PRIVATE', repr(reduced))

    def test_future_snapshot_timestamp_must_not_claim_fresh_activity(self):
        m.SNAPSHOTS['mac-air'] = {'at': 100, 'health': 'online',
            'models': [{'model': 'x', 'allocation': 'GPU', 'rate': 12}],
            'gpus': [], 'counters': {}}
        with patch.object(m.time, 'monotonic', return_value=10):
            self.assertEqual(m.fleet_payload()['active'], [])

    def test_distributed_backend_is_one_rate_for_both_gpus(self):
        row = {'model': 'distributed', 'id': 'port-pid', 'allocation': 'GPU 0 + GPU 1', 'state': None}
        with patch.object(m.time, 'monotonic', return_value=10):
            m.publish('5090fe', ('online', [dict(row, slots=[slot(5)])], []))
        with patch.object(m.time, 'monotonic', return_value=11):
            m.publish('5090fe', ('online', [dict(row, slots=[slot(23)])], []))
            activity = m.fleet_payload()['active']
        self.assertEqual(activity, [{'host': '5090FE', 'model': 'distributed',
            'allocation': 'GPU 0 + GPU 1', 'rate': 18.0}])

    def test_offline_replaces_activity_immediately(self):
        row = {'model': 'm', 'id': 'm', 'allocation': 'GPU 0', 'state': None}
        with patch.object(m.time, 'monotonic', return_value=10):
            m.publish('mini-pc', ('online', [dict(row, slots=[slot(2)])], []))
        with patch.object(m.time, 'monotonic', return_value=11):
            m.publish('mini-pc', ('online', [dict(row, slots=[slot(12)])], []))
            self.assertEqual(len(m.fleet_payload()['active']), 1)
            m.publish('mini-pc', ('offline', [], []))
            payload = m.fleet_payload()
        self.assertEqual(payload['active'], [])
        self.assertEqual(payload['hosts'][1]['health'], 'offline')

    def test_stopping_inventory_does_not_probe_backend(self):
        with patch.object(m, 'backend_sample', side_effect=AssertionError('must not probe')):
            row = m.row_for_swap({'model': 'x', 'state': 'stopping'}, 'GPU 0')
        self.assertEqual(row['state'], 'unloading')

    def test_basalt_numeric_decode_counter_is_preserved(self):
        row = m.normalize_slot({'id': 0, 'state': 'decoding', 'request_id': 'req', 'generated': 25})
        self.assertEqual(m.phases([row], {0: ('req', 5, 9)}, 10)[1], 20.0)

    def test_mini_transport_failure_uses_registry_health_endpoint(self):
        machine = {'worker': {'base_url': 'https://mini.test/v1'}}
        with patch.object(m, 'request_json', side_effect=TimeoutError()) as get:
            self.assertEqual(m.disconnected_mini(machine), ('offline', [], []))
            get.assert_called_once_with('https://mini.test', '/health')
        with patch.object(m, 'request_json', return_value=(401, None)):
            self.assertEqual(m.disconnected_mini(machine), ('unavailable', [], []))


# ---------------------------------------------------------------------------------------------
# Reconciliation: main's corrections hold in the fleet layer, and main's endpoints survive.
# ---------------------------------------------------------------------------------------------
def _server(pid, port=9000, alias=None, managed=True, since=1.0):
    return {"pid": pid, "port": port, "alias": alias, "model_file": "/m/x.gguf", "since": since,
            "managed_by_llama_swap": managed, "gpu_mib": {0: 1000}, "cpu_only": False}


def _meta(servers, running):
    return {"servers": servers, "llama_swap_running": running, "gpus": []}


class FleetReconciliation(unittest.TestCase):
    def setUp(self):
        m.SNAPSHOTS.clear()

    def _local(self, meta, slots):
        with patch.object(m, "backend_sample", return_value=(slots, None)):
            return m.local_sample(meta)

    def test_replaced_process_on_same_port_does_not_inherit_counters(self):
        running = [{"model": "q", "state": "ready", "proxy": "http://127.0.0.1:9000"}]
        with patch.object(m.time, "monotonic", return_value=10):
            m.publish("5090fe", self._local(_meta([_server(21)], running), [slot(5)]))
        with patch.object(m.time, "monotonic", return_value=11):
            m.publish("5090fe", self._local(_meta([_server(22, since=2.0)], running), [slot(50)]))
            self.assertEqual(m.fleet_payload()["active"], [])
        with patch.object(m.time, "monotonic", return_value=12):
            m.publish("5090fe", self._local(_meta([_server(22, since=2.0)], running), [slot(60)]))
            self.assertEqual(m.fleet_payload()["active"][0]["rate"], 10.0)

    def test_failed_read_clears_fleet_baseline(self):
        row = {"model": "m", "id": "m", "allocation": "GPU 0", "state": None}
        for t, slots in ((10, [slot(5)]), (11, None), (12, [slot(30)])):
            with patch.object(m.time, "monotonic", return_value=t):
                m.publish("5090fe", ("online", [dict(row, slots=slots)], []))
        with patch.object(m.time, "monotonic", return_value=12):
            payload = m.fleet_payload()
        self.assertEqual(payload["active"], [])
        self.assertEqual(payload["hosts"][0]["models"][0]["state"], "generating")

    def test_fleet_slot_read_has_get_slots_acceptance_rule(self):
        cases = [((503, []), (503, None)), ((200, {"error": "x"}), (200, None)), ((200, None), (200, None))]
        for slots_resp, health_resp in cases:
            with self.subTest(slots=slots_resp), patch.object(m, "request_json", side_effect=[slots_resp, health_resp]):
                self.assertEqual(m.backend_sample("http://127.0.0.1:9000"), (None, "unavailable"))
        with patch.object(m, "request_json", return_value=(200, [])):
            self.assertEqual(m.backend_sample("http://127.0.0.1:9000"), ([], None))

    def test_local_sample_inventory_rules(self):
        running = [{"model": m.RETIRED[0], "state": "ready", "proxy": "http://127.0.0.1:9100"},
                   {"model": "q", "state": "starting", "proxy": "http://127.0.0.1:9000"}]
        servers = [_server(21), _server(30, port=9300, managed=False, alias="ext"),
                   _server(31, port=9400, managed=True)]
        with patch.object(m, "backend_sample", return_value=([], None)) as probe:
            health, rows, _ = m.local_sample(_meta(servers, running))
        self.assertEqual(health, "online")
        self.assertEqual([(r["model"], r["state"]) for r in rows], [("q", "loading"), ("ext", None)])
        probe.assert_called_once_with("http://127.0.0.1:9300")
        self.assertEqual(m.local_sample(_meta([], None))[0], "unavailable")

    def test_status_requires_valid_running_inventory(self):
        with patch.object(m, "run", return_value=""), patch.object(m.os, "listdir", return_value=[]), \
             patch.object(m, "swap_running_ports", return_value={}), \
             patch.object(m, "request_json", return_value=(503, {"running": []})):
            self.assertIsNone(m.status()["llama_swap_running"])
        with patch.object(m, "run", return_value=""), patch.object(m.os, "listdir", return_value=[]), \
             patch.object(m, "swap_running_ports", return_value={}), \
             patch.object(m, "request_json", return_value=(200, {"running": [{"model": "q"}, "junk"]})):
            self.assertEqual(m.status()["llama_swap_running"], [{"model": "q"}])

    def test_mini_line_rejects_stale_future_and_malformed(self):
        ok = json.dumps([0.1, 100.0, ["online", [], []]])
        self.assertEqual(m.mini_line(ok, 50.0, wall=100.5), (("online", [], []), 49.4))
        for line, wall in ((ok, 110.0), (ok, 99.0), (json.dumps([9.0, 100.0, ["online", [], []]]), 100.0),
                           (json.dumps(["x", 100.0, ["online", [], []]]), 100.0),
                           (json.dumps([0.1, 100.0, "online"]), 100.0)):
            with self.subTest(line=line, wall=wall):
                self.assertEqual(m.mini_line(line, 50.0, wall=wall), (("unavailable", [], []), None))

    def test_mac_sample_unknown_identity_and_bad_rows(self):
        machine = {"worker": {"base_url": "http://mac.test/v1", "model": "qm", "loaded_file": ""}}
        with patch.object(m, "registry_machine", return_value=machine), \
             patch.object(m, "request_json", return_value=(200, {"data": ["junk", {"id": "/x/other.gguf"}]})), \
             patch.object(m, "backend_sample", return_value=([], None)):
            _, rows, _ = m.mac_sample()
        self.assertEqual((rows[0]["model"], rows[0]["allocation"]), ("other.gguf", "Allocation unavailable"))
        with patch.object(m, "registry_machine", return_value=machine), \
             patch.object(m, "request_json", return_value=(200, {"data": "junk"})):
            self.assertEqual(m.mac_sample(), ("unavailable", [], []))


class Endpoints(unittest.TestCase):
    def _call(self, method, path):
        h = lr.H.__new__(lr.H)
        h.command, h.path, sent = method, path, {}
        h._send = lambda code, body, ctype: sent.update(code=code, body=body)
        h.proxy = lambda: sent.update(code="proxied")
        h.handle_any()
        return sent

    def test_main_endpoints_survive_and_fleet_is_added(self):
        lr.SAMPLES.clear(); m.SNAPSHOTS.clear()
        self.assertIn("stats", json.loads(self._call("GET", "/_reality/tps?window=30")["body"]))
        fleet = json.loads(self._call("GET", "/_reality/fleet")["body"])
        self.assertEqual([h["key"] for h in fleet["hosts"]], ["5090fe", "mini-pc", "mac-air"])
        self.assertTrue(all(h["health"] == "unavailable" for h in fleet["hosts"]))

    def test_telemetry_is_get_only_and_other_paths_still_proxy(self):
        for path in lr.TELEMETRY_PATHS:
            with self.subTest(path=path):
                self.assertEqual(self._call("POST", path)["code"], 405)
        self.assertEqual(self._call("POST", "/v1/chat/completions")["code"], "proxied")

    def test_retired_aliases_are_hidden_in_injected_ui(self):
        self.assertNotIn("__RETIRED__", lr.INJECT_JS)
        self.assertIn(json.dumps(lr.RETIRED), lr.INJECT_JS)


# ---------------------------------------------------------------------------------------------
# Cycle 2: remote process replacement must not inherit counters (review of 446f683).
# ---------------------------------------------------------------------------------------------
class RemoteRestart(unittest.TestCase):
    def setUp(self):
        m.SNAPSHOTS.clear()
        mini.ALLOCATION.clear()

    # --- MacBook Air: HTTP exposes no process identity, so continuity is never trusted ---------
    def _mac(self, count, task=7):
        machine = {"worker": {"base_url": "http://mac.test/v1", "model": "qm", "loaded_file": "qm.gguf"}}
        with patch.object(m, "registry_machine", return_value=machine), \
             patch.object(m, "request_json", return_value=(200, {"data": [{"id": "qm"}]})), \
             patch.object(m, "backend_sample", return_value=([slot(count, task=task)], None)):
            return m.mac_sample()

    def test_mac_restart_with_reused_task_reports_no_rate(self):
        # Reviewer repro: 5 -> 50 one second apart, same task id, across a restart.
        with patch.object(m.time, "monotonic", return_value=10):
            m.publish("mac-air", self._mac(5))
        with patch.object(m.time, "monotonic", return_value=11):
            m.publish("mac-air", self._mac(50))
            payload = m.fleet_payload()
        self.assertEqual(payload["active"], [])
        mac = next(h for h in payload["hosts"] if h["key"] == "mac-air")
        self.assertEqual((mac["models"][0]["state"], mac["models"][0]["rate"]), ("generating", None))
        self.assertEqual(m.SNAPSHOTS["mac-air"]["counters"], {})

    def test_unverified_identity_never_carries_counters(self):
        row = {"model": "x", "id": None, "allocation": "GPU 0", "state": None}
        for t, n in ((10, [slot(5)]), (11, [slot(50)]), (12, [slot(60)])):
            with patch.object(m.time, "monotonic", return_value=t):
                m.publish("mini-pc", ("online", [dict(row, slots=n)], []))
        with patch.object(m.time, "monotonic", return_value=12):
            self.assertEqual(m.fleet_payload()["active"], [])

    # --- MINI-PC: identity = listener PID + creation time, re-verified around every read -------
    def _mini(self, count, before, after=None, task=7):
        """before/after: (pid, start) seen before and after the /slots read."""
        after = before if after is None else after
        seq = {"pid": [before[0], after[0]], "start": [before[1], after[1]]}
        def read(port, path, bearer):
            if path == "/running":
                return {"running": [{"model": "x", "state": "ready", "proxy": "http://127.0.0.1:9000"}]}
            return [slot(count, task=task)]
        with patch.object(mini.Path, "read_text", return_value='{"model_key":"DUMMY"}'), \
             patch.object(mini, "read", side_effect=read), \
             patch.object(mini, "listener_pid", side_effect=lambda port: seq["pid"].pop(0)), \
             patch.object(mini, "process_start", side_effect=lambda pid: seq["start"].pop(0)), \
             patch.object(mini, "gpu_label", return_value="GPU 0"):
            return mini.sample()

    def _rates(self, samples):
        for t, sample in enumerate(samples, start=10):
            with patch.object(m.time, "monotonic", return_value=t):
                m.publish("mini-pc", sample)
        with patch.object(m.time, "monotonic", return_value=10 + len(samples) - 1):
            return [a["rate"] for a in m.fleet_payload()["active"]]

    def test_mini_stable_instance_is_measured(self):
        # Positive control: the restart tests below are not passing trivially.
        self.assertEqual(self._rates([self._mini(5, ("100", 111)), self._mini(15, ("100", 111))]), [10.0])

    def test_mini_restart_new_pid_reports_no_rate(self):
        self.assertEqual(self._rates([self._mini(5, ("100", 111)), self._mini(50, ("200", 222))]), [])

    def test_mini_restart_reused_pid_new_start_reports_no_rate(self):
        self.assertEqual(self._rates([self._mini(5, ("100", 111)), self._mini(50, ("100", 333))]), [])

    def test_mini_replacement_during_read_invalidates_sample(self):
        first = self._mini(5, ("100", 111))
        torn = self._mini(50, ("100", 111), after=("200", 222))
        self.assertIsNone(torn[1][0]["id"])
        self.assertEqual(self._rates([first, torn]), [])
        # The torn sample also dropped the baseline: the next verified sample starts fresh.
        with patch.object(m.time, "monotonic", return_value=12):
            m.publish("mini-pc", self._mini(60, ("100", 111)))
            self.assertEqual(m.fleet_payload()["active"], [])

    def test_mini_unverifiable_start_time_reports_no_rate(self):
        self.assertEqual(self._rates([self._mini(5, ("100", None)), self._mini(50, ("100", None))]), [])

    def test_mini_pid_is_never_served_from_cache(self):
        pids = iter(["100", "200"])
        with patch.object(mini, "listener_pid", side_effect=lambda port: next(pids)), \
             patch.object(mini, "gpu_label", return_value="GPU 0"):
            self.assertEqual(mini.allocation(9000)[0], "100")
            self.assertEqual(mini.allocation(9000)[0], "200")

    def test_mini_process_start_fails_closed_off_windows(self):
        if mini.os.name != "nt":
            self.assertIsNone(mini.process_start("100"))

    # --- 5090FE: a managed runtime with no matched process has no verified identity -------------
    def test_local_unmatched_managed_runtime_reports_no_rate(self):
        running = [{"model": "q", "state": "ready", "proxy": "http://127.0.0.1:9000"}]
        for t, n in ((10, 5), (11, 50)):
            with patch.object(m.time, "monotonic", return_value=t), \
                 patch.object(m, "backend_sample", return_value=([slot(n)], None)):
                sample = m.local_sample(_meta([], running))
                self.assertIsNone(sample[1][0]["id"])
                m.publish("5090fe", sample)
        with patch.object(m.time, "monotonic", return_value=11):
            self.assertEqual(m.fleet_payload()["active"], [])


# ---------------------------------------------------------------------------------------------
# Cycle 3: listener identity must come from the probed address, through the REAL parser.
# Only `netstat` output text and the Windows-only creation-time lookup are faked.
# ---------------------------------------------------------------------------------------------
def netstat(*listeners):
    head = "\nActive Connections\n\n  Proto  Local Address          Foreign Address        State           PID\n"
    rows = [f"  TCP    {addr:<22} 0.0.0.0:0              LISTENING       {pid}" for addr, pid in listeners]
    rows.append("  TCP    127.0.0.1:9000         127.0.0.1:50123        ESTABLISHED     999")
    return head + "\n".join(rows) + "\n"


class MiniListenerIdentity(unittest.TestCase):
    STARTS = {"100": 1001, "200": 2002, "300": 3003, "400": 4004}

    def setUp(self):
        m.SNAPSHOTS.clear()
        mini.ALLOCATION.clear()

    def _sample(self, count, before, after=None, task=7):
        """before/after: netstat text served before and after the /slots read (real parser)."""
        texts = [before, before if after is None else after]
        def check_output(cmd, **kwargs):
            self.assertEqual(cmd[0], "netstat")
            return texts.pop(0) if len(texts) > 1 else texts[0]
        def read(port, path, bearer):
            if path == "/running":
                return {"running": [{"model": "x", "state": "ready", "proxy": "http://127.0.0.1:9000"}]}
            return [slot(count, task=task)]
        with patch.object(mini.Path, "read_text", return_value='{"model_key":"DUMMY"}'), \
             patch.object(mini, "read", side_effect=read), \
             patch.object(mini.subprocess, "check_output", side_effect=check_output), \
             patch.object(mini, "process_start", side_effect=lambda pid: self.STARTS.get(pid)), \
             patch.object(mini, "gpu_label", return_value="GPU 0"):
            return mini.sample()

    def _rates(self, samples):
        for t, sample in enumerate(samples, start=10):
            with patch.object(m.time, "monotonic", return_value=t):
                m.publish("mini-pc", sample)
        with patch.object(m.time, "monotonic", return_value=10 + len(samples) - 1):
            return [a["rate"] for a in m.fleet_payload()["active"]]

    def test_reviewer_repro_lan_listener_does_not_mask_loopback_replacement(self):
        # 192.168.1.20:9000 -> PID 100 (listed first); 127.0.0.1:9000 changes PID 200 -> 300.
        one = self._sample(5, netstat(("192.168.1.20:9000", 100), ("127.0.0.1:9000", 200)))
        two = self._sample(50, netstat(("192.168.1.20:9000", 100), ("127.0.0.1:9000", 300)))
        self.assertEqual(one[1][0]["id"], "x/9000/200/2002")
        self.assertEqual(two[1][0]["id"], "x/9000/300/3003")
        self.assertEqual(self._rates([one, two]), [])

    def test_stable_loopback_listener_is_measured(self):
        text = netstat(("192.168.1.20:9000", 100), ("127.0.0.1:9000", 200))
        self.assertEqual(self._rates([self._sample(5, text), self._sample(15, text)]), [10.0])

    def test_unique_wildcard_listener_is_accepted(self):
        text = netstat(("0.0.0.0:9000", 400))
        self.assertEqual(self._rates([self._sample(5, text), self._sample(15, text)]), [10.0])

    def test_exact_loopback_binding_takes_precedence_over_wildcard(self):
        self.assertEqual(mini.parse_listener(netstat(("0.0.0.0:9000", 100), ("127.0.0.1:9000", 200)),
                                             "127.0.0.1", 9000), "200")

    def test_ambiguous_or_foreign_listeners_leave_identity_unverified(self):
        for text in (netstat(("0.0.0.0:9000", 100), ("0.0.0.0:9000", 200)),
                     netstat(("127.0.0.1:9000", 100), ("127.0.0.1:9000", 200)),
                     netstat(("192.168.1.20:9000", 100)),
                     netstat(("127.0.0.2:9000", 100)),
                     netstat(("127.0.0.1:19000", 100), ("127.0.0.1:900", 200)),
                     "  TCPv6  [::]:9000              [::]:0                 LISTENING       100\n",
                     netstat()):
            with self.subTest(text=text):
                self.assertEqual(mini.parse_listener(text, "127.0.0.1", 9000), "")
                self.assertIsNone(self._sample(5, text)[1][0]["id"])

    def test_loopback_replacement_during_read_is_unverified(self):
        torn = self._sample(50, netstat(("192.168.1.20:9000", 100), ("127.0.0.1:9000", 200)),
                            after=netstat(("192.168.1.20:9000", 100), ("127.0.0.1:9000", 300)))
        self.assertIsNone(torn[1][0]["id"])

    def test_same_pid_on_exact_and_wildcard_is_unambiguous(self):
        text = netstat(("0.0.0.0:9000", 200), ("127.0.0.1:9000", 200))
        self.assertEqual(mini.parse_listener(text, "127.0.0.1", 9000), "200")

    def test_probe_reads_the_address_identity_is_resolved_for(self):
        self.assertEqual(mini.PROBE_HOST, "127.0.0.1")
        seen = {}
        class Conn:
            def __init__(self, host, port, timeout): seen["host"] = host
            def request(self, *a, **k): pass
            def getresponse(self):
                class R:
                    status = 200
                    def read(self, n): return b"[]"
                return R()
            def close(self): pass
        with patch.object(mini.http.client, "HTTPConnection", Conn):
            mini.read(9000, "/slots?metrics_only=1", "k")
        self.assertEqual(seen["host"], mini.PROBE_HOST)


if __name__ == "__main__":
    unittest.main(verbosity=2)
