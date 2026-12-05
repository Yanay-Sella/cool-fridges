import { useId } from "react";

// Duotone colours per fridge status, missing data and the header logo: lightest on top, darkest on the side.
const PALETTES = {
  problem: { top: "#fef2f2", front: "#fecaca", side: "#f87171", door: "#fee2e2", inside: "#fff1f2", insideShade: "#fecdd3", line: "#991b1b" },
  ok: { top: "#f0fdf4", front: "#bbf7d0", side: "#4ade80", door: "#dcfce7", inside: "#f0fdf4", insideShade: "#d1fae5", line: "#166534" },
  missing: { top: "#fff7ed", front: "#fed7aa", side: "#fb923c", door: "#ffedd5", inside: "#fff7ed", insideShade: "#fed7aa", line: "#9a3412" },
  no_data: { top: "#f8fafc", front: "#e2e8f0", side: "#94a3b8", door: "#f1f5f9", inside: "#f8fafc", insideShade: "#e2e8f0", line: "#475569" },
  logo: { top: "#ffffff", front: "#e0f2fe", side: "#7dd3fc", door: "#f0f9ff", inside: "#ffffff", insideShade: "#e0f2fe", line: "#0c4a6e" },
};

// The fridge is a 40 (wide) × 30 (deep) × 80 (tall) box; the front face is at y = 30.
const W = 40;
const D = 30;
const H = 80;

// Isometric projection of a 3D point: x runs right-down, y runs left-down, z runs up.
const iso = (x: number, y: number, z: number) => [75 + (x - y) * 0.866, 100 + (x + y) * 0.5 - z];
const points = (corners: number[][]) => corners.map(([x, y, z]) => iso(x, y, z).map((n) => n.toFixed(1)).join(",")).join(" ");

const freezerDoor = [[1, D, 55], [39, D, 55], [39, D, 78], [1, D, 78]];
const mainDoor = [[1, D, 2], [39, D, 2], [39, D, 52], [1, D, 52]];

// A small isometric fridge tinted by status; the door opens while the parent `group` is hovered or pressed.
export default function FridgeIcon({ palette, className = "w-16" }: { palette: keyof typeof PALETTES; className?: string }) {
  const c = PALETTES[palette];
  const clipId = useId();
  const stroke = { stroke: c.line, strokeWidth: 1.5, strokeLinejoin: "round" as const };

  const handle = (z1: number, z2: number) => {
    const [x1, y1] = iso(35, D, z1);
    const [x2, y2] = iso(35, D, z2);
    return <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={c.line} strokeWidth={3} strokeLinecap="round" />;
  };
  const [ledX, ledY] = iso(6, D, 71);

  const body = (
    <>
      <polygon points={points([[0, D, 0], [W, D, 0], [W, D, H], [0, D, H]])} fill={c.front} {...stroke} />
      <polygon points={points([[W, D, 0], [W, 0, 0], [W, 0, H], [W, D, H]])} fill={c.side} {...stroke} />
      <polygon points={points([[0, D, H], [W, D, H], [W, 0, H], [0, 0, H]])} fill={c.top} {...stroke} />
      <polygon points={points(freezerDoor)} fill={c.door} {...stroke} />
      {handle(60, 72)}
      <circle cx={ledX} cy={ledY} r={2} fill={c.line} />
    </>
  );

  return (
    <div className={`shrink-0 ${className}`} aria-hidden="true">
      <svg viewBox="15 17 98 121" className="block group-hover:hidden group-active:hidden">
        {body}
        <polygon points={points(mainDoor)} fill={c.door} {...stroke} />
        {handle(28, 45)}
      </svg>

      <svg viewBox="15 17 98 121" className="hidden group-hover:block group-active:block">
        {body}
        <clipPath id={clipId}>
          <polygon points={points(mainDoor)} />
        </clipPath>
        <polygon points={points(mainDoor)} fill={c.inside} />
        <g clipPath={`url(#${clipId})`}>
          {/* The inner left wall and two shelves, seen through the open door. */}
          <polygon points={points([[1, D, 2], [1, 18, 2], [1, 18, 52], [1, D, 52]])} fill={c.insideShade} />
          {[18, 35].map((z) => {
            const [x1, y1] = iso(1, 18, z);
            const [x2, y2] = iso(39, 18, z);
            return <line key={z} x1={x1} y1={y1} x2={x2} y2={y2} stroke={c.line} strokeWidth={1.2} opacity={0.5} />;
          })}
        </g>
        <polygon points={points(mainDoor)} fill="none" {...stroke} />
        {/* The door swung 90° toward the viewer, showing its inner side with two door shelves. */}
        <polygon points={points([[1, D, 2], [1, D + 38, 2], [1, D + 38, 52], [1, D, 52]])} fill={c.front} {...stroke} />
        {[14, 32].map((z) => {
          const [x1, y1] = iso(1, D + 4, z);
          const [x2, y2] = iso(1, D + 34, z);
          return <line key={z} x1={x1} y1={y1} x2={x2} y2={y2} stroke={c.line} strokeWidth={1.5} opacity={0.6} />;
        })}
      </svg>
    </div>
  );
}
