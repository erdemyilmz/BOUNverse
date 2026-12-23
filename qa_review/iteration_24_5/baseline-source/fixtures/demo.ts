import type { Campus } from "../types";
export function elevation(x: number, z: number) {
  return 2.4 * Math.sin(x / 65) + 1.3 * Math.cos(z / 45);
}
const rows = 41,
  columns = 41,
  width = 280,
  depth = 280;
export const demo: Campus = {
  schemaVersion: 1,
  origin: { lat: 41.0839, lon: 29.0507, elevation: 0 },
  spawn: { x: 0, y: elevation(0, 35) + 0.15, z: 35 },
  terrain: {
    heightfield: {
      rows,
      columns,
      width,
      depth,
      heights: Array.from({ length: rows * columns }, (_, i) =>
        elevation(
          ((i % columns) / (columns - 1)) * width - width / 2,
          (Math.floor(i / columns) / (rows - 1)) * depth - depth / 2,
        ),
      ),
    },
  },
  buildings: [
    [-47, -26, 26, 16, 12, "Library"],
    [40, -28, 30, 18, 15, "Science hall"],
    [-47, 36, 22, 17, 10, "Arts studio"],
    [46, 42, 26, 18, 12, "Student house"],
    [0, -70, 43, 18, 17, "Main hall"],
  ].map(([x, z, w, d, h, name], i) => ({
    id: `building-${i}`,
    name: String(name),
    height: Number(h),
    footprint: [
      [Number(x) - Number(w) / 2, Number(z) - Number(d) / 2],
      [Number(x) + Number(w) / 2, Number(z) - Number(d) / 2],
      [Number(x) + Number(w) / 2, Number(z) + Number(d) / 2],
      [Number(x) - Number(w) / 2, Number(z) + Number(d) / 2],
    ],
  })),
  paths: [
    {
      id: "promenade",
      type: "pedestrian",
      width: 7,
      points: [
        [0, 0, 110],
        [0, 0, -110],
      ],
    },
    {
      id: "crosswalk",
      type: "pedestrian",
      width: 6,
      points: [
        [-110, 0, 4],
        [110, 0, 4],
      ],
    },
    {
      id: "garden",
      type: "pedestrian",
      width: 4,
      points: [
        [-80, 0, 65],
        [-20, 0, 65],
        [30, 0, 75],
        [85, 0, 65],
      ],
    },
  ],
  vegetation: Array.from({ length: 110 }, (_, i) => {
    const x = Math.sin(i * 127.1) * 118,
      z = Math.cos(i * 71.7) * 118;
    return {
      id: `tree-${i}`,
      position: [x, elevation(x, z), z],
      type: i % 3 ? "pine" : "broadleaf",
    };
  }),
  landmarks: [
    { id: "quad", name: "Demonstration quadrangle", position: [0, 0, 25] },
    { id: "garden", name: "South garden", position: [0, 0, 80] },
    { id: "hall", name: "Main hall approach", position: [0, 0, -50] },
  ],
  assets: [],
};
