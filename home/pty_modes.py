"""The modes of a terminal in output that is dropped: a program sets them one time, at its start."""

import re

MODE = re.compile(rb"\x1b(?:(c)|([=>])|\[\?([0-9;]+)([hl]))")  # c: a full reset. = and >: the keypad, mode 66
CUT = re.compile(rb"\x1b(?:\[(?:\?[0-9;]*)?)?$")  # the start of a mode without its end
MOMENT = {1048, 2026}  # an action or a short state, not a mode to set again


def whole(data, cut):
    """The place to cut the data, so that no mode is in two parts."""
    found = CUT.search(data, max(0, cut - 32), cut)
    return found.start() if found else cut


def note(modes, dropped):
    """modes: number -> on. Takes in the changes of the dropped output, in their order."""
    for reset, keypad, numbers, how in MODE.findall(dropped):
        if reset:
            modes.clear()
        elif keypad:
            modes.pop(66, None)
            modes[66] = keypad == b"="
        else:
            # No mode has more than 4 digits. This also limits how many modes the app keeps.
            for number in (int(x) for x in numbers.split(b";") if 0 < len(x) <= 4):
                if number not in MOMENT:
                    modes.pop(number, None)
                    modes[number] = how == b"h"


def again(modes):
    """The output that sets these modes in a new terminal."""
    return b"".join(b"\x1b[?%d%s" % (number, b"h" if on else b"l") for number, on in modes.items())
