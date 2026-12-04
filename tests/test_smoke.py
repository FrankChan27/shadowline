import unittest

from shadowline.smoke import run_checks, smoke_passed


class SmokeTest(unittest.TestCase):
    def test_framework_smoke(self) -> None:
        checks = run_checks()
        failed = [row for row in checks if not row["ok"]]
        self.assertEqual(failed, [], msg=failed)
        self.assertTrue(smoke_passed(checks))


if __name__ == "__main__":
    unittest.main()
