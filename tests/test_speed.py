import os
import unittest

from snake_game import SpeedManager, SCORE_THRESHOLD, SPEED_REDUCTION_MS, MIN_SPEED_MS, BASE_INTERVAL_MS


class TestSpeedManager(unittest.TestCase):
    def test_target_interval_mapping(self):
        spd = SpeedManager()
        # 未达阈值前保持基础间隔
        for s in range(SCORE_THRESHOLD):
            self.assertAlmostEqual(spd.compute_target_interval(s), float(BASE_INTERVAL_MS))
        # 达到一个阈值后减少一次
        self.assertAlmostEqual(
            spd.compute_target_interval(SCORE_THRESHOLD),
            float(BASE_INTERVAL_MS - SPEED_REDUCTION_MS),
        )
        # 多个阈值叠加，但不低于最小值
        big_score = SCORE_THRESHOLD * 100
        self.assertGreaterEqual(spd.compute_target_interval(big_score), float(MIN_SPEED_MS))

    def test_level_and_next_threshold(self):
        spd = SpeedManager()
        self.assertEqual(spd.level_for_score(0), 1)
        self.assertEqual(spd.level_for_score(SCORE_THRESHOLD - 1), 1)
        self.assertEqual(spd.level_for_score(SCORE_THRESHOLD), 2)
        self.assertEqual(spd.next_threshold(0), SCORE_THRESHOLD)
        self.assertEqual(spd.next_threshold(SCORE_THRESHOLD), SCORE_THRESHOLD * 2)

    def test_transition_smoothing(self):
        spd = SpeedManager()
        self.assertAlmostEqual(spd.current_interval_ms, float(BASE_INTERVAL_MS))
        spd.set_score(SCORE_THRESHOLD)  # 降一次
        target = spd.compute_target_interval(SCORE_THRESHOLD)
        # 过渡未开始前 current 仍为 from
        self.assertNotEqual(spd.current_interval_ms, target)
        # 推进时间，靠近目标
        spd.update(spd.transition_ms / 2)
        self.assertGreaterEqual(spd.current_interval_ms, min(target, BASE_INTERVAL_MS))
        # 推进到完成
        spd.update(spd.transition_ms)
        self.assertAlmostEqual(spd.current_interval_ms, target, delta=1e-3)


if __name__ == "__main__":
    unittest.main()

