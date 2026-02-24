#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# 安装依赖（在虚拟环境 snake_venv 中执行）:
#   pip install pygame
#
# 运行游戏:
#   python snake_game.py
#
# 本脚本使用 Pygame 实现 600x400 的贪吃蛇游戏，包含得分显示、碰撞检测、
# 游戏结束与按 R 重开等完整功能。所有关键逻辑均含中文注释。

import sys
import os
import json
import time
import random
import pygame
from typing import List, Tuple, Optional, Dict, Any
from collections import deque


# -------------------------------
# 常量定义
# -------------------------------
WINDOW_WIDTH: int = 600
WINDOW_HEIGHT: int = 400
GRID_SIZE: int = 20  # 单格像素大小

# 颜色定义（RGB）
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GREEN = (0, 200, 0)
RED = (200, 0, 0)
GOLD = (255, 215, 0)
PURPLE = (160, 32, 240)
CYAN = (0, 200, 200)

# 每秒帧数（游戏速度）
FPS: int = 10

# 动态速度调节参数（可根据需求调整）
# 每达到 SCORE_THRESHOLD 分，移动间隔减少 SPEED_REDUCTION_MS 毫秒，最低不低于 MIN_SPEED_MS
SCORE_THRESHOLD: int = 5
SPEED_REDUCTION_MS: int = 20
MIN_SPEED_MS: int = 80
# 初始移动间隔（毫秒），与 10 FPS 的节奏一致
BASE_INTERVAL_MS: int = 100
# 速度变化过渡时长（毫秒），用于平滑动画
SPEED_TRANSITION_MS: int = 500

# 用户与积分管理配置
MAX_USERNAME_LENGTH: int = 12
# 本地持久化文件名（相当于 storage_key）
SCORE_STORAGE_FILE: str = "scores.json"

# 视觉特效参数
TRAIL_MAX: int = 25
TRAIL_FADE_MS: int = 600
SHAKE_DECAY_MS: int = 400
PARTICLE_COUNT: int = 30
PARTICLE_LIFE_MS: int = 600
HELL_THRESHOLD: int = 10
PORTAL_LIFE_MS: int = 7000
PORTAL_SPAWN_COOLDOWN_MS: int = 12000


def get_chinese_font(size: int) -> pygame.font.Font:
    """
    选择中文兼容字体
    用途：尽可能选择系统存在的中文字体；若不可用则回退为默认字体
    参数：
        size: 字体字号（像素）
    返回值：
        pygame.font.Font 对象
    """
    # 常见中文字体优先序（Windows/常见环境）
    candidates = [
        "Microsoft YaHei",
        "SimHei",
        "SimSun",
        "Noto Sans CJK SC",
        "PingFang SC",
        "WenQuanYi Zen Hei",
    ]
    for name in candidates:
        try:
            return pygame.font.SysFont(name, size)
        except Exception:
            continue
    # 回退：None 使用系统默认字体（可能不完整，但尽力而为）
    return pygame.font.SysFont(None, size)


class Snake:
    """
    贪吃蛇实体
    用途：管理蛇的身体、移动、增长与方向控制
    属性：
        body: List[Tuple[int, int]]，蛇身各节的网格坐标（head 在索引 0）
        direction: Tuple[int, int]，当前移动方向（dx, dy），以网格为单位
    """

    def __init__(self, init_length: int = 3) -> None:
        """
        初始化蛇体
        参数：
            init_length: 初始长度（节数）
        返回值：无
        """
        self.init_length = init_length
        self.reset()

    def reset(self) -> None:
        """
        重置蛇至初始状态（长度为 init_length，位于窗口中心区域，朝向右）
        参数：无
        返回值：无
        """
        # 以网格为单位的窗口尺寸
        cols = WINDOW_WIDTH // GRID_SIZE
        rows = WINDOW_HEIGHT // GRID_SIZE
        cx, cy = cols // 2, rows // 2
        # 初始朝向向右，body 从头到尾依次向左排列
        self.body: List[Tuple[int, int]] = [(cx - i, cy) for i in range(self.init_length)]
        self.direction: Tuple[int, int] = (1, 0)

    @property
    def head(self) -> Tuple[int, int]:
        """
        获取蛇头坐标
        返回值：
            (x, y) 的网格坐标
        """
        return self.body[0]

    def set_direction(self, new_dir: Tuple[int, int]) -> None:
        """
        设置移动方向，禁止直接反向
        参数：
            new_dir: (dx, dy) 新方向（每帧网格位移）
        返回值：无
        """
        cur_dx, cur_dy = self.direction
        new_dx, new_dy = new_dir
        # 直接反向判定：当前方向与新方向相反（向量相加为零）
        if (cur_dx + new_dx, cur_dy + new_dy) == (0, 0):
            return
        self.direction = new_dir

    def move(self, grow: bool = False) -> None:
        """
        移动蛇身
        用途：根据当前方向在头部插入新位置；若未吃到食物，则移除尾巴一节
        参数：
            grow: 是否增长（吃到食物时为 True）
        返回值：无
        """
        dx, dy = self.direction
        hx, hy = self.head
        new_head = (hx + dx, hy + dy)
        # 在头部插入新位置
        self.body.insert(0, new_head)
        # 若不增长则移除尾巴
        if not grow:
            self.body.pop()

    def hits_self(self) -> bool:
        """
        判断蛇头是否与身体其他部分重叠
        返回值：
            True 表示自撞，False 表示未自撞
        """
        return self.head in self.body[1:]


