import io
import os
import selectors
import signal
import subprocess
import sys
import textwrap
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

from vk_parser.__main__ import options

CREDENTIALS = {"BACKEND_URL": "http://backend.test/api/v1", "PARSER_API_KEY": "fixture"}


@unittest.skipUnless(sys.platform.startswith("linux"), "container signal lifecycle is Linux-specific")
class PeriodicTests(unittest.TestCase):
    def test_interval_and_credentials(self):
        with patch.dict(os.environ, CREDENTIALS, clear=True):
            self.assertEqual(options(["periodic"]).interval_seconds, 3600)
            os.environ["VK_INTERVAL_SECONDS"] = "120"
            self.assertEqual(options(["periodic"]).interval_seconds, 120)
            self.assertEqual(options(["periodic", "--interval-seconds", "30"]).interval_seconds, 30)
            for value in ("0", "-1", "broken"):
                os.environ["VK_INTERVAL_SECONDS"] = value
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    options(["periodic"])
        with patch.dict(os.environ, {}, clear=True), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            options(["periodic"])

    def stop_at_marker(self, script):
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", textwrap.dedent(script)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env={**os.environ, **CREDENTIALS},
        )
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                self.assertTrue(selector.select(10), "runner did not reach the expected state")
            self.assertEqual(proc.stdout.readline().strip(), "ready")
            proc.send_signal(signal.SIGTERM)
            stdout, stderr = proc.communicate(timeout=5)
            self.assertEqual(proc.returncode, 0, stderr)
            return stdout, stderr
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()
            proc.stderr.close()

    def test_retry_and_stop_during_active_pass(self):
        out, err = self.stop_at_marker("""
            import asyncio, time, httpx
            from vk_parser import __main__ as cli
            failed_at = None
            async def collect(args):
                global failed_at
                if failed_at is None:
                    failed_at = time.monotonic()
                    raise httpx.ConnectError("fixture outage")
                assert time.monotonic() - failed_at >= 0.95
                try:
                    print("ready")
                    await asyncio.Event().wait()
                finally:
                    print("cleaned up")
            cli.run = collect
            raise SystemExit(cli.main(["periodic", "--interval-seconds", "1"]))
        """)
        self.assertIn("cleaned up", out)
        self.assertIn("fixture outage", err)

    def test_stop_during_wait(self):
        self.stop_at_marker("""
            from vk_parser import __main__ as cli
            async def collect(args):
                return 0
            original_sleep = cli.asyncio.sleep
            async def observe_delay(seconds):
                assert seconds == 3600
                print("ready")
                await original_sleep(seconds)
            cli.run = collect
            cli.asyncio.sleep = observe_delay
            raise SystemExit(cli.main(["periodic", "--interval-seconds", "3600"]))
        """)
