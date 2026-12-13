import fs from "node:fs";
import path from "node:path";
const group = "seg_TMsyf4WBJ9Q_385-500s";
const project = path.resolve(import.meta.dirname, "../..");
const read = (p) => JSON.parse(fs.readFileSync(path.join(project, p), "utf8"));
const geo = read(`data/reconstructions/${group}/georef.json`);
if (!geo.accepted)
  throw Error("Reconstruction alignment has not been accepted");
const asset = read("frontend/public/campus/campus.json").assets.find(
  (a) => a.id === `recon-${group}`,
);
if (!asset?.colliderUrl)
  throw Error("Published reconstruction and collider are required");
const directory = path.join(project, "frontend/public/campus/splats", group);
const splat = fs.readdirSync(directory).find((f) => f.endsWith(".spz"));
if (!splat) throw Error("Original SPZ not found");
// Match integrate.py: local = s * Rot2D(theta) * [x,z] + translation.
// Three.js rotation about Y has the opposite XZ sign. The GLB has this
// registration baked into its vertices and then subtracts the asset anchor.
const rawTranslation = [geo.translation_xz[0], geo.ty, geo.translation_xz[1]];
const cameras = read(`data/reconstructions/${group}/atlas_cameras.json`);
const theta = geo.theta_rad,
  s = geo.scale,
  c = Math.cos(theta),
  sn = Math.sin(theta);
const mapped = cameras.map((cam) => {
  const [x, y, z] = cam.extrinsics.position;
  return [
    s * (c * x - sn * z) + rawTranslation[0],
    s * y + rawTranslation[1],
    s * (sn * x + c * z) + rawTranslation[2],
  ];
});
// A recorded camera near the middle of the walk is a known open passage point.
const index = Math.floor(mapped.length * 0.5),
  target = mapped[Math.min(index + 3, mapped.length - 1)];
const position = mapped[index];
const heading = Math.atan2(
  -(target[0] - position[0]),
  -(target[2] - position[2]),
);
const output = {
  assetId: asset.id,
  meshUrl: asset.url,
  colliderUrl: asset.colliderUrl,
  splatUrl: `splats/${group}/${splat}`,
  registrationSource: `data/reconstructions/${group}/georef.json`,
  acceptedAt: geo.at,
  assetAnchor: asset.position,
  rawToAsset: {
    position: rawTranslation.map((v, i) => v - asset.position[i]),
    rotation: [0, -theta, 0],
    scale: [s, s, s],
  },
  debugView: {
    feet: [position[0], position[1] - geo.camera_height_m + 0.12, position[2]],
    yaw: heading,
    pitch: 0,
  },
  cameraSample: index,
};
fs.mkdirSync(path.join(project, "frontend/src/reconstructions"), {
  recursive: true,
});
fs.writeFileSync(
  path.join(project, "frontend/src/reconstructions/hamlin-washburn.json"),
  JSON.stringify(output, null, 2) + "\n",
);
console.log(
  "Synchronized frontend registration descriptor; source reconstruction files were read only.",
);
