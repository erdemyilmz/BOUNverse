# Diagnostic attempts — not final acceptance evidence

`material-overlap/` contains the interrupted first comparison that exposed duplicate legacy wood shader injection. `async-hidden-lod/` contains the subsequent interrupted comparison that exposed hidden LOD arrivals while Production was disabled. Both defects were corrected before the final comparison and walking/performance runs.

Earlier `probe.json`, `draw-audit.json`, `diagnostic.json` and the corresponding images/logs are implementation diagnostics, not sustained final benchmark results. Some probes included mode churn, instrumentation or development reloads; they must not be used to claim final performance. Only final `performance.json`, `walking-performance.json`, `comparison.json` and acceptance logs support the finished report.
