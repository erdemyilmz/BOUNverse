from pathlib import Path
p=Path('frontend/src/environment-wind.ts');s=p.read_text();s=s.replace('if(native)transmission=T.MathUtils.clamp(sourceFactor,0,1);', "// Published atlases contain near-opaque A values; use an explicit conservative preview calibration.\n if(native)transmission=T.MathUtils.clamp(sourceFactor,0,1)*T.MathUtils.clamp(material.userData.livingTransmissionScale??.35,0,1);")
s=s.replace('before(shader,renderer);if(texture){', "before(shader,renderer);shader.uniforms.livingLeafGain={value:transmission};shader.fragmentShader='uniform float livingLeafGain;\\n'+shader.fragmentShader;if(texture){")
s=s.replace('${transmission.toFixed(5)}${texture?', 'livingLeafGain${texture?')
s=s.replace("':thin-leaf-v2-'+transmission+'-'+Number(native)","':thin-leaf-v3-'+Number(native)")
p.write_text(s)
p=Path('frontend/src/production18.test.ts');s=p.read_text().replace("assert.match(s.fragmentShader,/max\\(0.0,-dot/);", "assert.match(s.fragmentShader,/max\\(0.0,-dot/);assert.equal((s.uniforms as Record<string,{value:number}>).livingLeafGain.value,.35);")
p.write_text(s)
