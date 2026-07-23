import base64
import json
import os
import tempfile
import unittest
import zlib

from excalikit.unwrap import UnwrapError, element_ids, load_scene

SCENE = {
    "type": "excalidraw",
    "version": 2,
    "elements": [
        {"id": "e1", "type": "rectangle", "x": 0, "y": 0, "width": 10, "height": 10},
        {"id": "e2", "type": "text", "x": 1, "y": 1, "text": "hello"},
    ],
    "files": {"f1": {"mimeType": "image/png", "dataURL": "data:image/png;base64,AA=="}},
}


def wrap_as_svg(scene):
    """Build a .excalidraw.svg the way excalidraw does: zlib -> latin-1 bstring
    envelope -> base64 inside HTML comments."""
    compressed = zlib.compress(json.dumps(scene).encode("utf8"))
    envelope = json.dumps(
        {"version": "1", "encoding": "bstring", "compressed": True,
         "encoded": compressed.decode("latin1")}
    )
    b64 = base64.b64encode(envelope.encode("latin1")).decode("ascii")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg"><metadata>'
        f"<!-- payload-start -->{b64}<!-- payload-end -->"
        "</metadata><rect/></svg>"
    )


class TestUnwrap(unittest.TestCase):
    def _write(self, name, content):
        path = os.path.join(self.dir.name, name)
        with open(path, "w", encoding="utf8") as fh:
            fh.write(content)
        return path

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def test_plain_json_roundtrip(self):
        path = self._write("board.excalidraw", json.dumps(SCENE))
        scene = load_scene(path)
        self.assertEqual(element_ids(scene), ["e1", "e2"])
        self.assertIn("f1", scene["files"])

    def test_svg_roundtrip(self):
        path = self._write("board.excalidraw.svg", wrap_as_svg(SCENE))
        scene = load_scene(path)
        self.assertEqual(element_ids(scene), ["e1", "e2"])
        self.assertIn("f1", scene["files"])

    def test_missing_file_names_stage(self):
        with self.assertRaises(UnwrapError) as ctx:
            load_scene(os.path.join(self.dir.name, "absent.excalidraw"))
        self.assertEqual(ctx.exception.stage, "read-file")

    def test_svg_without_payload_fails_loudly_no_fallback(self):
        # An SVG with visible render paths but no payload must NOT silently
        # yield an empty scene — that is the render-path fallback the spec bans.
        path = self._write("bare.excalidraw.svg", "<svg><text>looks readable</text></svg>")
        with self.assertRaises(UnwrapError) as ctx:
            load_scene(path)
        self.assertEqual(ctx.exception.stage, "find-payload")

    def test_corrupt_base64_names_stage(self):
        path = self._write(
            "bad.excalidraw.svg",
            "<svg><!-- payload-start -->@@not-base64@@<!-- payload-end --></svg>",
        )
        with self.assertRaises(UnwrapError) as ctx:
            load_scene(path)
        self.assertEqual(ctx.exception.stage, "base64-decode")

    def test_corrupt_deflate_names_stage(self):
        envelope = json.dumps(
            {"encoding": "bstring", "compressed": True, "encoded": "notzlib"}
        )
        b64 = base64.b64encode(envelope.encode("latin1")).decode("ascii")
        path = self._write(
            "badz.excalidraw.svg",
            f"<svg><!-- payload-start -->{b64}<!-- payload-end --></svg>",
        )
        with self.assertRaises(UnwrapError) as ctx:
            load_scene(path)
        self.assertEqual(ctx.exception.stage, "inflate")

    def test_json_without_elements_fails(self):
        path = self._write("empty.excalidraw", json.dumps({"type": "excalidraw"}))
        with self.assertRaises(UnwrapError) as ctx:
            load_scene(path)
        self.assertEqual(ctx.exception.stage, "scene-parse")

    def test_files_dict_defaulted(self):
        scene = dict(SCENE)
        scene.pop("files")
        path = self._write("nofiles.excalidraw", json.dumps(scene))
        self.assertEqual(load_scene(path)["files"], {})


if __name__ == "__main__":
    unittest.main()
