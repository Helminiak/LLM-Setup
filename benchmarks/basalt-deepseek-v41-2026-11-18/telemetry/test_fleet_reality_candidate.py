"""Regression checks for the deployed dashboard candidate; no live services touched."""
import importlib.util
import io
import pathlib
import tempfile
import unittest
from unittest.mock import patch

PATH = pathlib.Path(__file__).with_name("fleet-reality.py")
spec = importlib.util.spec_from_file_location("fleet_reality", PATH)
reality = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reality)
mini_spec = importlib.util.spec_from_file_location("fleet_mini_probe", PATH.with_name("fleet-mini-probe.py"))
mini = importlib.util.module_from_spec(mini_spec)
mini_spec.loader.exec_module(mini)
mac_spec = importlib.util.spec_from_file_location("fleet_mac_probe", PATH.with_name("fleet-mac-probe.py"))
mac = importlib.util.module_from_spec(mac_spec)
mac_spec.loader.exec_module(mac)


class CandidateTests(unittest.TestCase):
    def test_basalt_binary_is_server(self):
        with patch.object(reality, "_comm", return_value="basalt"), patch.object(
            reality, "_cmdline", return_value=["/opt/bin/basalt", "--serve", "--model", "/models/real.basalt"]
        ):
            self.assertTrue(reality.is_model_server(123))

    def test_model_configuration_is_distinct_from_endpoint_alias(self):
        args = b"/opt/llama-server\0--model\0/models/Qwen4-IQ3_S.gguf\0--alias\0exp-local\0--lora\0/adapters/pi.gguf\0--ctx-size\0" + b"262144\0"
        def proc_file(path, *_args):
            if path.endswith("cmdline"):
                return io.BytesIO(args)
            return io.StringIO("PPid: 1\n/user.slice/model.service")
        with patch("builtins.open", side_effect=proc_file), patch.object(reality.os, "stat") as stat:
            stat.return_value.st_mtime = 123
            row = reality.proc_info(42)
        self.assertEqual(row["alias"], "exp-local")
        self.assertEqual(row["model_file"], "/models/Qwen4-IQ3_S.gguf")
        self.assertEqual(row["adapters"], ["pi.gguf"])
        self.assertEqual(len(row["fingerprint"]), 16)

    def test_gpu_child_allocation_belongs_to_http_wrapper(self):
        infos = {10: {"port": 19297}, 11: {"port": None}}
        with patch.object(reality, "ancestors", return_value=[10]):
            attributed = reality.attribute_gpu(infos, {11: {0: 23000}})
        self.assertEqual(attributed, {10: {0: 23000}})

    def test_mini_identity_scan_cached_until_pid_changes(self):
        mini.ALLOCATION.clear()
        pid = ["123"]
        calls = []
        def output(command, **_kwargs):
            calls.append(command[0])
            if command[0] == "netstat":
                return f"TCP 127.0.0.1:5800 0.0.0.0:0 LISTENING {pid[0]}\n"
            if command[0] == "nvidia-smi" and any(x.startswith("--query-compute-apps") for x in command):
                return f"{pid[0]}, UUID-1\n"
            if command[0] == "nvidia-smi":
                return "0, UUID-1\n"
            return f"llama-server --model C:/models/model-{pid[0]}.gguf --port 5800"
        with patch.object(mini.time, "monotonic", side_effect=[100, 104, 108]), patch.object(
            mini.subprocess, "check_output", side_effect=output
        ):
            first = mini.allocation(5800)
            second = mini.allocation(5800)
            pid[0] = "456"
            third = mini.allocation(5800)
        self.assertEqual(first[2], "C:/models/model-123.gguf")
        self.assertEqual(second[2], first[2])
        self.assertEqual(third[2], "C:/models/model-456.gguf")
        self.assertEqual(calls.count("powershell"), 2)

    def test_old_model_history_survives_unload_and_stale_host(self):
        reality.TREND.clear()
        reality.record_trend("5090fe", "online", [{"id": "gpu0/config-a", "model": "A", "rate": 7}], [], 1000)
        reality.record_trend("5090fe", "online", [], [], 1001)
        old = reality.trend_snapshot("5090fe", 1001, False)
        self.assertTrue(old["stale"])
        self.assertEqual(old["models"]["gpu0/config-a"]["points"], [[1000, 7]])

    def test_wall_clock_timestamp_and_axes(self):
        self.assertIn("new Date(t*1000)", reality.PAGE)
        self.assertIn("output tokens/second", reality.PAGE)
        with patch.object(reality.time, "time", return_value=1730000000), patch.object(
            reality.time, "monotonic", return_value=100
        ):
            self.assertEqual(reality.fleet_payload()["now"], 1730000000)

    def test_aged_sample_preserves_identity_without_reusing_current_tps(self):
        reality.SNAPSHOTS.clear()
        old_store = reality.STORE
        reality.STORE = None
        try:
            reality.SNAPSHOTS["mini-pc"] = {"at": 100, "health": "online", "gpus": [],
                "models": [{"id": "model/session", "model": "Bonsai", "state": "generating",
                            "rate": 27.2, "rate_label": "27.2 TPS"}]}
            with patch.object(reality.time, "time", return_value=1730000000), patch.object(
                reality.time, "monotonic", return_value=104.5
            ):
                host = next(h for h in reality.fleet_payload()["hosts"] if h["key"] == "mini-pc")
            self.assertEqual(host["health"], "stale")
            self.assertEqual(host["telemetry_age_s"], 4.5)
            self.assertEqual(host["models"][0]["model"], "Bonsai")
            self.assertEqual(host["models"][0]["last_known_state"], "generating")
            self.assertIsNone(host["models"][0]["rate"])
            self.assertIsNone(host["models"][0]["active_requests"])
            self.assertEqual(reality.SNAPSHOTS["mini-pc"]["models"][0]["rate"], 27.2)
        finally:
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_mac_worker_session_changes_when_server_restarts(self):
        old = reality.HOST_RESOURCES.get("mac-air")
        try:
            with patch.object(reality, "registry_machine", return_value={"worker": {
                "base_url": "http://127.0.0.1:9931/v1", "model": "qualified-model",
                "loaded_file": "qualified-model"}}), patch.object(
                    reality, "request_json", return_value=(200, {"data": [{"id": "qualified-model"}]})), patch.object(
                    reality, "backend_sample", return_value=([], "idle")):
                for session in ("123/Mon/Dec/9/12:00:00/2026", "456/Mon/Dec/9/12:01:00/2026"):
                    reality.HOST_RESOURCES["mac-air"] = {"inference_session": session,
                                                           "telemetry_at": reality.time.time()}
                    row = reality.mac_sample()[1][0]
                    self.assertFalse(row["request_session_verified"])
                    self.assertTrue(row["process_session_observed"])
                    self.assertTrue(row["id"].endswith(session))
                reality.HOST_RESOURCES["mac-air"] = {}
                row = reality.mac_sample()[1][0]
                self.assertFalse(row["request_session_verified"])
        finally:
            if old is None:
                reality.HOST_RESOURCES.pop("mac-air", None)
            else:
                reality.HOST_RESOURCES["mac-air"] = old

    def test_unadmitted_ollama_is_observed_without_promoting_worker(self):
        old = reality.HOST_RESOURCES.get("mac-air")
        try:
            reality.HOST_RESOURCES["mac-air"] = {"telemetry_at": reality.time.time(),
                                                   "ollama_online": True,
                                                   "ollama_loaded_models": ["unqualified-model"]}
            with patch.object(reality, "registry_machine", return_value={"worker": {
                "base_url": "http://127.0.0.1:9931/v1", "model": "legacy-worker"}}), patch.object(
                    reality, "request_json", return_value=(502, None)):
                health, rows, _ = reality.mac_sample()
            self.assertEqual(health, "online")
            self.assertEqual(rows[0]["state"], "offline")
            self.assertEqual(rows[0]["model"], "No qualified model loaded")
            self.assertEqual(rows[0]["observed_backend"], "Ollama (unadmitted)")
            self.assertEqual(rows[0]["observed_backend_models"], ["unqualified-model"])
        finally:
            if old is None:
                reality.HOST_RESOURCES.pop("mac-air", None)
            else:
                reality.HOST_RESOURCES["mac-air"] = old

    def test_mac_unknown_ollama_and_empty_legacy_endpoint_do_not_claim_no_model(self):
        old = reality.HOST_RESOURCES.get("mac-air")
        try:
            reality.HOST_RESOURCES.pop("mac-air", None)
            with patch.object(reality, "registry_machine", return_value={"worker": {
                "base_url": "http://127.0.0.1:9931/v1", "model": "legacy-worker"}}), patch.object(
                    reality, "request_json", return_value=(200, {"data": []})):
                health, rows, _ = reality.mac_sample()
            self.assertEqual(health, "online")
            self.assertEqual(rows[0]["state"], "unloaded")
            self.assertEqual(rows[0]["model"], "No qualified model loaded")
            self.assertIsNone(rows[0]["observed_backend"])
        finally:
            if old is not None:
                reality.HOST_RESOURCES["mac-air"] = old

    def test_mac_native_probe_lists_only_resident_ollama_models(self):
        class Response:
            status = 200
            def read(self, _limit):
                return b'{"models":[{"name":"resident"},{"bad":"ignored"}]}'
        class Connection:
            def request(self, method, path):
                self.method, self.path = method, path
            def getresponse(self):
                return Response()
            def close(self):
                pass
        with patch.object(mac.http.client, "HTTPConnection", return_value=Connection()):
            state = mac.ollama_state()
        self.assertEqual(state, {"ollama_online": True, "ollama_loaded_models": ["resident"]})

    def test_mac_ollama_malformed_response_does_not_stop_host_probe(self):
        class Connection:
            def request(self, *_args):
                pass
            def getresponse(self):
                raise mac.http.client.BadStatusLine("invalid")
            def close(self):
                pass
        with patch.object(mac.http.client, "HTTPConnection", return_value=Connection()):
            self.assertEqual(mac.ollama_state(), {"ollama_online": None,
                                                  "ollama_loaded_models": None})

    def test_mac_ollama_names_fit_ssh_frame_with_unicode(self):
        class Response:
            status = 200
            def read(self, _limit):
                return b'{"models":[' + b','.join(
                    b'{"name":"' + ("🌍" * 200).encode() + b'"}' for _ in range(8)) + b']}'
        class Connection:
            def request(self, *_args):
                pass
            def getresponse(self):
                return Response()
            def close(self):
                pass
        with patch.object(mac.http.client, "HTTPConnection", return_value=Connection()):
            models = mac.ollama_state()["ollama_loaded_models"]
        self.assertEqual(len(models), 8)
        self.assertLess(len(mac.json.dumps({"ollama_loaded_models": models},
                                           ensure_ascii=False).encode()), 2048)

    def test_mac_ollama_control_names_cannot_expand_ssh_frame(self):
        raw = mac.json.dumps({"models": [{"name": "\x01" * 200} for _ in range(8)]}).encode()
        class Response:
            status = 200
            def read(self, _limit):
                return raw
        class Connection:
            def request(self, *_args):
                pass
            def getresponse(self):
                return Response()
            def close(self):
                pass
        with patch.object(mac.http.client, "HTTPConnection", return_value=Connection()):
            models = mac.ollama_state()["ollama_loaded_models"]
        self.assertEqual(len(models), 8)
        self.assertLess(len(mac.json.dumps({"ollama_loaded_models": models},
                                           ensure_ascii=False).encode()), 2048)

    def test_delayed_remote_frame_cannot_count_as_current_fleet_tps(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            row = {"id": "mini/session", "model": "Bonsai", "allocation": "GPU 0",
                   "state": "generating", "rate": 27.2}
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                reality.publish("mini-pc", ("online", [row], []), oldest=94)
                payload = reality.fleet_payload(60)
            host = next(h for h in payload["hosts"] if h["key"] == "mini-pc")
            self.assertEqual(host["health"], "stale")
            self.assertIsNone(host["models"][0]["rate"])
            self.assertIsNone(payload["summary"]["current_tps"])
            self.assertIsNone(payload["summary"]["engineering_tps"])
            self.assertEqual(reality.STORE.history(40, 101)[0]["ts_ms"], 94000)
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_summary_accelerator_coverage_and_series_window_stats(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            reality.STORE.ingest([{"host": "5090fe", "device": "RTX 5090 GPU 0",
                "lane": "5090fe:GPU0", "model": "Model A", "config": "cfg-a", "session": "session-a",
                "ts": 100, "state": "generating", "tps": 20, "output_delta": 10,
                "active_requests": 1, "queued_requests": None}])
            reality.SNAPSHOTS["5090fe"] = {"at": 100, "health": "online", "counters": {},
                "gpus": [{"index": 0, "util": 40}], "models": [{"id": "session-a",
                "model": "Model A", "config_fingerprint": "cfg-a", "device": "RTX 5090 GPU 0",
                "allocation": "GPU 0",
                "state": "generating", "rate": 20, "port": "GPU0"}]}
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                payload = reality.fleet_payload(60)
            summary = payload["summary"]
            self.assertEqual(summary["generating_models"], 1)
            self.assertTrue(summary["generating_models_partial"])
            self.assertEqual(summary["accelerator_util_pct"], 40)
            self.assertEqual(summary["accelerator_util_coverage"], 0.25)
            series = next(iter(payload["hosts"][0]["trend"]["models"].values()))
            self.assertAlmostEqual(series["average_tps"], 10/60)
            self.assertEqual(series["peak_tps"], 20)
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_no_reporting_hosts_does_not_claim_zero_loaded_models(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                summary = reality.fleet_payload(60)["summary"]
            self.assertIsNone(summary["loaded_models"])
            self.assertIsNone(summary["generating_models"])
            self.assertIsNone(summary["active_workers"])
            self.assertIsNone(summary["accelerator_util_pct"])
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_unavailable_lane_marks_model_counts_as_lower_bounds(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            for host in reality.HOSTS:
                reality.SNAPSHOTS[host] = {"at": 100, "health": "online", "gpus": [],
                    "models": [{"id": "s", "model": "m", "device": "Metal",
                                "state": "idle", "rate": 0}]}
            reality.SNAPSHOTS["mac-air"]["models"][0]["state"] = "unavailable"
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                summary = reality.fleet_payload(60)["summary"]
            self.assertEqual(summary["reporting_hosts"], summary["configured_hosts"])
            self.assertTrue(summary["loaded_models_partial"])
            self.assertTrue(summary["generating_models_partial"])
            self.assertTrue(summary["active_workers_partial"])
            reality.SNAPSHOTS["mac-air"]["models"][0]["state"] = "idle"
            reality.SNAPSHOTS["5090fe"]["models"][0]["slot_partial"] = True
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                summary = reality.fleet_payload(60)["summary"]
            self.assertTrue(summary["generating_models_partial"])
            self.assertTrue(summary["active_workers_partial"])
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_same_model_on_two_lanes_has_distinct_legend_statistics(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            rows = []
            for lane, device, tokens, rate in (("gpu0", "RTX 5090 GPU 0", 600, 10),
                                               ("gpu1", "RTX 5090 GPU 1", 60, 1)):
                rows.append({"host": "5090fe", "device": device, "lane": lane,
                             "model": "same-model", "config": "same-config", "session": "same-session",
                             "ts": 100, "state": "generating", "tps": rate,
                             "output_delta": tokens, "active_requests": 1, "queued_requests": None})
            reality.STORE.ingest(rows)
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                series = reality.fleet_payload(60)["hosts"][0]["trend"]["models"]
            by_lane = {row["lane"]: row for row in series.values()}
            self.assertEqual(by_lane["gpu0"]["average_tps"], 10)
            self.assertEqual(by_lane["gpu1"]["average_tps"], 1)
            self.assertEqual(by_lane["gpu0"]["peak_tps"], 10)
            self.assertEqual(by_lane["gpu1"]["peak_tps"], 1)
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_rollup_legend_excludes_tokens_before_window_start(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            def row(ts, tokens, rate):
                return {"host": "5090fe", "device": "RTX 5090 GPU 0", "lane": "gpu0",
                        "model": "one-model", "config": "cfg", "session": "s1", "ts": ts,
                        "state": "generating", "tps": rate, "output_delta": tokens,
                        "active_requests": 1, "queued_requests": None}
            reality.STORE.ingest([row(1399, 3600, 100), row(1401, 360, 10)])
            reality.STORE.compact(now=5000)
            with patch.object(reality.time, "time", return_value=5000), patch.object(
                reality.time, "monotonic", return_value=5000
            ):
                payload = reality.fleet_payload(3600)
            series = next(iter(payload["hosts"][0]["trend"]["models"].values()))
            self.assertAlmostEqual(series["average_tps"], 0.1)
            self.assertEqual(series["peak_tps"], 10)
            self.assertAlmostEqual(payload["summary"]["average_tps"], 0.1)
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_mac_slots_do_not_claim_request_completion_without_synchronized_session(self):
        old_requests = reality.REQUESTS
        reality.REQUESTS = reality.RequestTracker(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            row = {"id": "mac-model/old-process", "model": "mac-model", "allocation": "Metal",
                   "state": None, "slots": [{"id": 0, "state": "idle", "request_id": "task-1",
                                               "generated": 20}]}
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                reality.publish("mac-air", ("online", [row], []))
            self.assertEqual(reality.REQUESTS.db.execute("SELECT COUNT(*) FROM request_completed").fetchone()[0], 0)
        finally:
            reality.REQUESTS.close()
            reality.REQUESTS = old_requests
            reality.SNAPSHOTS.clear()

    def test_partial_slots_do_not_claim_complete_rate_or_request_count(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            row = {"id": "session", "model": "model", "allocation": "GPU 0", "state": None,
                   "slots": [{"id": 0, "state": "decoding", "request_id": 7, "generated": 12},
                             {"id": 1, "state": "unknown"}]}
            with patch.object(reality.time, "time", return_value=100), patch.object(
                reality.time, "monotonic", return_value=100
            ):
                reality.publish("5090fe", ("online", [row], []))
            model = reality.SNAPSHOTS["5090fe"]["models"][0]
            self.assertEqual(model["state"], "generating")
            self.assertTrue(model["slot_partial"])
            self.assertIsNone(model["rate"])
            self.assertIsNone(model["active_requests"])
            sample = reality.STORE.history(99, 101)[0]
            self.assertIsNone(sample["tps"])
            self.assertIsNone(sample["output_delta"])
            self.assertIsNone(sample["active_requests"])
            row["slots"][1] = {"id": 1, "state": "decoding", "request_id": 8}
            with patch.object(reality.time, "time", return_value=101), patch.object(
                reality.time, "monotonic", return_value=101
            ):
                reality.publish("5090fe", ("online", [row], []))
            model = reality.SNAPSHOTS["5090fe"]["models"][0]
            self.assertTrue(model["slot_partial"])
            self.assertIsNone(model["rate"])
            self.assertIsNone(reality.STORE.history(101, 102)[0]["output_delta"])
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_missing_decode_counter_suppresses_prior_measured_rate(self):
        old_store = reality.STORE
        reality.STORE = reality.FleetStore(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            def row(a, b):
                return {"id": "session", "model": "model", "allocation": "GPU 0", "state": None,
                        "slots": [{"id": 0, "state": "decoding", "request_id": 7, "generated": a},
                                  {"id": 1, "state": "decoding", "request_id": 8, **(
                                      {"generated": b} if b is not None else {})}]}
            for when, first, second in ((100, 10, 10), (101, 20, 20), (102, 30, None)):
                with patch.object(reality.time, "time", return_value=when), patch.object(
                    reality.time, "monotonic", return_value=when
                ):
                    reality.publish("5090fe", ("online", [row(first, second)], []))
                model = reality.SNAPSHOTS["5090fe"]["models"][0]
                if when == 101:
                    self.assertEqual(model["rate"], 20)
                if when == 102:
                    self.assertTrue(model["slot_partial"])
                    self.assertIsNone(model["rate"])
                    self.assertIsNone(reality.STORE.history(102, 103)[0]["output_delta"])
        finally:
            reality.STORE.close()
            reality.STORE = old_store
            reality.SNAPSHOTS.clear()

    def test_persistent_store_survives_new_connection_and_idle(self):
        with tempfile.TemporaryDirectory() as directory:
            db = pathlib.Path(directory) / "fleet.sqlite"
            old_store = reality.STORE
            try:
                reality.STORE = reality.FleetStore(db)
                with patch.object(reality.time, "time", return_value=1730000000), patch.object(
                    reality.time, "monotonic", return_value=100
                ):
                    reality.publish("5090fe", ("online", [{"id": "gpu0/session-a", "model": "real.basalt",
                        "allocation": "GPU 0", "state": "idle"}], []))
                    payload = reality.fleet_payload(60)
                self.assertEqual(payload["hosts"][0]["trend"]["models"]["5090fe:RTX 5090 GPU 0/real.basalt/unknown/gpu0/session-a"]["points"][0][1], 0)
                reality.STORE.close()
                reopened = reality.FleetStore(db)
                self.assertEqual(len(reopened.history(1729999940, 1730000001)), 1)
                reopened.close()
            finally:
                reality.STORE = old_store

    def test_request_stats_publish_and_snapshot_copy(self):
        old_store, old_requests = reality.STORE, reality.REQUESTS
        reality.STORE = reality.FleetStore(":memory:")
        reality.REQUESTS = reality.RequestTracker(":memory:")
        reality.SNAPSHOTS.clear()
        try:
            def send(t, state, count):
                slot = {"id": 0, "state": state, "request_id": "task-1", "generated": count}
                row = {"id": "session-1", "model": "model-A", "allocation": "GPU 0",
                       "fingerprint": "config-A", "state": None, "slots": [slot]}
                with patch.object(reality.time, "time", return_value=t), patch.object(
                    reality.time, "monotonic", return_value=t
                ):
                    reality.publish("5090fe", ("online", [row], []))
            send(1000, "decoding", 0)
            send(1001, "decoding", 5)
            send(1002, "idle", 6)
            with patch.object(reality.time, "time", return_value=1002), patch.object(
                reality.time, "monotonic", return_value=1002
            ):
                first = reality.fleet_payload(60)
                model = first["hosts"][0]["models"][0]
                self.assertEqual(model["state"], "idle")
                self.assertEqual(model["rate"], 0)
                self.assertEqual(model["generated_tokens"], 6)
                self.assertEqual(model["requests_completed"], 1)
                self.assertIsNotNone(model["last_run_average_tps"])
                model["model"] = "tampered"
                second = reality.fleet_payload(60)
                self.assertEqual(second["hosts"][0]["models"][0]["model"], "model-A")
        finally:
            reality.STORE.close()
            reality.REQUESTS.close()
            reality.STORE, reality.REQUESTS = old_store, old_requests


if __name__ == "__main__":
    unittest.main()
