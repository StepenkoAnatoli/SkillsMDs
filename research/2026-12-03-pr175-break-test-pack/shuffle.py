# shuffle.py SEED MODULE_PATH: runs a unittest module's tests in a seeded random order, all classes mixed
import importlib.util, random, sys, unittest
seed, path = int(sys.argv[1]), sys.argv[2]
sys.argv = [path]
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(path)))  # as running the file directly does
spec = importlib.util.spec_from_file_location("testmod", path)
mod = importlib.util.module_from_spec(spec); sys.modules["testmod"] = mod; spec.loader.exec_module(mod)
tests = []
def flat(s):
    for t in s:
        if isinstance(t, unittest.TestSuite): flat(t)
        else: tests.append(t)
flat(unittest.defaultTestLoader.loadTestsFromModule(mod))
random.Random(seed).shuffle(tests)
print("order:", [t.id().split(".")[-1][:40] for t in tests][:50], flush=True)
r = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(tests))
sys.exit(0 if r.wasSuccessful() else 1)
