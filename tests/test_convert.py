import os
import tempfile
import unittest
from unittest.mock import patch

import rigyd


class RecordingClient(rigyd.RigydClient):
    def __init__(self):
        super().__init__("https://api.example.test", "test-key")
        self.calls = []

    def _request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        return {"data": {"id": "job-1"}}


class ConvertTest(unittest.TestCase):
    def test_an_upload_sends_the_file_and_nothing_else(self):
        client = RecordingClient()
        with tempfile.TemporaryDirectory() as folder, patch.dict(rigyd._DEFAULT, client=client):
            path = os.path.join(folder, "chair.glb")
            with open(path, "wb") as fh:
                fh.write(b"glTF")
            rigyd.convert(file=path)
        method, url, sent = client.calls[0]
        self.assertEqual((method, url), ("POST", "/conversions"))
        self.assertIn(b'name="file"; filename="chair.glb"', sent["body"])
        self.assertEqual(sent["body"].count(b"Content-Disposition"), 1)

    def test_a_triangle_count_is_refused_before_anything_is_sent(self):
        client = RecordingClient()
        with tempfile.TemporaryDirectory() as folder, patch.dict(rigyd._DEFAULT, client=client):
            path = os.path.join(folder, "chair.glb")
            with open(path, "wb") as fh:
                fh.write(b"glTF")
            with patch.object(rigyd.Job, "wait"), patch.object(rigyd.Job, "load"):
                for call in (rigyd.convert, rigyd.load_model, client.create_from_file):
                    given = {} if call == client.create_from_file else {"file": path}
                    args = (path,) if call == client.create_from_file else ()
                    for count in (50_000, 0, "50000"):
                        with self.assertRaisesRegex(rigyd.RigydError, "was removed.*Nothing was uploaded or charged"):
                            call(*args, **given, target_triangle_count=count)
                    self.assertEqual(client.calls, [])
                    call(*args, **given, target_triangle_count=None)
                    self.assertEqual(len(client.calls), 1, "None is an ordinary upload")
                    self.assertEqual(client.calls.pop()[2]["body"].count(b"Content-Disposition"), 1)


if __name__ == "__main__":
    unittest.main()
