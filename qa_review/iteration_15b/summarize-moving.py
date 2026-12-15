import json, statistics, math
from pathlib import Path

root = Path(__file__).parent
report = json.loads((root / 'walking-interactive.json').read_text(encoding='utf8'))
results = []
for walk in report['walks']:
    intervals = []
    for a, b in zip(walk['samples'], walk['samples'][1:]):
        elapsed = b['t'] - a['t']
        distance = math.hypot(b['position']['x'] - a['position']['x'], b['position']['z'] - a['position']['z'])
        if 0 < elapsed < 500 and distance / (elapsed / 1000) > .4:
            intervals.append((a['t'], b['t']))
    frames = report['reverseFrames' if walk['reverse'] else 'forwardFrames']
    values = [frame['dt'] for frame in frames if any(a <= frame['t'] < b for a, b in intervals)]
    ordered = sorted(values)
    mean = statistics.mean(values)
    results.append(dict(reverse=walk['reverse'], frames=len(values), movingSeconds=sum(values)/1000,
                        fps=1000/mean, meanMs=mean, p95Ms=ordered[int(.95*len(ordered))],
                        p99Ms=ordered[int(.99*len(ordered))], over50Ms=sum(v > 50 for v in values),
                        passWalk=walk['pass']))
output = dict(sourceStarted=report['started'], sourceFinished=report['finished'], method='No video encoder. Actual WASD/mouse. RAF intervals only between adjacent position samples separated by <500 ms with speed >0.4 m/s. Capture pauses, standing rotations and long debugger intervals excluded. GPU coverage readback once per eight samples remains an overhead.', results=results)
(root / 'moving-frame-times.json').write_text(json.dumps(output, indent=2), encoding='utf8')
print(json.dumps(output, indent=2))
