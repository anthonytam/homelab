import json
import unittest
from unittest.mock import patch

import collect
import snappy
from remote_pb2 import WriteRequest

SAMPLE = [
    "boot",
    "100 400",
    "cpu  12 2 8 300 4 0 0 0",
    "1200",
    "/dev/block/mmcblk1p9 10000 2000 8000 20% /data",
    "0",
    "0",
    "1",
    "1",
    "4100000",
    "Good",
    "Good",
    "Charging",
    "42",
    "3900000",
    "4000000",
    "500000",
    "6000000",
    "logs_ok",
]


class CollectorTest(unittest.TestCase):
    def test_targets(self):
        self.assertEqual(
            collect.targets("192.0.2.1, door=192.0.2.2,"), {"192.0.2.1": "192.0.2.1", "door": "192.0.2.2"}
        )
        self.assertEqual(collect.targets(""), {})
        for bad in [
            "192.0.2.1,door=192.0.2.1",
            "door=192.0.2.1,door=192.0.2.2",
            "192.0.2.1:5555",
            "bad name=192.0.2.1",
            "192.0.2.999",
        ]:
            with self.assertRaises(ValueError):
                collect.targets(bad)

    def test_log_filter_and_cpu(self):
        rows = SAMPLE + ["100.123 am_anr home_assistant", "unexpected private text"]
        metrics, state, logs = collect.parse(rows, {})
        self.assertNotIn("cpu_busy_ratio", metrics)
        self.assertEqual([e["event"] for e in logs], ["first_seen", "am_anr"])
        rows[2] = "cpu  22 2 8 330 4 0 0 0"
        metrics, _, logs = collect.parse(rows, state)
        self.assertEqual(logs, [])
        self.assertEqual(metrics["cpu_busy_ratio"], 0.25)

    @patch("collect.post")
    @patch("collect.poll")
    def test_direct_batches(self, poll, post):
        hosts = {"door": "192.0.2.1", "other": "192.0.2.2"}
        state = {}
        poll.side_effect = [("ok", SAMPLE), ("unreachable", [])]
        collect.scrape(hosts, state)
        metrics, logs = post.call_args_list
        self.assertEqual(metrics.args[:2], (9999, "/api/v1/metrics/write"))
        self.assertEqual(logs.args[:2], (3100, "/loki/api/v1/push"))
        self.assertTrue(json.loads(logs.args[2])["streams"])
        message = WriteRequest.FromString(snappy.decompress(metrics.args[2]))
        readings = {}
        for series in message.timeseries:
            labels = {p.name: p.value for p in series.labels}
            self.assertEqual(list(labels), sorted(labels))
            self.assertEqual(labels["job"], "bliss-tablets")
            self.assertNotIn("site", labels)
            readings[labels.get("tablet"), labels["__name__"]] = series.samples[0].value
        self.assertEqual(readings["door", "tablet_charge_target_volts"], 4.1)
        self.assertEqual(readings["other", "tablet_up"], 0)
        self.assertNotIn(("other", "tablet_battery_percent"), readings)

    def test_bad_data_does_not_break_polling(self):
        with patch("collect.poll", return_value=("ok", ["truncated"])), patch("collect.post"):
            state = {}
            collect.scrape({"door": "192.0.2.1"}, state)
            self.assertEqual(state["door"]["result"], "invalid_sample")
