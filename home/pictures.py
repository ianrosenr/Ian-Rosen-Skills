"""The images that the owner pastes in a chat: their checks and their files. The files are in the folder of the app, never in a repo, so no agent commits one.

The limits come from the documentation, read on 2026-12-28:
- Claude: PNG, JPEG, GIF and WebP. One image has at most 10 MB as base64 text, which is 7.5 MB as a file. More than 20 images make other limits smaller.
  platform.claude.com/docs/en/build-with-claude/vision
- Claude Code: a full request, with the conversation, has at most 32 MB. It makes an image with too many pixels smaller by itself. code.claude.com/docs/en/errors
- Codex: the same 4 types, and 512 MB for a request. developers.openai.com/api/docs/guides/images-vision
"""

import base64
import re
import shutil
import uuid

TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
LIMITS = {"types": list(TYPES.values()), "one": 7_500_000, "all": 20_000_000, "many": 20}  # bytes of one image, bytes of all images of a message (27 MB as base64), and their number
NAME = re.compile(r"[0-9a-f-]{36}\.(png|jpg|gif|webp)")


def suffix(data):
    """The type from the first bytes: the browser only knows the type that the name of the file says."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    return ".webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else ""


def read(texts):
    """The bytes of each image of a message. texts: base64."""
    if len(texts) > LIMITS["many"]:
        raise ValueError(f"A message can have at most {LIMITS['many']} images")
    images = [base64.b64decode(x) for x in texts]
    if not all(suffix(x) for x in images):
        raise ValueError("This is not a PNG, JPEG, GIF or WebP image")
    if any(len(x) > LIMITS["one"] for x in images):
        raise ValueError(f"The image is too large. The limit is {LIMITS['one'] / 1e6:g} MB")
    if sum(map(len, images)) > LIMITS["all"]:
        raise ValueError(f"The images of one message are too large. The limit is {LIMITS['all'] / 1e6:g} MB for all of them")
    return images


def save(folder, images):
    """Return the files."""
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    files = [folder / f"{uuid.uuid4()}{suffix(x)}" for x in images]
    for file, data in zip(files, images, strict=True):
        file.write_bytes(data)
    return files


def load(folder, name):
    """The bytes and the type of one image, for the window."""
    if not NAME.fullmatch(name) or not (folder / name).is_file():
        raise ValueError("This image is deleted")
    return (folder / name).read_bytes(), TYPES[(folder / name).suffix]


def as_text(file):
    return base64.b64encode(file.read_bytes()).decode()


def delete(folder):
    shutil.rmtree(folder, ignore_errors=True)
