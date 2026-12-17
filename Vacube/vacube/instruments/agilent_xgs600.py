"""Read all eight pressure gauge channels from the Agilent XGS-600."""

import serial

from vacube.instruments.common import NoInstrumentReply, _NUMBER


class XGS600:
    n = 8

    def __init__(self, port):
        self.ser = serial.Serial(
            port=port,
            baudrate=9600,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=1,
        )

    def read(self):
        """Returns (values, notes). Notes hold the gauge's own words, such as
        NOCBL or OPEN, for channels that have no pressure to report."""
        for _ in range(2):
            self.ser.reset_input_buffer()
            self.ser.write(b"#000F\r")
            text = self.ser.read_until(b"\r").decode("ascii", "replace").strip()
            fields = text.lstrip(">").split(",")
            if len(fields) == self.n:
                break
        else:
            raise NoInstrumentReply("The XGS-600 is not answering")
        values, notes = [], {}
        for channel_index, field in enumerate(fields):
            field = field.strip()
            if _NUMBER.match(field):
                values.append(float(field))
            else:
                values.append(0.0)  # same as the existing logs
                notes[channel_index] = field
        return values, notes

    def close(self):
        self.ser.close()