class Food:
    """
    食物（苹果）
    用途：在网格内随机生成不与蛇身重叠的坐标
    属性：
        pos: Tuple[int, int] 当前食物的网格坐标
    """

    def __init__(self) -> None:
        """
        初始化食物（位置待通过 respawn 设置）
        参数：无
        返回值：无
        """
        self.pos: Optional[Tuple[int, int]] = None

    def respawn(self, snake_body: List[Tuple[int, int]]) -> None:
        """
        重新生成食物位置，确保不与蛇身重叠
        参数：
            snake_body: 当前蛇身坐标列表
        返回值：无
        """
        cols = WINDOW_WIDTH // GRID_SIZE
        rows = WINDOW_HEIGHT // GRID_SIZE
        available = [(x, y) for x in range(cols) for y in range(rows) if (x, y) not in snake_body]
        if not available:
            # 理论上极少发生（蛇占满屏幕）
            self.pos = None
        else:
            self.pos = random.choice(available)


class SpeedManager:
    """
    动态速度管理器
    用途：根据分数计算目标移动间隔，并在一定过渡时间内平滑变化
    属性：
        base_interval_ms: 初始移动间隔
        current_interval_ms: 当前实际生效的移动间隔（随过渡逐帧变化）
        target_interval_ms: 目标移动间隔（由分数决定）
        transition_ms: 过渡总时长（毫秒）
        _transition_elapsed: 当前过渡已用时（毫秒）
    """

    def __init__(
        self,
        base_interval_ms: int = BASE_INTERVAL_MS,
        score_threshold: int = SCORE_THRESHOLD,
        reduction_ms: int = SPEED_REDUCTION_MS,
        min_interval_ms: int = MIN_SPEED_MS,
        transition_ms: int = SPEED_TRANSITION_MS,
    ) -> None:
        self.base_interval_ms = float(base_interval_ms)
        self.score_threshold = score_threshold
        self.reduction_ms = reduction_ms
        self.min_interval_ms = float(min_interval_ms)
        self.transition_ms = float(transition_ms)
        self.current_interval_ms = float(base_interval_ms)
        self.target_interval_ms = float(base_interval_ms)
        self._from_interval_ms = float(base_interval_ms)
        self._transition_elapsed = 0.0

    def level_for_score(self, score: int) -> int:
        """
        根据分数计算速度等级（从 1 开始）
        参数：
            score: 当前得分
        返回值：
            等级整数
        """
        return score // self.score_threshold + 1

    def next_threshold(self, score: int) -> int:
        """
        计算下一个速度等级的分数阈值
        参数：
            score: 当前得分
        返回值：
            下一阈值分数
        """
        return (score // self.score_threshold + 1) * self.score_threshold

    def compute_target_interval(self, score: int) -> float:
        """
        根据分数计算目标移动间隔
        参数：
            score: 当前得分
        返回值：
            目标间隔（毫秒，float）
        """
        steps = score // self.score_threshold
        target = self.base_interval_ms - steps * self.reduction_ms
        return max(float(target), self.min_interval_ms)

    def set_score(self, score: int) -> None:
        """
        根据分数更新目标间隔，若目标改变则开启过渡动画
        参数：
            score: 当前得分
        返回值：无
        """
        new_target = self.compute_target_interval(score)
        if abs(new_target - self.target_interval_ms) > 1e-6:
            self._from_interval_ms = self.current_interval_ms
            self.target_interval_ms = new_target
            self._transition_elapsed = 0.0

    def update(self, dt_ms: float) -> None:
        """
        时间步进，推进过渡动画
        参数：
            dt_ms: 本帧经过的毫秒数
        返回值：无
        """
        if self.current_interval_ms == self.target_interval_ms:
            return
        self._transition_elapsed += dt_ms
        t = min(self._transition_elapsed / self.transition_ms, 1.0)
        # 采用简单的平滑插值（ease-in-out 可进一步优化，这里线性足够）
        self.current_interval_ms = self._from_interval_ms + (self.target_interval_ms - self._from_interval_ms) * t


class ScoreManager:
    """
    用户积分管理系统
    用途：维护本地积分榜，支持多用户、最高分、最后游玩时间与历史次数，并持久化到文件
    数据格式（JSON）：
    {
        "users": {
            "用户名": {"high_score": 10, "last_play_time": "YYYY-MM-DD HH:MM", "play_count": 3},
            ...
        }
    }
    """

    def __init__(self, storage_path: str = SCORE_STORAGE_FILE) -> None:
        """
        初始化积分管理
        参数：
            storage_path: 存储文件路径
        返回值：无
        """
        self.storage_path = storage_path
        self.data: Dict[str, Any] = {"users": {}}
        self.load()

    def load(self) -> None:
        """
        从本地文件加载积分数据（若不存在则保持默认空数据）
        返回值：无
        """
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception:
                self.data = {"users": {}}

    def save(self) -> None:
        """
        将当前积分数据保存到本地文件
        返回值：无
        """
        tmp_path = self.storage_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.storage_path)

    def ensure_user(self, username: str) -> None:
        """
        确保用户条目存在
        参数：
            username: 用户名
        返回值：无
        """
        if username not in self.data["users"]:
            self.data["users"][username] = {
                "high_score": 0,
                "last_play_time": "",
                "play_count": 0,
            }

    def update_on_death(self, username: str, score: int) -> None:
        """
        玩家死亡时更新积分与游玩信息
        参数：
            username: 用户名
            score: 本局得分
        返回值：无
        """
        self.ensure_user(username)
        user = self.data["users"][username]
        user["play_count"] = int(user.get("play_count", 0)) + 1
        if score > int(user.get("high_score", 0)):
            user["high_score"] = int(score)
        user["last_play_time"] = time.strftime("%Y-%m-%d %H:%M", time.localtime())
        self.save()

    def get_sorted_leaderboard(self) -> List[Tuple[str, Dict[str, Any]]]:
        """
        获取排序后的积分榜（按 high_score 降序）
        返回值：
            列表，元素为 (用户名, 用户数据字典)
        """
        users = list(self.data.get("users", {}).items())
        users.sort(key=lambda item: int(item[1].get("high_score", 0)), reverse=True)
        return users


