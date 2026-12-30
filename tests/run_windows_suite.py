"""Run unittest discovery with main-thread Tcl cleanup between test modules."""

import gc
import unittest


class MainThreadCleanupResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.previous_module = None

    def startTest(self, test):
        module = type(test).__module__
        if module != self.previous_module:
            # Tk widgets can survive destroy() in reference cycles. Collect
            # them on the test thread before a worker in the next module runs.
            gc.collect()
            self.previous_module = module
        super().startTest(test)

    def stopTestRun(self):
        gc.collect()
        super().stopTestRun()


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover("tests")
    runner = unittest.TextTestRunner(verbosity=2, resultclass=MainThreadCleanupResult)
    raise SystemExit(not runner.run(suite).wasSuccessful())
