import Ajv from "ajv";
import schema from "../../contracts/campus.schema.json";
import type { Campus } from "./types";
export const validateCampus = new Ajv({ strict: false }).compile<Campus>(
  schema,
);
export function parseCampus(value: unknown): Campus {
  if (!validateCampus(value))
    throw new Error("Campus schema validation failed");
  const h = value.terrain.heightfield;
  if (h && h.heights.length !== h.rows * h.columns)
    throw new Error("Heightfield dimensions do not match");
  return value;
}
export function assetUrl(path: string) {
  if (!/^(?!\/)(?!.*(?:\.\.|:|\\)).+/.test(path))
    throw new Error("Asset URL must be relative to /campus/");
  return `/campus/${path}`;
}
export async function fetchCampus(): Promise<Campus> {
  const response = await fetch("/campus/campus.json", {
    cache: "no-store",
    signal: AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new Error("Campus data unavailable");
  return parseCampus(await response.json());
}
