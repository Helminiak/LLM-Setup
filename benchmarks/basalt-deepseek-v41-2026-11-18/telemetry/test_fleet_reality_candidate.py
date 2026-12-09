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


if __name__ == "__main__":
    unittest.main()
