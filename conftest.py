import os

# Keep route-level tests independent from the mandatory production BYOK gate.
os.environ.setdefault('MAYA_TEST_MODE', '1')
