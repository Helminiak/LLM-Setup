"""Offline stdlib acceptance tests for the two review snapshots; no I/O probes."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parent

def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

m = load('monitor_review', 'llama-swap-reality.py')
mini = load('mini_review', 'mini-runtime-probe.py')

def slot(count=4, task=7, busy=True):
    return {'id': 0, 'is_processing': busy, 'id_task': task,
            'next_token': [{'n_decoded': count}]}

class Acceptance(unittest.TestCase):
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


BASALT_ARGS = ["/usr/bin/python3", "-m", "serve.server", "--engine-bin",
               "/example/basalt/engine/basalt-v0.4.1-linux-x64/bin/basalt",
               "--config", "/example/basalt/config/basalt_config.json", "--port", "10100", "--host", "127.0.0.1"]


class Detection(unittest.TestCase):
    def test_basalt_server_recognised(self):
        with patch.object(m, "_cmdline", return_value=BASALT_ARGS), patch.object(m, "_comm", return_value="python3"):
            self.assertTrue(m.is_basalt_server(1))
            self.assertTrue(m.is_model_server(1))

    def test_unrelated_python_not_a_model(self):
        args = ["/usr/bin/python3", "-m", "http.server", "8000"]
        with patch.object(m, "_cmdline", return_value=args), patch.object(m, "_comm", return_value="python3"):
            self.assertFalse(m.is_basalt_server(2))
            self.assertFalse(m.is_model_server(2))

    def test_llama_server_still_recognised(self):
        with patch.object(m, "_cmdline", return_value=["llama-server", "-m", "x.gguf"]), patch.object(m, "_comm", return_value="llama-server"):
            self.assertTrue(m.is_model_server(3))
            self.assertFalse(m.is_basalt_server(3))

    def test_unrelated_cuda_process_not_a_model(self):
        with patch.object(m, "_cmdline", return_value=["/usr/bin/some-cuda-tool"]), patch.object(m, "_comm", return_value="some-cuda-tool"):
            self.assertFalse(m.is_model_server(4))


class GpuAttribution(unittest.TestCase):
    def test_descendants_summed_once_and_unrelated_ignored(self):
        parents = {600: [300], 601: [300], 900: []}          # 600 and 601 are engine children of server 300
        gpu = {600: {0: 1000}, 601: {1: 2000}, 900: {0: 5000}}
        with patch.object(m, "ancestors", side_effect=lambda p: parents[p]):
            out = m.attribute_gpu({300}, gpu)
        self.assertEqual(out, {300: {0: 1000, 1: 2000}})     # 5000 from the unrelated CUDA process is not counted

    def test_server_own_gpu_pid_is_not_double_counted(self):
        with patch.object(m, "ancestors", return_value=[]):
            out = m.attribute_gpu({300}, {300: {0: 17380, 1: 16906}})
        self.assertEqual(out, {300: {0: 17380, 1: 16906}})


if __name__ == '__main__':
    unittest.main(verbosity=2)