class ScreenShake:
    def __init__(self) -> None:
        self.strength = 0.0
        self.time_left = 0.0

    def start(self, strength: float, duration_ms: int) -> None:
        self.strength = max(self.strength, strength)
        self.time_left = max(self.time_left, float(duration_ms))

    def update(self, dt_ms: float) -> None:
        if self.time_left > 0:
            self.time_left -= dt_ms
            if self.time_left <= 0:
                self.strength = 0.0
                self.time_left = 0.0
            else:
                self.strength = max(0.0, self.strength * (1.0 - dt_ms / SHAKE_DECAY_MS))

    def offset(self) -> Tuple[int, int]:
        if self.strength <= 0 or self.time_left <= 0:
            return (0, 0)
        return (random.randint(-int(self.strength), int(self.strength)),
                random.randint(-int(self.strength), int(self.strength)))


class Particle:
    def __init__(self, px: float, py: float, color: Tuple[int, int, int]) -> None:
        ang = random.uniform(0, 6.28318)
        spd = random.uniform(60, 160)
        self.x = px
        self.y = py
        self.vx = spd * math_cos(ang)
        self.vy = spd * math_sin(ang)
        self.life = float(PARTICLE_LIFE_MS)
        self.color = color
        self.size = random.randint(2, 4)

    def update(self, dt_ms: float) -> None:
        dt = dt_ms / 1000.0
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 200 * dt
        self.life -= dt_ms

    def alive(self) -> bool:
        return self.life > 0

    def alpha(self) -> int:
        return max(0, min(255, int(255 * (self.life / PARTICLE_LIFE_MS))))


