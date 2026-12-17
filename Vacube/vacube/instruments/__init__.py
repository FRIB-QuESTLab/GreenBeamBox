"""Instrument drivers and the registry used by the acquisition system.

Each driver accepts a serial port, implements read() and close(), and declares
how many channels it returns. SimulatedInstrument uses the same interface.
"""

from vacube.instruments.common import NoInstrumentReply
from vacube.instruments.lake_shore import Lakeshore218, Lakeshore331
from vacube.instruments.agilent_xgs600 import XGS600
from vacube.instruments.simulator import SimulatedInstrument

DRIVERS = {
    "lakeshore": Lakeshore218,
    "ls331": Lakeshore331,
    "xgs": XGS600,
}
