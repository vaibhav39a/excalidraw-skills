"""Read Excalidraw scenes from both file forms through one entry point.

`.excalidraw` is plain scene JSON. `.excalidraw.svg` buries the same scene three
layers deep behind the SVG render paths:

    <!-- payload-start --> base64 <!-- payload-end -->
        -> JSON envelope {"encoding": "bstring", "compressed": true, "encoded": ...}
           (decoded as latin-1: the envelope holds raw bytes in a JSON string)
        -> zlib inflate (wbits 15)
        -> scene JSON {"elements": [...], "files": {...}, ...}

Failure is loud by contract: UnwrapError names the stage that failed, and there
is NO fallback to reading the SVG render paths — a document produced from render
paths would look plausible and be structurally blind.
"""

from __future__ import annotations

import base64
import json
import re
import zlib

PAYLOAD_RE = re.compile(r"<!--\s*payload-start\s*-->(.*?)<!--\s*payload-end", re.S)

STAGES = (
    "read-file",
    "find-payload",
    "base64-decode",
    "envelope-parse",
    "inflate",
    "scene-parse",
)


class UnwrapError(Exception):
    """Names the failing stage so a caller can report exactly where the chain broke."""

    def __init__(self, stage, detail):
        assert stage in STAGES
        self.stage = stage
        self.detail = detail
        super().__init__(f"unwrap failed at stage {stage!r}: {detail}")


def _scene_from_svg(text):
    m = PAYLOAD_RE.search(text)
    if not m:
        raise UnwrapError("find-payload", "no payload-start/payload-end markers in SVG")
    try:
        raw = base64.b64decode(m.group(1).strip(), validate=True)
    except Exception as exc:
        raise UnwrapError("base64-decode", str(exc))
    try:
        envelope = json.loads(raw.decode("latin1"))
    except Exception as exc:
        raise UnwrapError("envelope-parse", str(exc))
    encoded = envelope.get("encoded")
    if not isinstance(encoded, str):
        raise UnwrapError("envelope-parse", "envelope has no 'encoded' string")
    if envelope.get("compressed"):
        try:
            payload = zlib.decompress(encoded.encode("latin1"), 15)
        except Exception as exc:
            raise UnwrapError("inflate", str(exc))
    else:
        payload = encoded.encode("latin1")
    try:
        return json.loads(payload.decode("utf8"))
    except Exception as exc:
        raise UnwrapError("scene-parse", str(exc))


def load_scene(path):
    """Load a scene dict from `.excalidraw` or `.excalidraw.svg`.

    Returns the scene JSON with its `elements` list and `files` dict intact —
    image elements reference `files` by fileId, and downstream crops need those
    entries carried through.
    """
    try:
        with open(path, encoding="utf8") as fh:
            text = fh.read()
    except OSError as exc:
        raise UnwrapError("read-file", str(exc))

    if path.endswith(".svg") or text.lstrip().startswith("<"):
        scene = _scene_from_svg(text)
    else:
        try:
            scene = json.loads(text)
        except Exception as exc:
            raise UnwrapError("scene-parse", str(exc))

    if not isinstance(scene.get("elements"), list):
        raise UnwrapError("scene-parse", "scene has no elements list")
    scene.setdefault("files", {})
    return scene


def element_ids(scene):
    return [el["id"] for el in scene["elements"]]


def live_elements(scene):
    """Elements excluding soft-deleted ones (isDeleted stays in the file)."""
    return [el for el in scene["elements"] if not el.get("isDeleted")]
