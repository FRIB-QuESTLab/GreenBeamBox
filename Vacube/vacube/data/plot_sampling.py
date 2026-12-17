"""Keep plots responsive without dropping peaks or connecting missing readings."""

import math

import numpy as np

# Preserve the V4 gap policy: five minutes always breaks a line.
GAP_S = 300


def find_time_gaps(timestamps):
    """Return the indices immediately before each break in recording."""
    time_steps = np.diff(timestamps)
    if len(time_steps) == 0:
        return np.empty(0, int)

    previous_steps = np.concatenate([[0], time_steps[:-1]])
    next_steps = np.concatenate([time_steps[1:], [0]])
    typical_steps = np.maximum(np.maximum(previous_steps, next_steps), 4)
    return np.flatnonzero((time_steps > 2.5 * typical_steps) | (time_steps > GAP_S))


def isolated_readings(timestamps, readings):
    """Find readings with no neighboring point to draw a line to."""
    valid = np.isfinite(readings)
    connected = valid[:-1] & valid[1:]
    connected[find_time_gaps(timestamps)] = False

    has_neighbor = np.zeros(len(readings), bool)
    has_neighbor[:-1] |= connected
    has_neighbor[1:] |= connected
    isolated = valid & ~has_neighbor
    return timestamps[isolated], readings[isolated]


def reduce_plot_points(timestamps, readings, bins=1200):
    """Keep the extremes of each group of points and preserve missing-data gaps.

    This only reduces the points drawn on screen. Raw logs and CSV exports
    retain the full set of measurements.
    """
    point_count = len(timestamps)
    if point_count == 0:
        return timestamps, readings

    gaps = find_time_gaps(timestamps)
    if point_count > 2 * bins:
        # Group adjacent readings into equal-sized rows. Pad the last row
        # with NaN (not a number) so NumPy can reshape the array.
        points_per_bin = math.ceil(point_count / bins)
        padding = -point_count % points_per_bin
        groups = np.append(readings, np.full(padding, np.nan))
        groups = groups.reshape(-1, points_per_bin)
        group_start = np.arange(len(groups)) * points_per_bin

        # Find each group's minimum and maximum in the original array.
        minimum = group_start + np.argmin(np.where(np.isnan(groups), np.inf, groups), axis=1)
        maximum = group_start + np.argmax(np.where(np.isnan(groups), -np.inf, groups), axis=1)

        # Also keep the edges of each stretch of missing readings.
        missing = np.isnan(readings)
        first_missing = np.flatnonzero(missing & ~np.concatenate([[False], missing[:-1]]))
        last_missing = np.flatnonzero(missing & ~np.concatenate([missing[1:], [False]]))
        keep = np.unique(
            np.concatenate(
                [
                    minimum,
                    maximum,
                    gaps,
                    gaps + 1,
                    first_missing - 1,
                    first_missing,
                    last_missing,
                    last_missing + 1,
                    [0, point_count - 1],
                ]
            )
        )
        keep = keep[(keep >= 0) & (keep < point_count)]
    else:
        keep = np.arange(point_count)

    plot_times = timestamps[keep]
    plot_readings = readings[keep]
    if len(gaps):
        # NaN tells the plotting library not to draw across a recording gap.
        insert_at = np.searchsorted(keep, gaps) + 1
        midpoint = (timestamps[gaps] + timestamps[gaps + 1]) / 2
        plot_times = np.insert(plot_times, insert_at, midpoint)
        plot_readings = np.insert(plot_readings, insert_at, np.nan)
    return plot_times, plot_readings
