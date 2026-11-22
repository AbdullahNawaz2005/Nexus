import { useId } from "react";
import type { Frame } from "./demo";
import { bearings, pose, stop } from "./routes";
import { compass } from "./live";
import { projectVehicle, type ReplaySample } from "./replay";
export function Junction({
  frame,
  poster = false,
  frac = 0,
  next,
  recorded,
  real = false,
}: {
  frame?: Frame;
  poster?: boolean;
  frac?: number;
  next?: Frame;
  recorded?: ReplaySample;
  real?: boolean;
}) {
  const id = useId(),
    active = frame?.cars.find((c) => c.id === frame.owner);
  const following = new Map(recorded?.next?.vehicles.map(car => [car.vehicle_id, car]));
  const red = "#fb7b70", amber = "#efbc61", green = "#8ce0ac";
  const vehicles = recorded ? recorded.frame.vehicles.map(car => ({
    ...projectVehicle(car, following.get(car.vehicle_id), recorded.fraction,
      (recorded.next?.time_s ?? recorded.frame.time_s) - recorded.frame.time_s),
    id: car.vehicle_id, palette: car.vehicle_id.charCodeAt(car.vehicle_id.length - 1) % 4,
    label: car.approach + " " + car.turn,
  })).filter(car => car.x >= -12 && car.x <= 312 && car.y >= -12 && car.y <= 312) :
    frame?.cars.map((car) => {
      const after = next?.cars.find((item) => item.id === car.id);
      const blend = after?.state === "queued" ? 1 - (1 - frac) ** 2 : car.state === "queued" ? frac * frac : frac;
      const interpolated = car.pos + (after ? after.pos - car.pos : 0) * blend;
      const position = car.pos <= stop && frame.authorized !== car.lane ? Math.min(stop, interpolated) : interpolated;
      return { ...pose(car.lane, car.turn, position), id: car.id, palette: car.id % 4, label: undefined };
    }) ?? [];
  return (
    <svg
      viewBox="0 0 300 300"
      role="img"
      className={"junction " + (poster ? "poster" : "") + (real ? " recorded-junction" : "")}
      aria-label={real ? "SUMO junction plan, focused on the intersection" : "Right-hand traffic demo plan"}
    >
      <svg width="300" height="300" overflow="hidden">
        <defs>
          <pattern id={id} width="10" height="10" patternUnits="userSpaceOnUse">
            <path
              d="M10 0H0V10"
              stroke="#747a78"
              opacity=".09"
              fill="none"
              strokeWidth=".55"
            />
          </pattern>
        </defs>
        <rect width="300" height="300" fill="#f1f2f1" />
        <rect width="300" height="300" fill={"url(#" + id + ")"} />
        <path
          d={real
            ? "M135.6 0H164.4V117.6Q164.4 135.6 182.4 135.6H300V164.4H182.4Q164.4 164.4 164.4 182.4V300H135.6V182.4Q135.6 164.4 117.6 164.4H0V135.6H117.6Q135.6 135.6 135.6 117.6Z"
            : "M119 0H181V105Q181 119 195 119H300V181H195Q181 181 181 195V300H119V195Q119 181 105 181H0V119H105Q119 119 119 105Z"}
          fill="#47494b"
          stroke="#88898a"
          strokeWidth="1.2"
        />
        {bearings.map((b, i) => {
          const recordedColor = recorded?.frame.signals[compass[i]];
          const light = real ? recordedColor === "green" ? 2 : recordedColor === "amber" ? 1 : 0
            : frame?.authorized === i ? 2 : frame?.phase === 1 && frame.approach === i ? 1 : 0;
          return (
          <g key={b} transform={"rotate(" + b + " 150 150)"}>
            <path
              d={real ? "M129 0V112Q129 129 112 129H0 M125 0V108Q125 125 108 125H0"
                : "M110 0V95Q110 110 95 110H0 M106 0V91Q106 106 91 106H0"}
              stroke="#afb3b1"
              fill="none"
              strokeWidth=".65"
            />
            <path d={real ? "M149 0V116M151 0V116" : "M149 0V110M151 0V110"} stroke="#c5b693" strokeWidth=".8" />
            <path d={real ? "M136 115H149" : "M122 108H146"} stroke="#ededeb" strokeWidth="2" />
            <path
              d={real ? "M142.8 71v13m-3-4 3 4 3-4 M157.2 76v-13m-3 4 3-4 3 4"
                : "M134 71v13m-3-4 3 4 3-4 M166 76v-13m-3 4 3-4 3 4"}
              stroke="#b5b6b5"
              strokeWidth="1"
              fill="none"
            />
            {!real && Array.from({ length: 9 }, (_, j) => (
              <rect
                key={j}
                x={122 + j * 6.6}
                y="114"
                width="3.4"
                height="4"
                fill="#c0c0bd"
              />
            ))}
            <rect
              x="106"
              y="92"
              width="7"
              height="17"
              rx="2"
              fill="#171819"
              stroke="#929396"
              strokeWidth=".5"
            />
            {[red, amber, green].map((color, j) => (
              <circle
                key={j}
                cx="109.5"
                cy={95.5 + j * 5}
                r="1.85"
                fill={(!real || recorded) && light === j ? color : "#424346"}
              />
            ))}
          </g>
        )})}
        {active && (
          <polyline
            points={Array.from({ length: 54 }, (_, i) => {
              const p = pose(active.lane, active.turn, 103 + i * 2);
              return p.x + "," + p.y;
            }).join(" ")}
            fill="none"
            stroke="#d6dfb7"
            strokeOpacity=".65"
            strokeDasharray="2 3"
            strokeWidth="1"
          />
        )}
        {vehicles.map((car) => (
            <g
              key={car.id}
              data-vehicle={real ? car.id : undefined}
              transform={`translate(${car.x} ${car.y}) rotate(${car.angle})${real ? " scale(1.397 1.91)" : ""}`}
            >
              {car.label && <title>{car.label}</title>}
              <rect
                x="-2.9"
                y="-5.3"
                width="5.8"
                height="10.6"
                rx="1.4"
                fill={["#d0d6da", "#d9cbbb", "#98a9b6", "#babdb4"][car.palette]}
                stroke="#262729"
                strokeWidth=".5"
              />
              <path
                d="M-2 1.5h4l-.3 1.6h-3.4z M-1.8-3h3.6v1h-3.6z"
                fill="#48515a"
              />
            </g>
        ))}
        {["N", "S", "E", "W"].map((n, i) => {
          const x = [193, 107, 283, 17][i],
            y = [20, 282, 194, 106][i];
          return (
            <g key={n}>
              <rect
                x={x - 7}
                y={y - 9}
                width="14"
                height="14"
                rx="3"
                fill="#1b1d20"
                stroke="#626467"
                strokeWidth=".5"
              />
              <text
                x={x}
                y={y + 1}
                textAnchor="middle"
                fill="white"
                fontFamily="monospace"
                fontSize="8"
              >
                {n}
              </text>
            </g>
          );
        })}
      </svg>
    </svg>
  );
}
