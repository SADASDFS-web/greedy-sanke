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
import random
import pygame
from typing import List, Tuple, Optional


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

# 每秒帧数（游戏速度）
FPS: int = 10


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
    for segment in snake.body:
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

    # 游戏对象
    snake = Snake(init_length=3)
    food = Food()
    food.respawn(snake.body)
    score = 0
    game_over = False

    running = True
    while running:
        # 事件处理
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if not game_over:
                    # WSAD 控制方向
                    if event.key == pygame.K_w:
                        snake.set_direction((0, -1))
                    elif event.key == pygame.K_s:
                        snake.set_direction((0, 1))
                    elif event.key == pygame.K_a:
                        snake.set_direction((-1, 0))
                    elif event.key == pygame.K_d:
                        snake.set_direction((1, 0))
                else:
                    # 游戏结束状态下按 R 重开
                    if event.key == pygame.K_r:
                        snake.reset()
                        food.respawn(snake.body)
                        score = 0
                        game_over = False

        # 逻辑更新（非游戏结束状态才进行）
        if not game_over:
            # 判断是否吃到食物
            will_grow = (food.pos is not None and (snake.head[0] + snake.direction[0],
                                                   snake.head[1] + snake.direction[1]) == food.pos)
            snake.move(grow=will_grow)

            # 吃到食物：加分并刷新食物
            if snake.head == food.pos:
                score += 1
                food.respawn(snake.body)

            # 撞墙或自撞：游戏结束
            if check_wall_collision(snake.head) or snake.hits_self():
                game_over = True

        # 渲染
        screen.fill(BLACK)
        draw_snake(screen, snake)
        draw_food(screen, food)
        render_score(screen, font_score, score)
        if game_over:
            render_game_over(screen, font_over)
        pygame.display.flip()

        # 帧率控制
        clock.tick(FPS)

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()

