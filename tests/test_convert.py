import os
import tempfile
import unittest
import warnings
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

    def test_a_triangle_count_is_accepted_and_ignored(self):
        client = RecordingClient()
        with tempfile.TemporaryDirectory() as folder, patch.dict(rigyd._DEFAULT, client=client):
            path = os.path.join(folder, "chair.glb")
            with open(path, "wb") as fh:
                fh.write(b"glTF")
            calls = [lambda **extra: rigyd.convert(file=path, **extra),
                     lambda **extra: client.create_from_file(path, **extra)]
            with patch.object(rigyd.Job, "wait"), patch.object(rigyd.Job, "load"):
                calls.append(lambda **extra: rigyd.load_model(file=path, **extra))
                for call in calls:
                    with warnings.catch_warnings(record=True) as seen:
                        warnings.simplefilter("default")
                        call(target_triangle_count=None)
                        self.assertEqual(seen, [], "None says nothing")
                        call(target_triangle_count=50_000)
                        self.assertEqual([w.category for w in seen], [FutureWarning])
                        self.assertIn("target_triangle_count is ignored", str(seen[0].message))
                        self.assertEqual(seen[0].filename, __file__, "points at the caller")
        self.assertEqual(len(client.calls), 6)
        for _method, _path, sent in client.calls:
            self.assertEqual(sent["body"].count(b"Content-Disposition"), 1, "only the file is sent")


if __name__ == "__main__":
    unittest.main()
