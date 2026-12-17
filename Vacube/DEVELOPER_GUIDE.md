# Working on Vacube

## Where everything is

```
Vacube/
    run_vacube.py                Starts the program
    vacube/
        application.py           Startup, demo, application log
        configuration.py         Instrument definitions, default settings
        instruments/
            lake_shore.py         218 and 331 serial temperature commands
            agilent_xgs600.py     XGS-600 serial pressure commands
            simulator.py         Fake measurements for testing
            common.py            Shared response parsing and exception
            __init__.py           Driver registry
        data/
            recording.py         Read instruments and save measurements
            log_files.py         Parse and update daily files
            log_reader.py        Read data on a background thread
            plot_sampling.py     Reduce drawing points, preserve spikes/gaps
        interface/
            main_window.py       Main window and application controls
            instrument_status.py Record/stop and instrument status
            plot_panel.py        Arrange sensor plots into a grid
            sensor_plot.py       One plot and its zoom state
            enlarged_plot.py     Double-click expanded view
            plot_interaction.py  Mouse events and crosshair
            plot_axes.py         Format time and measurement axes
            axis_limits.py       Y-axis limit controls
            settings_dialog.py   Settings window
            shared_widgets.py    Common labels, formatting and channel model
            theme.py             Colors and appearance
        exports/
            plot_export.py       PDF, SVG, PNG and CSV exports
    assets/                      App icon
    tests/                       Automated verification
    scripts/                     Windows launcher helper
```

## How the program works

Start at `run_vacube.py`, which calls `main()` in `application.py`.
The main window creates two kinds of background work:

1. **Recording:** instrument driver → `MeasurementRecorder` → daily text file.
2. **Display:** daily text file → `LogReader` → snapshot → sensor plots.

An instrument driver only knows how to communicate with its instrument.
It does not know about the GUI or the file format. A recorder controls when
to read it and where to put its readings. The log reader reads only new bytes
of each file when it grows. The plotting layer reduces the number of drawing
points as necessary; it does not delete readings from the actual log files.

A snapshot holds the historical arrays, latest readings and any reading errors.
Each instrument is identified by a stable string ID, such as `lakeshore`.
A channel is identified by that ID plus the zero-based channel index,
such as `lakeshore:0` for the first input.

## Common edits

- Change colors and spacing: `interface/theme.py`.
- Change plot behavior: `interface/sensor_plot.py` or `plot_interaction.py`.
- Change the window layout: `interface/main_window.py` and `plot_panel.py`.
- Change default channel names or instrument ports: `configuration.py`.
  Existing user settings override defaults.
- Add a similar instrument: define its ID, units, channel list and log
  subfolder in `configuration.py`; write its driver in `instruments/`;
  register the driver in `instruments/__init__.py`. Drivers expose
  `read()` (returns values and notes), `close()`, and `n` (channel count).
  Check log parsing and any instrument-specific UI assumptions, then add tests.
  Other measurement types besides temperature and pressure will require
  additional changes to the interface and units/limits.

## Tests during development

Double-click `Run_Tests.bat` or run these from the project folder with the
Python environment that has the requirements installed:

```powershell
$python = "$env:LOCALAPPDATA\QuEST-venv\Scripts\python.exe"
& $python -m pytest -q
& $python .\run_vacube.py --demo
```

If you ran Setup_Windows.bat, replace QuEST-venv with Vacube-venv.

To test just one subsystem:
```powershell
& $python -m pytest tests/test_measurements_and_recording.py -q
& $python -m pytest tests/test_interface_and_exports.py -q
```

The test suite uses fake serial replies, temporary logs, and an offscreen
Qt window. It checks data parsing, recovery, plotting, CSV/figure exports
and GUI interactions, including crosshair responsiveness. It cannot prove
that a real instrument is correctly configured or that multi-day acquisition
is reliable. Test those separately on the lab PC with the lab team.

## Important behavior retained from V4

- The local wall-clock time format and instrument log paths remain compatible.
- Pressure zero and temperature values outside the existing valid range
  are treated as missing when displayed. The original raw log values are kept.
- A time break over five minutes always splits a plotted line. That assumption
  may need adjustment if a future instrument logs less frequently.
- Partial log lines wait for the next read before parsing.
- The recorder attempts to save temporarily buffered data in the local
  application folder if the main log folder is unavailable when stopped.
  Long network stalls and abrupt process termination still require testing.
- The Lake Shore drivers only send temperature queries, not heater or
  setpoint changes.

Keep changes small. Test the demo and automated suite before changing the
live acquisition code.
