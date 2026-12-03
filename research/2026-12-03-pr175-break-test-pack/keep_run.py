# keep_run.py TESTFILE TESTID: runs one test with shutil.rmtree disabled, so that its temporary directory stays to read
import os, runpy, shutil, sys
f, tid = sys.argv[1], sys.argv[2]
shutil.rmtree = lambda p, *a, **k: print("KEPT", p, file=sys.stderr)
sys.path.insert(0, os.path.dirname(os.path.abspath(f))); sys.argv = [f, tid]
runpy.run_path(f, run_name="__main__")
