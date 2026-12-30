"""Check the row types of the partial stubs against the real session data."""

import runpy
from types import UnionType
from typing import Literal, NotRequired, get_args, get_origin, get_type_hints

import home_world
from test_home import h, w  # noqa: F401
from test_question_sessions import PLAN, DONE

import ahead
import contracts
import plan_md


def matches(value, annotation):
    origin = get_origin(annotation)
    if origin is UnionType:
        return any(matches(value, item) for item in get_args(annotation))
    if origin is Literal:
        return value in get_args(annotation)
    if origin is NotRequired:
        return matches(value, get_args(annotation)[0])
    if origin is list:
        return isinstance(value, list) and all(matches(item, get_args(annotation)[0]) for item in value)
    if hasattr(annotation, "__required_keys__"):
        return isinstance(value, dict) and row_matches(value, annotation)
    if annotation is object:
        return True
    return isinstance(value, annotation)


def row_matches(row, row_type):
    return row_type.__required_keys__ <= row.keys() and all(
        matches(row[key], annotation) for key, annotation in get_type_hints(row_type, include_extras=True).items()
        if key in row
    )


def stub_type(module, name):
    return runpy.run_path(str(home_world.ROOT / "home" / "typings" / f"{module}.pyi"))[name]


def test_session_stub_rows_match_the_code(h, w):
    for text in (PLAN, DONE):
        for draft in ahead.draft_chunks(text):
            assert row_matches(draft, stub_type("ahead", "Draft"))
        for chunk in plan_md.parse_plan(text):
            assert row_matches(chunk, stub_type("plan_md", "Chunk"))
    mode_type = stub_type("contracts", "Mode")
    assert all(row_matches(mode, mode_type) for mode in contracts.MODES.values())
    (w.app / "plan.md").write_text(DONE)
    h.look()
    chat = h.sessions.start(h.repos["app"], 2, "ready")
    assert row_matches(h.chats.all[chat], stub_type("chats", "Chat"))
    assert row_matches(h.chats.about(chat), stub_type("chats", "About"))
