import os
import uuid
import json
import unittest

from snake_game import ScoreManager


class TestScoreManager(unittest.TestCase):
    def setUp(self):
        self.tmp_file = f"test_scores_{uuid.uuid4().hex}.json"
        # 确保不存在旧文件
        if os.path.exists(self.tmp_file):
            os.remove(self.tmp_file)

    def tearDown(self):
        if os.path.exists(self.tmp_file):
            os.remove(self.tmp_file)

    def test_update_and_persistence(self):
        mgr = ScoreManager(self.tmp_file)
        user = "tester"
        # 第一次死亡，分数 3
        mgr.update_on_death(user, 3)
        data = mgr.data["users"][user]
        self.assertEqual(int(data["high_score"]), 3)
        self.assertEqual(int(data["play_count"]), 1)
        self.assertTrue(data["last_play_time"])

        # 第二次死亡，分数更低，不应覆盖最高分
        mgr.update_on_death(user, 1)
        data = mgr.data["users"][user]
        self.assertEqual(int(data["high_score"]), 3)
        self.assertEqual(int(data["play_count"]), 2)

        # 第三次死亡，分数更高，覆盖最高分
        mgr.update_on_death(user, 10)
        data = mgr.data["users"][user]
        self.assertEqual(int(data["high_score"]), 10)
        self.assertEqual(int(data["play_count"]), 3)

        # 重新加载验证持久化
        mgr2 = ScoreManager(self.tmp_file)
        data2 = mgr2.data["users"][user]
        self.assertEqual(int(data2["high_score"]), 10)
        self.assertEqual(int(data2["play_count"]), 3)


if __name__ == "__main__":
    unittest.main()

