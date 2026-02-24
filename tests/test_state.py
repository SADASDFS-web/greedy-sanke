import unittest


class TestPauseState(unittest.TestCase):
    def test_pause_toggle(self):
        paused = False
        # 模拟空格键切换
        paused = not paused
        self.assertTrue(paused)
        paused = not paused
        self.assertFalse(paused)


if __name__ == "__main__":
    unittest.main()

