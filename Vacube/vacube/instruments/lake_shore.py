"""Read temperatures from the Lake Shore 218 and 331 over serial.

These drivers send only Kelvin reading queries; they do not change instrument settings.
"""

import math
import serial

from vacube.instruments.common import NoInstrumentReply, _NUMBER


class _Lakeshore:
    """Read-only: the only command ever sent is the kelvin query, KRDG?."""

    inputs, label = (), ""

    @property
    def n(self):
        return len(self.inputs)

    def __init__(self, port):
        self.ser = serial.Serial(
            port=port, baudrate=9600, bytesize=serial.SEVENBITS, parity=serial.PARITY_ODD, timeout=2
        )

    def _channel(self, input_name):
        for _ in range(2):
            # Drop leftovers first: a late reply must never be taken as the
            # next channel's temperature.
            self.ser.reset_input_buffer()
            self.ser.write(f"{self.query}{input_name}\r\n".encode("ascii"))
            text = self.ser.readline().decode("ascii", "replace").strip()
            if _NUMBER.match(text):
                return float(text)
        return math.nan

    def read(self):
        """Returns (values, notes). One bad channel becomes nan."""
        values = []
        for input_name in self.inputs:
            values.append(self._channel(input_name))
            if len(values) >= 2 and all(math.isnan(v) for v in values[-2:]):
                raise NoInstrumentReply(f"The {self.label} is not answering")
        return values, {}

    def close(self):
        self.ser.close()


class Lakeshore218(_Lakeshore):
    inputs, label, query = "12345678", "Lake Shore 218", "KRDG?"


class Lakeshore331(_Lakeshore):
    """Set the front panel to 9600 baud."""

    inputs, label, query = "AB", "Lake Shore 331", "KRDG? "
