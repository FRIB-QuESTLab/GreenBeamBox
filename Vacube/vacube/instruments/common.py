"""Common exception and numeric-response format used by the serial drivers."""

import re


class NoInstrumentReply(Exception):
    """The port is open but the instrument did not answer."""


_NUMBER = re.compile(r"^[+-]?\d+(\.\d*)?([eE][+-]?\d+)?$")
