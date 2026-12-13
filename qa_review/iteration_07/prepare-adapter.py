"""Reproduce the frozen QA adapter, or use --live for the current source export."""
import runpy, sys
if '--live' not in sys.argv: sys.argv.append('--archive')
runpy.run_path('frontend/scripts/import-topography.py', run_name='__main__')
