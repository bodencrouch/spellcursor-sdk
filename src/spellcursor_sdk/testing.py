# Copyright (C) 2026 Boden Crouch
# SPDX-License-Identifier: MIT

"""Reusable contract test helper for verifying third-party ``TrajectoryPlanner`` implementations."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
import random

from .trajectory import (
    MAX_DURATION_S,
    MAX_SAMPLES,
    MIN_DURATION_S,
    MotionRequest,
    Point,
    ScreenBounds,
    TimedPoint,
    Trajectory,
    TrajectoryPlanner,
)


def assert_valid_planner(
    planner: TrajectoryPlanner,
    *,
    trials: int = 25,
    seed: int = 0,
) -> None:
    """Verify that ``planner`` satisfies the ``TrajectoryPlanner`` contract."""
    if not callable(getattr(planner, "plan", None)):
        raise AssertionError("planner must define a callable plan(request) method")

    bounds = ScreenBounds(-1920, -1080, 1920, 1080)
    stationary = MotionRequest(Point(10, 20), Point(10, 20), bounds, duration_s=0.2)
    min_dur = MotionRequest(Point(0, 0), Point(400, 300), bounds, duration_s=MIN_DURATION_S)
    max_dur = MotionRequest(Point(-500, -300), Point(500, 300), bounds, duration_s=MAX_DURATION_S, sample_interval_s=0.001)

    requests: list[MotionRequest] = [stationary, min_dur, max_dur]
    rng = random.Random(seed)
    for _ in range(max(1, trials)):
        start = Point(rng.uniform(-1920, 1920), rng.uniform(-1080, 1080))
        end = Point(rng.uniform(-1920, 1920), rng.uniform(-1080, 1080))
        duration = rng.uniform(MIN_DURATION_S, 2.5)
        interval = rng.uniform(0.005, 0.05)
        requests.append(MotionRequest(start, end, bounds, duration_s=duration, sample_interval_s=interval))

    for req in requests:
        traj = planner.plan(req)
        assert isinstance(traj, Trajectory)
        assert traj.request == req
        assert 2 <= len(traj.samples) <= MAX_SAMPLES
        assert traj.samples[0] == TimedPoint(0.0, req.start)
        assert traj.samples[-1] == TimedPoint(req.duration_s, req.end)
        for prev, curr in zip(traj.samples, traj.samples[1:]):
            assert prev.at_s < curr.at_s
            assert req.bounds.contains(curr.position)

    try:
        traj.samples = ()  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("Trajectory must be frozen")


__all__ = ["assert_valid_planner"]
