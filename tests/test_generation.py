"""Text and image inputs against a local HTTP server that answers like the API:
generation at /compositions/generate, 405 at the retired /conversions/generate."""

import io
import json
import os
import tempfile
import threading
import unittest
import zipfile
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import rigyd

TASK = "push the chair to a table"


def running(stage, progress):
    return {"id": "composition-1", "conversion_job_id": None,
            "workflow": {"status": "running", "stage": stage, "progress": progress}}


class GenerationTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.requests = []
        self.compositions = [running("prototype_generation", 40),
                             dict(running("converting", 60), conversion_job_id="conversion-1")]
        self.jobs = [{"id": "conversion-1", "status": "running", "stage": "materials", "progress": 40},
                     {"id": "conversion-1", "status": "completed", "stage": "done", "progress": 100}]
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("mjcf/chair/chair.xml", "<mujoco/>")
        test, package = self, archive.getvalue()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                test.requests.append((self.path, self.headers, body))
                if self.path == "/api/compositions/generate":
                    self.reply(202, {"data": running("composing", 5)})
                else:
                    self.reply(405, {"error": {"message": "Method Not Allowed"}})

            def do_GET(self):
                test.requests.append((self.path, self.headers, b""))
                if self.path == "/api/compositions/composition-1":
                    self.reply(200, {"data": test.next(test.compositions)})
                elif self.path == "/api/conversions/conversion-1":
                    self.reply(200, {"data": test.next(test.jobs)})
                elif self.path == "/api/conversions/conversion-1/result?format=mjcf":
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(package)
                else:
                    self.reply(404, {"error": "not found"})

            def reply(self, status, data):
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        client = rigyd.RigydClient(f"http://127.0.0.1:{server.server_port}/api", "test-key")
        default_client = patch.dict(rigyd._DEFAULT, client=client)
        default_client.start()
        self.addCleanup(default_client.stop)

    @staticmethod
    def next(answers):
        return answers.pop(0) if len(answers) > 1 else answers[0]

    def images(self, count):
        paths = []
        for index in range(count):
            paths.append(os.path.join(self.folder, f"view{index}.png"))
            with open(paths[-1], "wb") as fh:
                fh.write(f"image{index}".encode())
        return paths

    def test_text_is_followed_from_generation_to_the_mjcf_package(self):
        job = rigyd.convert(prompt="a wooden chair", robot_task=TASK)
        self.assertEqual(self.requests[0][0], "/api/compositions/generate")
        self.assertEqual(json.loads(self.requests[0][2]),
                         {"prompt": "a wooden chair", "robot_task": TASK, "auto_submit": True})
        self.assertEqual((job.id, job.composition_id, job.status), (None, "composition-1", "running"))

        seen = []
        job.wait(on_progress=lambda j: seen.append((j.id, j.stage, j.progress)), interval=0)
        self.assertEqual(seen, [(None, "prototype_generation", 18), ("conversion-1", None, 45),
                                ("conversion-1", "materials", 67), ("conversion-1", "done", 100)])
        xml = job.download(fmt="mjcf", dest=os.path.join(self.folder, "out"))
        self.assertEqual(os.path.basename(xml), "chair.xml")

    def test_one_and_four_images_are_sent_with_prompt_and_task(self):
        for count in (1, 4):
            self.requests.clear()
            job = rigyd.convert(images=self.images(count), prompt="a wooden chair", robot_task=TASK)
            self.assertEqual(job.composition_id, "composition-1")
            path, headers, body = self.requests[0]
            self.assertEqual(path, "/api/compositions/generate")
            parts = list(BytesParser(policy=default).parsebytes(
                f"Content-Type: {headers['Content-Type']}\r\n\r\n".encode() + body).iter_parts())
            name = lambda part: part.get_param("name", header="content-disposition")
            self.assertEqual({name(p): p.get_payload(decode=True) for p in parts if not p.get_filename()},
                             {"prompt": b"a wooden chair", "robot_task": TASK.encode(), "auto_submit": b"true"})
            self.assertEqual([(name(p), p.get_payload(decode=True)) for p in parts if p.get_filename()],
                             [("images[]", f"image{index}".encode()) for index in range(count)])

    def test_missing_or_mixed_inputs_are_refused_before_any_request(self):
        for inputs, message in (
            ({"prompt": "a chair"}, "robot_task="),
            ({"images": self.images(1)}, "prompt="),
            ({"images": self.images(1), "prompt": "a chair"}, "robot_task="),
            ({"images": self.images(2), "prompt": "a chair", "robot_task": TASK}, "exactly 1 image, or 4"),
            ({"file": "chair.glb", "prompt": "a chair"}, "file= takes no"),
            ({"robot_task": TASK}, "Provide file="),
            ({}, "Provide file="),
        ):
            with self.assertRaisesRegex(rigyd.RigydError, message):
                rigyd.convert(**inputs)
        self.assertEqual(self.requests, [])

    def test_a_generation_that_ends_without_a_conversion_is_an_error(self):
        for workflow, message in (
            ({"status": "failed", "error": "The prototype could not be built"}, "could not be built"),
            ({"status": "cancelled"}, "cancelled"),
            ({"status": "ready"}, "without a conversion"),
        ):
            self.compositions = [{"id": "composition-1", "conversion_job_id": None, "workflow": workflow}]
            with self.assertRaisesRegex(rigyd.RigydError, message):
                rigyd.convert(prompt="a chair", robot_task=TASK).wait(interval=0)


if __name__ == "__main__":
    unittest.main()