def math_sin(a: float) -> float:
    import math
    return math.sin(a)


def math_cos(a: float) -> float:
    import math
    return math.cos(a)


def draw_grid(surface: pygame.Surface) -> None:
    dark = (20, 20, 24)
    surface.fill((8, 8, 12))
    for x in range(0, WINDOW_WIDTH, GRID_SIZE):
        pygame.draw.line(surface, dark, (x, 0), (x, WINDOW_HEIGHT))
    for y in range(0, WINDOW_HEIGHT, GRID_SIZE):
        pygame.draw.line(surface, dark, (0, y), (WINDOW_WIDTH, y))


def draw_block(surface: pygame.Surface, color: Tuple[int, int, int], grid_pos: Tuple[int, int]) -> None:
    """
    在屏幕上绘制单个网格方块
    参数：
        surface: 目标绘制 Surface
        color: 颜色 (R, G, B)
        grid_pos: 网格坐标 (x, y)
    返回值：无
    """
    x, y = grid_pos
    rect = pygame.Rect(x * GRID_SIZE, y * GRID_SIZE, GRID_SIZE, GRID_SIZE)
    pygame.draw.rect(surface, color, rect)


def draw_snake(surface: pygame.Surface, snake: Snake) -> None:
    """
    绘制蛇身
    参数：
        surface: 目标绘制 Surface
        snake: Snake 实例
    返回值：无
    """
    for segment in reversed(snake.body):
        x, y = segment
        glow_rect = pygame.Rect(x * GRID_SIZE - 2, y * GRID_SIZE - 2, GRID_SIZE + 4, GRID_SIZE + 4)
        glow = pygame.Surface((glow_rect.w, glow_rect.h), pygame.SRCALPHA)
        pygame.draw.rect(glow, (0, 255, 128, 80), glow.get_rect(), border_radius=4)
        surface.blit(glow, glow_rect.topleft)
        draw_block(surface, GREEN, segment)


def draw_food(surface: pygame.Surface, food: Food) -> None:
    """
    绘制食物
    参数：
        surface: 目标绘制 Surface
        food: Food 实例（pos 不为 None 时绘制）
    返回值：无
    """
    if food.pos is not None:
        draw_block(surface, RED, food.pos)


def render_score(surface: pygame.Surface, font: pygame.font.Font, score: int) -> None:
    """
    在左上角显示分数
    参数：
        surface: 目标绘制 Surface
        font: 字体对象（中文兼容）
        score: 当前分数
    返回值：无
    """
    text_surface = font.render(f"得分：{score}", True, WHITE)
    surface.blit(text_surface, (8, 8))


def render_game_over(surface: pygame.Surface, font_big: pygame.font.Font) -> None:
    """
    在屏幕中央显示游戏结束提示
    参数：
        surface: 目标绘制 Surface
        font_big: 用于显示提示的大字号字体
    返回值：无
    """
    msg = "Game Over! 按 R 键重来"
    text_surface = font_big.render(msg, True, RED)
    rect = text_surface.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
    surface.blit(text_surface, rect.topleft)


def check_wall_collision(head: Tuple[int, int]) -> bool:
    """
    判断是否撞墙（超出窗口网格边界）
    参数：
        head: 蛇头网格坐标 (x, y)
    返回值：
        True 表示撞墙，False 表示未撞墙
    """
    cols = WINDOW_WIDTH // GRID_SIZE
    rows = WINDOW_HEIGHT // GRID_SIZE
    x, y = head
    return x < 0 or x >= cols or y < 0 or y >= rows


def draw_speed_info(surface: pygame.Surface, font: pygame.font.Font, score: int, spd: SpeedManager) -> None:
    """
    显示速度等级与下个阈值提示
    参数：
        surface: 目标绘制 Surface
        font: 字体
        score: 当前得分
        spd: 速度管理器
    返回值：无
    """
    level = spd.level_for_score(score)
    next_th = spd.next_threshold(score)
    text = f"速度：Lv{level}  下一级阈值：{next_th}"
    surface.blit(font.render(text, True, WHITE), (8, 36))


