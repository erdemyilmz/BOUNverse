"""helper: reproduce the 23A building records (same rng draws, footprints, families, colours) without writing files"""
import inspect
import bosphorus23.buildings23 as B


def records():
    src = inspect.getsource(B.main)
    src = src.split("    # ---- materials ----")[0] + "    return recs\n"
    src = src.replace("def main():", "def _records():", 1)
    ns = dict(vars(B)); exec(src, ns)
    return ns["_records"]()
