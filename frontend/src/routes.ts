// Coordinates are in plan units. North enters heading south on the west half.
export type Turn = "straight" | "left" | "right";
export const bearings = [0, 180, 90, 270];
export const stop = 102,
  spacing = 14;
const start = 119;
function arc(turn: Turn) {
  return turn === "right" ? 15 : 47;
}
export function endOfZone(turn: Turn) {
  return start + (turn === "straight" ? 62 : (Math.PI * arc(turn)) / 2) + 14;
}
export function exitDistance(turn: Turn) {
  return endOfZone(turn) + 114;
}
export function pose(lane: number, turn: Turn, distance: number) {
  let x = 134,
    y = distance,
    angle = 0;
  if (turn !== "straight" && distance > start) {
    const radius = arc(turn),
      sign = turn === "right" ? 1 : -1;
    const along = distance - start,
      theta = Math.min(Math.PI / 2, along / radius);
    const beyond = Math.max(0, along - (radius * Math.PI) / 2);
    x -= sign * (radius * (1 - Math.cos(theta)) + beyond);
    y = start + radius * Math.sin(theta);
    angle = (sign * theta * 180) / Math.PI;
  }
  const a = (bearings[lane] * Math.PI) / 180;
  return {
    x: 150 + (x - 150) * Math.cos(a) - (y - 150) * Math.sin(a),
    y: 150 + (x - 150) * Math.sin(a) + (y - 150) * Math.cos(a),
    angle: angle + bearings[lane],
  };
}