def draw_pause_overlay(surface: pygame.Surface, font_big: pygame.font.Font, font_small: pygame.font.Font, score: int) -> None:
    """
    绘制暂停时的半透明遮罩与提示
    参数：
        surface: 目标绘制 Surface
        font_big: 大字号字体
        font_small: 小字号字体
        score: 当前分数
    返回值：无
    """
    overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 140))
    surface.blit(overlay, (0, 0))
    msg = "游戏已暂停"
    txt = font_big.render(msg, True, WHITE)
    rect = txt.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 20))
    surface.blit(txt, rect.topleft)
    info = f"当前得分：{score}    空格键继续"
    surface.blit(font_small.render(info, True, WHITE), (rect.left, rect.bottom + 10))


def draw_pause_indicator(surface: pygame.Surface) -> None:
    """
    左上角暂停指示灯（黄色圆点）
    参数：
        surface: 目标绘制 Surface
    返回值：无
    """
    pygame.draw.circle(surface, (255, 215, 0), (6, 58), 5)


def username_input(screen: pygame.Surface, font_big: pygame.font.Font, font_small: pygame.font.Font) -> Optional[str]:
    """
    用户名输入界面（阻塞式，直到输入有效用户名或退出）
    参数：
        screen: 绘制目标
        font_big: 大字号字体
        font_small: 小字号字体
    返回值：
        合法用户名字符串；若窗口关闭则返回 None
    """
    input_text = ""
    clock = pygame.time.Clock()
    notice_color = WHITE
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    name = input_text.strip()
                    if not name:
                        notice_color = RED
                    elif len(name) > MAX_USERNAME_LENGTH:
                        notice_color = RED
                    else:
                        return name
                elif event.key == pygame.K_BACKSPACE:
                    input_text = input_text[:-1]
                elif event.key == pygame.K_ESCAPE:
                    return None
                else:
                    if event.unicode and event.unicode.isprintable():
                        if len(input_text) < MAX_USERNAME_LENGTH:
                            input_text += event.unicode

        screen.fill(BLACK)
        title = font_big.render("请输入用户名（回车确定）", True, WHITE)
        title_rect = title.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 60))
        screen.blit(title, title_rect.topleft)
        box_rect = pygame.Rect(WINDOW_WIDTH // 2 - 180, WINDOW_HEIGHT // 2 - 20, 360, 40)
        pygame.draw.rect(screen, WHITE, box_rect, 2)
        txt_surface = font_big.render(input_text, True, notice_color)
        screen.blit(txt_surface, (box_rect.x + 8, box_rect.y + 4))
        tips = font_small.render(f"长度 ≤ {MAX_USERNAME_LENGTH}，Esc 退出", True, WHITE)
        screen.blit(tips, (box_rect.x, box_rect.bottom + 10))
        pygame.display.flip()
        clock.tick(30)


def show_scoreboard(screen: pygame.Surface, font_big: pygame.font.Font, font_small: pygame.font.Font, manager: ScoreManager, current_user: str) -> Optional[str]:
    """
    展示积分榜界面，支持按键切换用户与重新开始
    参数：
        screen: 绘制目标
        font_big: 大字号字体
        font_small: 小字号字体
        manager: 积分管理器
        current_user: 当前用户名
    返回值：
        若用户选择切换用户，返回特殊标记字符串 "__switch_user__"
        若用户选择继续当前用户，返回 None
    """
    clock = pygame.time.Clock()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    return None
                elif event.key == pygame.K_u:
                    return "__switch_user__"

        screen.fill(BLACK)
        title = font_big.render("积分榜（按 R 重开 / U 切换用户）", True, WHITE)
        screen.blit(title, (40, 30))
        header = font_small.render("排名    用户名            最高分     最后游玩时间    次数", True, WHITE)
        screen.blit(header, (40, 90))
        y = 120
        for idx, (name, info) in enumerate(manager.get_sorted_leaderboard(), start=1):
            line = f"{idx:>2}      {name:<12}     {int(info.get('high_score', 0)):>5}     {info.get('last_play_time',''):<16}  {int(info.get('play_count',0)):>3}"
            color = WHITE if name != current_user else (0, 180, 255)
            screen.blit(font_small.render(line, True, color), (40, y))
            y += 26
            if y > WINDOW_HEIGHT - 40:
                break
        pygame.display.flip()
        clock.tick(30)


def draw_particles(surface: pygame.Surface, particles: List[Particle]) -> None:
    for p in particles:
        if not p.alive():
            continue
        s = pygame.Surface((p.size, p.size), pygame.SRCALPHA)
        s.fill((*p.color, p.alpha()))
        surface.blit(s, (int(p.x), int(p.y)))


def draw_dark_vision(surface: pygame.Surface, center_px: Tuple[int, int], radius: int) -> None:
    overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 220))
    pygame.draw.circle(overlay, (0, 0, 0, 0), center_px, radius)
    surface.blit(overlay, (0, 0))


