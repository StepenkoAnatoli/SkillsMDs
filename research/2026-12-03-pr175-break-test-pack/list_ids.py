# list_ids.py MODULE_PATH: prints each test's Class.method, for running it alone through the module's unittest.main
import importlib.util, sys, unittest
spec = importlib.util.spec_from_file_location("testmod", sys.argv[1]); sys.argv = [sys.argv[1]]
mod = importlib.util.module_from_spec(spec); sys.modules["testmod"] = mod; spec.loader.exec_module(mod)
def flat(s):
    for t in s:
        yield from flat(t) if isinstance(t, unittest.TestSuite) else [t]
for t in flat(unittest.defaultTestLoader.loadTestsFromModule(mod)):
    print(t.id().removeprefix("testmod."))
