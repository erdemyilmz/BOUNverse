from pathlib import Path
p=Path("frontend/src/production-ground-v18.ts");s=p.read_text();s=s.replace("centre.copy(a).add(b).add(c).multiplyScalar(1/3);const y=support(centre.x,centre.z);", "centre.copy(a).add(b).add(c).multiplyScalar(1/3);for(const vertex of [a,b,c]){const probe=vertex.clone().lerp(centre,.001);const y=support(probe.x,probe.z);")
s=s.replace("Math.abs(centre.y-y-.015)","Math.abs(vertex.y-y-.015)").replace("outliers.push([centre.x,centre.y,centre.z,d])","outliers.push([vertex.x,vertex.y,vertex.z,d])");s=s.replace("setTimeout(r,0));\n  }", "setTimeout(r,0));}\n  }")
s=s.replace("upward paving triangle interiors checked", "upward paving vertices checked 0.1% toward their triangle interior")
p.write_text(s)
