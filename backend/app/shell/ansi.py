"""ANSI styling helper; color=False yields plain text (agent shell tool)."""
from __future__ import annotations

import re

_CODES = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33", "blue": "34",
          "magenta": "35", "cyan": "36", "gray": "90"}
CLEAR = "\x1b[2J\x1b[H"
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class Style:
    def __init__(self, color: bool = True) -> None:
        self.color = color

    def __call__(self, name: str, text: object) -> str:
        text = str(text)
        return f"\x1b[{_CODES[name]}m{text}\x1b[0m" if self.color else text

    def red(self, t: object) -> str: return self("red", t)
    def green(self, t: object) -> str: return self("green", t)
    def yellow(self, t: object) -> str: return self("yellow", t)
    def cyan(self, t: object) -> str: return self("cyan", t)
    def dim(self, t: object) -> str: return self("dim", t)
    def bold(self, t: object) -> str: return self("bold", t)
    def magenta(self, t: object) -> str: return self("magenta", t)
    def gray(self, t: object) -> str: return self("gray", t)
    def blue(self, t: object) -> str: return self("blue", t)


def clean_input(text: str) -> str:
    """Drop ANSI escapes and control characters (tabs become spaces)."""
    return _CTRL.sub("", _ANSI.sub("", text.replace("\t", " ")))
