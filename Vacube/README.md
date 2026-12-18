# Vacube

Temperature and vacuum pressure monitoring for the QuEST lab at MSU/FRIB.

## v0.2.20 — Pressure labels and startup order

Pressure axes use round values that fit, so their numbers are always drawn. Temperature labels no longer overlap on small windows. Automatic recording starts after the main window has opened and the splash has closed.

## v0.2.19 — Inter typography

Inter is preferred for the interface, plot axes and proportional numerical readings. The clock retains its fixed-width font.

## v0.2.18 — Compact temperature axes

Dashboard temperature plots reserve 34 pixels for the Y-axis instead of 48. Pressure and enlarged plot margins are unchanged to retain room for longer labels.

## v0.2.17 — Edge-to-edge toolbar

The navigation toolbar spans the window width with square edges and retained control padding. Dashboard colors are unchanged.

## v0.2.16 — Neutral header, original dashboard

Both header rows retain neutral backgrounds; the original blue-gray dashboard palette is restored below the toolbar.

## v0.2.15 — Unified neutral backgrounds

The dashboard page, header, toolbar and plot cards use neutral grayscale surfaces in both themes. Data series and status accents remain unchanged.

## v0.2.14 — Neutral header

Neutral grayscale header and toolbar surfaces in both themes; plot colors and status accents are unchanged.

## v0.2.13 — Continuous laser sweep

The laser makes one linear 1.2-second sweep after dashboard initialization, independent of loading milestones. The existing logo fade and dashboard crossfade are retained.

## v0.2.12 — Startup crossfade

The splash fades in over 320 ms, then crossfades into the dashboard over 480 ms after the laser completes. Plot enlargement is unchanged.

## v0.2.11 — Splash polish

Broad cosine-feathered backdrop and continuous vector paths at lettering corners.

## v0.2.10 — Splash refinement

Use Start_Monitor.vbs or Start_Demo.vbs for a console-free launch. The splash captures and softly blurs the desktop behind the vector logo. The capture is static and is not saved. The batch launchers remain available for diagnostics.

## v0.2.9 — Transparent vector startup and widget parenting

Laser transitions use a 33 ms repaint timer. Plot labels and recording buttons are parented before visibility changes to avoid stray top-level windows.

## v0.2.8 — Startup splash

QuEST-inspired wordmark and stage-based laser progress at startup only.

## v0.2.7 — Editable channel names

Double-click a single channel title to rename it. Enter or leaving the field saves; Escape cancels. Fixed instrument/input identifiers remain visible. Names are local display aliases, not hardware settings.

## v0.2.5 — Recording safety and usability

Real recording requires explicit confirmation of an existing writable log root in Settings, including for previously saved settings. Demo remains isolated. The toolbar identifies the destination; combined plots have a color key, pressure plots are line-only, and demo mode has a prominent warning. Existing emergency recovery of unsaved readings remains enabled and reported.

## v0.2.4 — Denser Y-axis labels

Y axes target at least four major scale marks, including narrow pressure ranges.

## v0.2.3 — Time range sliders

A compact scientific monitoring dashboard. The measurement commands and
existing log format are unchanged. This preview is for evaluation, not
yet a validated replacement for the existing lab software.

The hour slider selects 1–24 hours; the day slider selects 2–7 days.
Moving either selects a live window ending now. The date picker opens a
historical calendar day. Back to live restores the last live duration.

## Typography

Install Inter (Regular, Medium, SemiBold and Bold) from https://rsms.me/inter/ .
Restart Vacube after installing. If Inter is unavailable, Vacube uses installed
system fonts instead. The clock retains its fixed-width font. Publication exports
retain their existing typography.

## Start here (Windows)

1. Extract the entire ZIP. Open the extracted **Vacube** folder.
2. Double-click **Start_Demo.vbs**. It uses simulated data, not the instruments.
3. If the demo does not open, run **Setup_Windows.bat** once, then try again.
   Python 3.10 or newer must be installed.

| File | What it does |
|---|---|
| Start_Demo.bat | Open the demo with synthetic readings |
| Start_Monitor.bat | Open the actual monitor |
| Setup_Windows.bat | Install Python packages in a local Vacube environment |
| Run_Tests.bat | Run automated checks |
| Build_Windows_App.bat | Create an executable in `dist/Vacube.exe` |
| run_vacube.py | Start the program directly with Python |
| DEVELOPER_GUIDE.md | Learn where to edit the code |

These scripts can reuse an existing QuEST Python environment. The setup
script creates a separate Vacube environment under Local AppData, outside
OneDrive. Nothing needs to be installed into the global Python environment.

### Using the monitor

- The default split screen shows all channels at once; choose Temperature or
  Pressure for a larger view of that kind.
- Each sensor tile shows its current reading, source, and recent/stale/no-data
  state. **Recent describes sample age, not a safe operating condition.**
- Use Y limits to reveal the optional shared scaling controls. The combined
  plots remain available for comparison.
- Dark and light themes can be selected in Settings.
- Scroll to zoom or drag to move through time. Double-click to enlarge a plot.
  Press Esc to close the enlarged plot.
- The top time controls change the range for all plots.
- In Settings, change sensor names, visibility, log folder and COM ports.
- In an enlarged plot, use Save to export a figure or full-resolution CSV.

### Before recording real data

Use demo mode first. Coordinate hardware testing with the lab team.
Close any other software using the same serial ports. Select the actual
log folder and confirm COM ports in Settings. Ports are unassigned on a fresh installation. The monitor defaults to view-only.
Choose the correct ports and log folder in Settings before enabling recording.
The 331 driver assumes serial communication at 9600 baud.

Compare readings to the instruments' front panels before relying on the app.
Use **View only** on computers that should never record from hardware.
The app is a monitor and logger, not an interlock or safety controller.

| Instrument | Channels | Existing folder |
|---|---:|---|
| Lake Shore 218 | 8 temperatures | lakeshore_218 |
| Lake Shore 331 | 2 temperatures (A/B) | lakeshore_331 |
| Agilent XGS-600 | 8 pressure channels | agilent_xgs_600 |
| MKS 902B / 925 | Historical pressure logs only | mks_902b / mks_925 |

Daily text log names and columns are unchanged from V4. Demo logs are isolated
in the Vacube application data folder and regenerated on each demo launch.
Settings, crash logs and rescued readings live in `%APPDATA%\Vacube`.
If you previously configured Vacube, your saved settings take precedence over new defaults.
If you previously configured GreenBeamMonitor, recheck your settings here;
they are not automatically migrated.

### Build a Windows app

Run **Build_Windows_App.bat** after setup. Copy the resulting
`dist\Vacube.exe` to the target computer. It is intended to run without Python
installed there. The executable is not digitally signed. The Windows build
and instrument connections still need validation on the actual lab computer.
