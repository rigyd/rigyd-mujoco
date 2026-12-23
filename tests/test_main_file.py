"""Which file of a result package `download()` hands back."""
import os
import tempfile
import unittest
import zipfile

from rigyd.cache import unzip_and_find


class MainFile(unittest.TestCase):
    def opened(self, *names, fmt="mjcf"):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "r.zip")
            with zipfile.ZipFile(path, "w") as zf:
                for name in names:
                    zf.writestr(name, "<mujoco/>")
            return os.path.basename(unzip_and_find(path, os.path.join(folder, "out"), fmt))

    def test_the_scene_file_is_opened_whatever_the_name_is_long(self):
        for name in ("mug", "chair", "round_side_table"):
            self.assertEqual(self.opened(f"mjcf/{name}.xml", f"mjcf/{name}_scene.xml"), f"{name}_scene.xml")

    def test_a_package_from_before_the_scene_file(self):
        self.assertEqual(self.opened("mjcf/chair/chair.xml"), "chair.xml")
        # An asset that is itself called a scene is not one of ours.
        self.assertEqual(self.opened("mjcf/film_scene.xml"), "film_scene.xml")

    def test_the_usd_is_untouched(self):
        self.assertEqual(self.opened("usd/chair.usd", "usd/payloads/chair_base.usd", fmt="usd"), "chair.usd")


if __name__ == "__main__":
    unittest.main()