def main() -> None:
    """
    游戏主入口
    步骤：
        1. 初始化 Pygame、窗口、时钟与字体
        2. 创建蛇与食物
        3. 主循环：处理输入、更新逻辑、渲染画面
        4. 碰撞检测：撞墙/自撞 → 游戏结束，等待 R 重开
    返回值：无
    """
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("贪吃蛇")
    clock = pygame.time.Clock()

    # 字体：分数 24 号，结束提示 36 号
    font_score = get_chinese_font(24)
    font_over = get_chinese_font(36)
    font_small = get_chinese_font(20)

    # 用户名输入
    username = username_input(screen, font_over, font_small)
    if not username:
        pygame.quit()
        sys.exit(0)

    # 系统对象
    snake = Snake(init_length=3)
    food = Food()
    food.respawn(snake.body)
    score = 0
    game_over = False
    paused = False
    spd = SpeedManager()
    move_accum = 0.0  # 积累计时（毫秒）
    score_manager = ScoreManager(SCORE_STORAGE_FILE)
    world = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT)).convert_alpha()
    trail = deque(maxlen=TRAIL_MAX)
    particles: List[Particle] = []
    shaker = ScreenShake()

    normal_item_color = RED
    special_items: List[Dict[str, Any]] = []
    last_portal_time = -PORTAL_SPAWN_COOLDOWN_MS
    portal_pair: Optional[Tuple[Tuple[int, int], Tuple[int, int], float]] = None
    obstacles: List[Tuple[int, int]] = []
    moving_hazards: List[Dict[str, Any]] = []

    dark_vision_ms_left = 0.0
    invert_ms_left = 0.0
    invincible_ms_left = 0.0
    dash_cost_accum = 0.0

    running = True
    while running:
        # 事件处理
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and not game_over:
                    paused = not paused
                elif not game_over and not paused:
                    # WSAD 控制方向
                    inv = invert_ms_left > 0
                    if (event.key == pygame.K_w and not inv) or (event.key == pygame.K_s and inv):
                        snake.set_direction((0, -1))
                    elif (event.key == pygame.K_s and not inv) or (event.key == pygame.K_w and inv):
                        snake.set_direction((0, 1))
                    elif (event.key == pygame.K_a and not inv) or (event.key == pygame.K_d and inv):
                        snake.set_direction((-1, 0))
                    elif (event.key == pygame.K_d and not inv) or (event.key == pygame.K_a and inv):
                        snake.set_direction((1, 0))
                else:
                    # 游戏结束状态下按 R 重开
                    if event.key == pygame.K_r:
                        # 在积分榜界面 R 重开会返回主游戏
                        snake.reset()
                        food.respawn(snake.body)
                        score = 0
                        spd = SpeedManager()
                        move_accum = 0.0
                        paused = False
                        game_over = False
                        particles.clear()
                        special_items.clear()
                        portal_pair = None
                        obstacles.clear()
                        moving_hazards.clear()
                        dark_vision_ms_left = 0.0
                        invert_ms_left = 0.0
                        invincible_ms_left = 0.0
                        shaker.start(0, 0)

        dt_ms = clock.tick(FPS)
        # 逻辑更新（非游戏结束 & 非暂停）
        if not game_over and not paused:
            # 速度管理更新与移动步进
            spd.set_score(score)
            spd.update(dt_ms)
            # 冲刺检测与代价
            keys = pygame.key.get_pressed()
            dash = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
            effective_interval = spd.current_interval_ms / 3.0 if dash else spd.current_interval_ms
            if dash:
                dash_cost_accum += dt_ms * 10.0 / 1000.0
                if dash_cost_accum >= 1.0:
                    delta = int(dash_cost_accum)
                    score = max(0, score - delta)
                    dash_cost_accum -= delta
                    if score <= 0:
                        game_over = True
                        score_manager.update_on_death(username, score)
                        shaker.start(10, 600)
                        action = show_scoreboard(screen, font_over, font_score, score_manager, username)
                        if action == "__switch_user__":
                            new_user = username_input(screen, font_over, font_score)
                            if new_user:
                                username = new_user
                        move_accum = 0.0
            else:
                dash_cost_accum = dash_cost_accum

            # 效果计时
            if dark_vision_ms_left > 0:
                dark_vision_ms_left = max(0.0, dark_vision_ms_left - dt_ms)
            if invert_ms_left > 0:
                invert_ms_left = max(0.0, invert_ms_left - dt_ms)
            if invincible_ms_left > 0:
                invincible_ms_left = max(0.0, invincible_ms_left - dt_ms)

            shaker.update(dt_ms)

            # 动态迷宫与移动障碍
            if score >= HELL_THRESHOLD and not obstacles:
                cols = WINDOW_WIDTH // GRID_SIZE
                rows = WINDOW_HEIGHT // GRID_SIZE
                for _ in range(20):
                    x = random.randrange(cols)
                    y = random.randrange(rows)
                    if (x, y) not in snake.body and food.pos != (x, y):
                        obstacles.append((x, y))
                for row in range(5, rows, 8):
                    moving_hazards.append({"x": 2, "y": row, "dir": 1, "min": 2, "max": cols - 3, "timer": 0.0})
            # 移动障碍更新
            for hz in moving_hazards:
                hz["timer"] += dt_ms
                if hz["timer"] >= 150:
                    hz["timer"] = 0.0
                    hz["x"] += hz["dir"]
                    if hz["x"] >= hz["max"] or hz["x"] <= hz["min"]:
                        hz["dir"] *= -1
                if (snake.head[0], snake.head[1]) == (hz["x"], hz["y"]):
                    game_over = True
                    score_manager.update_on_death(username, score)
                    shaker.start(12, 700)
                    action = show_scoreboard(screen, font_over, font_score, score_manager, username)
                    if action == "__switch_user__":
                        new_user = username_input(screen, font_over, font_score)
                        if new_user:
                            username = new_user
                    move_accum = 0.0

            # 传送门生成
            now = pygame.time.get_ticks()
            if portal_pair is None and (now - last_portal_time) >= PORTAL_SPAWN_COOLDOWN_MS and random.random() < 0.02:
                cols = WINDOW_WIDTH // GRID_SIZE
                rows = WINDOW_HEIGHT // GRID_SIZE
                a = (random.randrange(cols), random.randrange(rows))
                b = (random.randrange(cols), random.randrange(rows))
                if a != b and a not in snake.body and b not in snake.body:
                    portal_pair = (a, b, float(PORTAL_LIFE_MS))
                    last_portal_time = now
            if portal_pair is not None:
                a, b, life = portal_pair
                life -= dt_ms
                if life <= 0:
                    portal_pair = None
                else:
                    portal_pair = (a, b, life)

            move_accum += dt_ms
            while move_accum >= effective_interval:
                move_accum -= effective_interval
                next_pos = (snake.head[0] + snake.direction[0], snake.head[1] + snake.direction[1])
                if portal_pair is not None:
                    a, b, _ = portal_pair
                    if next_pos == a:
                        next_pos = b
                    elif next_pos == b:
                        next_pos = a
                if invincible_ms_left > 0 and check_wall_collision(next_pos):
                    cols = WINDOW_WIDTH // GRID_SIZE
                    rows = WINDOW_HEIGHT // GRID_SIZE
                    next_pos = (next_pos[0] % cols, next_pos[1] % rows)
                will_grow = (food.pos is not None and next_pos == food.pos)
                picked_special = None
                for it in special_items:
                    if next_pos == tuple(it["pos"]):
                        picked_special = it
                        break
                snake.body.insert(0, next_pos)
                if not (will_grow or picked_special):
                    snake.body.pop()
                if snake.head == food.pos:
                    score += 1
                    food.respawn(snake.body)
                    shaker.start(6, 250)
                    cx = snake.head[0] * GRID_SIZE + GRID_SIZE // 2
                    cy = snake.head[1] * GRID_SIZE + GRID_SIZE // 2
                    for _ in range(PARTICLE_COUNT):
                        particles.append(Particle(cx, cy, random.choice([RED, GOLD])))
                if picked_special:
                    t = picked_special["type"]
                    if t == "poison":
                        score = max(0, score - 1)
                        dark_vision_ms_left = 5000.0
                    elif t == "hallucination":
                        invert_ms_left = 10000.0
                    elif t == "golden":
                        score += 5
                        invincible_ms_left = 3000.0
                    special_items.remove(picked_special)
                    shaker.start(8, 300)
                    cx = next_pos[0] * GRID_SIZE + GRID_SIZE // 2
                    cy = next_pos[1] * GRID_SIZE + GRID_SIZE // 2
                    for _ in range(PARTICLE_COUNT):
                        particles.append(Particle(cx, cy, random.choice([GOLD, WHITE])))
                hazard_positions = {(int(hz["x"]), hz["y"]) for hz in moving_hazards}
                if (check_wall_collision(snake.head) and invincible_ms_left <= 0) or snake.hits_self() or (snake.head in obstacles) or (snake.head in hazard_positions):
                    game_over = True
                    score_manager.update_on_death(username, score)
                    shaker.start(14, 700)
                    action = show_scoreboard(screen, font_over, font_score, score_manager, username)
                    if action == "__switch_user__":
                        new_user = username_input(screen, font_over, font_score)
                        if new_user:
                            username = new_user
                    move_accum = 0.0
                    break
                trail.appendleft((snake.head[0] * GRID_SIZE + GRID_SIZE // 2,
                                  snake.head[1] * GRID_SIZE + GRID_SIZE // 2, pygame.time.get_ticks()))

            alive_particles = []
            for p in particles:
                p.update(dt_ms)
                if p.alive():
                    alive_particles.append(p)
            particles = alive_particles

            if len(special_items) < 2 and random.random() < 0.02:
                cols = WINDOW_WIDTH // GRID_SIZE
                rows = WINDOW_HEIGHT // GRID_SIZE
                pos = (random.randrange(cols), random.randrange(rows))
                if pos not in snake.body and pos != food.pos and pos not in obstacles:
                    r = random.random()
                    if r < 0.6:
                        t = "poison"
                        color = PURPLE
                    elif r < 0.9:
                        t = "hallucination"
                        color = CYAN
                    else:
                        t = "golden"
                        color = GOLD
                    special_items.append({"type": t, "pos": pos, "color": color})

        # 渲染
        draw_grid(world)
        # 障碍
        for ob in obstacles:
            pygame.draw.rect(world, (60, 60, 80), pygame.Rect(ob[0] * GRID_SIZE, ob[1] * GRID_SIZE, GRID_SIZE, GRID_SIZE))
        for hz in moving_hazards:
            pygame.draw.rect(world, (200, 50, 50), pygame.Rect(int(hz["x"]) * GRID_SIZE, hz["y"] * GRID_SIZE, GRID_SIZE, GRID_SIZE))
        # 传送门
        if portal_pair is not None:
            a, b, _ = portal_pair
            pygame.draw.rect(world, (0, 120, 255), pygame.Rect(a[0] * GRID_SIZE, a[1] * GRID_SIZE, GRID_SIZE, GRID_SIZE), 3)
            pygame.draw.rect(world, (255, 140, 0), pygame.Rect(b[0] * GRID_SIZE, b[1] * GRID_SIZE, GRID_SIZE, GRID_SIZE), 3)
        # 特殊道具
        for it in special_items:
            draw_block(world, it["color"], tuple(it["pos"]))
        draw_food(world, food)
        # 霓虹拖尾
        now_ticks = pygame.time.get_ticks()
        for x, y, t0 in list(trail):
            life = now_ticks - t0
            if life > TRAIL_FADE_MS:
                continue
            alpha = max(0, 180 - int(180 * (life / TRAIL_FADE_MS)))
            s = pygame.Surface((8, 8), pygame.SRCALPHA)
            pygame.draw.circle(s, (0, 255, 128, alpha), (4, 4), 4)
            world.blit(s, (x - 4, y - 4))
        draw_snake(world, snake)
        draw_particles(world, particles)
        render_score(world, font_score, score)
        draw_speed_info(world, font_small, score, spd)
        if paused and not game_over:
            draw_pause_overlay(world, font_over, font_small, score)
            draw_pause_indicator(world)
        if invincible_ms_left > 0:
            pygame.draw.rect(world, (255, 215, 0), pygame.Rect(snake.head[0] * GRID_SIZE, snake.head[1] * GRID_SIZE, GRID_SIZE, GRID_SIZE), 2)
        if dark_vision_ms_left > 0:
            center_px = (snake.head[0] * GRID_SIZE + GRID_SIZE // 2, snake.head[1] * GRID_SIZE + GRID_SIZE // 2)
            draw_dark_vision(world, center_px, 60)
        if game_over:
            render_game_over(world, font_over)
        off = shaker.offset()
        screen.fill((0, 0, 0))
        screen.blit(world, off)
        pygame.display.flip()
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
