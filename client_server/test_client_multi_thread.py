import threading
import unittest
from unittest.mock import patch

import client_multi_thread as client


class SendRequestsTest(unittest.TestCase):
    def test_sends_one_request_per_thread(self):
        num_threads = 4
        barrier = threading.Barrier(num_threads)
        worker_ids = set()
        worker_ids_lock = threading.Lock()

        def fake_send_request(request):
            with worker_ids_lock:
                worker_ids.add(threading.get_ident())
            barrier.wait(timeout=1)
            return {"ok": True, "operation": request["operation"]}

        with patch.object(client, "send_request", side_effect=fake_send_request):
            responses = client.send_requests({"operation": "market"}, num_threads)

        self.assertEqual(num_threads, len(worker_ids))
        self.assertEqual(num_threads, len(responses))
        self.assertTrue(all(response["ok"] for response in responses))

    def test_propagates_request_error_after_threads_finish(self):
        with patch.object(client, "send_request", side_effect=ConnectionError("falha")):
            with self.assertRaises(ConnectionError):
                client.send_requests({"operation": "market"}, 2)


class PositiveIntTest(unittest.TestCase):
    def test_accepts_positive_integer(self):
        self.assertEqual(3, client.positive_int("3"))

    def test_rejects_zero(self):
        with self.assertRaises(client.argparse.ArgumentTypeError):
            client.positive_int("0")


if __name__ == "__main__":
    unittest.main()
