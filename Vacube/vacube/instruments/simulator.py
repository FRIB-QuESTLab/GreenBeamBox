"""Generate repeatable-looking temperature and pressure readings for demo mode."""

import math
import random
import time


class SimulatedInstrument:
    """Stand-in instruments for demo mode."""

    TEMPS = [29.0, 1.95, 4.29, 4.38, 2.94, 32.7, 5.58, 4.33]
    TEMPS_331 = [6.606, 5.513]
    PRESS = [0.24, 4.0e-7, 1.3e-7, 0.0, 1.0e-4, 0.0, 0.0, 0.0]

    def __init__(self, instrument_id):
        self.instrument_id = instrument_id
        self.n = 2 if instrument_id == "ls331" else 8

    def read(self, when=None):
        when = time.time() if when is None else when
        if self.instrument_id != "xgs":
            wave = 1 + 0.01 * math.sin(when / 900)
            return [
                round(v * wave * random.gauss(1, 0.002), 3)
                for v in (self.TEMPS if self.n == 8 else self.TEMPS_331)
            ], {}
        wave = 10 ** (0.15 * math.sin(when / 5000))
        values = [
            float(f"{v * wave * random.gauss(1, .01):.3e}") if v != 1e-4 else v for v in self.PRESS
        ]
        return values, {3: "NOCBL", 5: "OPEN", 6: "OPEN", 7: "OPEN"}

    def close(self):
        pass
