import { test } from "node:test";
import assert from "node:assert/strict";
import { endOfZone, exitDistance, pose, stop, spacing } from "../src/routes.ts";
import { advance, demo, presets, duration, matched } from "../src/demo.ts";
for (const [name, d] of Object.entries(presets))
  test(name, () => {
    assert.equal(matched(d), name);
    for (const adaptive of [false, true]) {
      const { frames, metrics } = demo.trace(d, adaptive);
      assert.equal(frames.length, duration * 10 + 1);
      assert.deepEqual(metrics, demo.trace(d, adaptive).metrics);
      for (let i = 1; i < frames.length; i++) {
        const f = frames[i];
        for (const car of f.cars) {
          const prev = frames[i - 1].cars.find((c) => c.id === car.id);
          if (!prev) continue;
          assert.ok(car.pos >= prev.pos && car.pos - prev.pos <= 2.401);
          if (prev.pos <= stop && f.authorized !== car.lane)
            assert.ok(car.pos <= stop);
        }
      }
    }
  });
test("empty demand and unmatched input", () => {
  assert.equal(matched([0, 0, 0, 0]), undefined);
  assert.deepEqual(demo.trace([0, 0, 0, 0], true).metrics, [0, 0, 0]);
});
for (const d of [
  ...Object.values(presets),
  [1200, 1200, 1200, 1200],
  [0, 900, 100, 1],
])
  test("Exclusive reservations and matched arrivals " + d, () => {
    const runs = [demo.trace(d, false), demo.trace(d, true)];
    for (const { frames, metrics } of runs) {
      let stopped = 0,
        completed = 0,
        prev = frames[0];
      for (const f of frames) {
        const inside = f.cars.filter(
          (c) => c.pos > stop && c.pos <= endOfZone(c.turn),
        );
        assert.ok(inside.length <= 1);
        assert.equal(f.owner, inside[0]?.id ?? null);
        if (prev.approach !== f.approach) assert.equal(prev.owner, null);
        for (const lane of [0, 1, 2, 3]) {
          const line = f.cars.filter((c) => c.lane === lane && c.pos <= stop);
          line.forEach((c, i) => {
            if (i) assert.ok(line[i - 1].pos - c.pos >= spacing - 1e-7);
          });
        }
        for (const c of f.cars) {
          const last = prev.cars.find((v) => v.id === c.id);
          if (last && last.pos <= stop && c.pos > stop) {
            assert.equal(f.authorized, c.lane);
            assert.equal(f.phase, 0);
            assert.equal(prev.owner, null);
          }
        }
        completed += prev.cars.filter(
          (c) => !f.cars.some((v) => v.id === c.id),
        ).length;
        assert.equal(completed, f.passed);
        stopped += f.queue;
        prev = f;
      }
      assert.deepEqual(metrics, [
        stopped / 10 / prev.arrivals,
        stopped / 10 / duration,
        completed,
      ]);
    }
    const arrivals = runs.map((r) =>
      r.frames.flatMap((f, i) =>
        f.cars
          .filter((c) => !r.frames[i - 1]?.cars.some((v) => v.id === c.id))
          .map((c) => [i, c.lane, c.turn, c.id]),
      ),
    );
    assert.deepEqual(arrivals[0], arrivals[1]);
  });
test("All twelve routes exit on the correct right-hand lane with continuous position and heading", () => {
  const expected = {
    straight: [1, 0, 3, 2],
    left: [2, 3, 1, 0],
    right: [3, 2, 0, 1],
  };
  for (const turn of Object.keys(expected))
    for (let lane = 0; lane < 4; lane++) {
      let p = pose(lane, turn, -8);
      for (let s = -7; s <= exitDistance(turn); s++) {
        const q = pose(lane, turn, s);
        assert.ok(Math.hypot(q.x - p.x, q.y - p.y) <= 1.00001);
        assert.ok(Math.abs(q.angle - p.angle) < 4);
        p = q;
      }
      const checks = [
        p.y < 0 && p.x > 150,
        p.y > 300 && p.x < 150,
        p.x > 300 && p.y > 150,
        p.x < 0 && p.y < 150,
      ];
      assert.ok(checks[expected[turn][lane]]);
    }
});
test("Time sampling is independent of display cadence and speed", () => {
  for (const hz of [30, 60, 120])
    for (const speed of [1, 2, 4]) {
      let t = 0;
      for (let i = 0; i < (hz * 8) / speed; i++) t = advance(t, 1 / hz, speed);
      assert.ok(Math.abs(t - 8) < 1e-8);
      assert.equal(advance(t, 0, speed), t);
    }
  assert.equal(advance(119, 3, 4), 120);
  assert.equal(advance(0, 0, 1), 0);
});
