from backend.schemas.models import Direction, ReplayFrame, SignalColor, TurnType, VehicleTrajectory
from backend.sumo.frame_store import FrameStore


def test_store_matches_a_plain_list():
    frames = [ReplayFrame(
        time_s=i * 0.1, signals={d: SignalColor.RED for d in Direction},
        vehicles=[VehicleTrajectory(vehicle_id="v", approach=Direction.NORTH, turn=list(TurnType)[0],
                                    x_m=i / 3, y_m=-i / 7, heading_deg=i % 360)],
    ) for i in range(250)]
    store = FrameStore()
    for frame in frames:
        store.append(frame)
    assert len(store) == 250
    assert list(store) == frames
    for part in (slice(0, 100), slice(150, 250), slice(200, 300), slice(95, 105)):
        assert store[part] == frames[part]
    assert store[0] == frames[0] and store[-1] == frames[-1]
