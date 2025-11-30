# core/input_controller.py
"""
东方非想天则输入控制器

支持:
- 基础按键输入
- 方向指令 (236, 623等)
- 连段宏执行
"""

import time
import ctypes
from enum import IntEnum
from typing import List, Tuple, Set, Optional
from dataclasses import dataclass

# Windows API
user32 = ctypes.windll.user32

# 虚拟键码
VK_CODES = {
    'up': 0x26, 'down': 0x28, 'left': 0x25, 'right': 0x27,
    **{chr(i): i for i in range(ord('A'), ord('Z') + 1)},  # A-Z
    **{chr(i).lower(): i for i in range(ord('A'), ord('Z') + 1)},  # a-z
    'space': 0x20, 'enter': 0x0D, 'escape': 0x1B,
}

KEYEVENTF_KEYUP = 0x0002


class SokuButton(IntEnum):
    """非想天则按键"""
    UP = 0
    DOWN = 1
    LEFT = 2
    RIGHT = 3
    A = 4      # 轻攻击
    B = 5      # 重攻击
    C = 6      # 射击
    D = 7      # 飞翔/特殊


class SokuAction(IntEnum):
    """
    离散化的动作空间
    用于强化学习
    """
    # 移动 (0-8)
    NEUTRAL = 0
    FORWARD = 1
    BACKWARD = 2
    JUMP = 3
    CROUCH = 4
    DASH_FORWARD = 5
    DASH_BACKWARD = 6
    HIGH_JUMP = 7
    FLY = 8
    
    # 站立攻击 (9-11)
    STAND_A = 9
    STAND_B = 10
    STAND_C = 11
    
    # 蹲攻击 (12-14)
    CROUCH_A = 12
    CROUCH_B = 13
    CROUCH_C = 14
    
    # 前攻击 (15-17)
    FORWARD_A = 15
    FORWARD_B = 16
    FORWARD_C = 17
    
    # 空中攻击 (18-20)
    JUMP_A = 18
    JUMP_B = 19
    JUMP_C = 20
    
    # 必杀技 (21-26)
    MOTION_236A = 21  # 波动
    MOTION_236B = 22
    MOTION_623A = 23  # 升龙
    MOTION_623B = 24
    MOTION_214A = 25  # 后下前
    MOTION_214B = 26
    
    # 防御 (27-28)
    BLOCK_STAND = 27
    BLOCK_CROUCH = 28
    
    # 飞翔攻击 (29-31)
    FLY_A = 29
    FLY_B = 30
    FLY_C = 31


@dataclass
class KeyMapping:
    """键位映射配置"""
    up: str = 'up'
    down: str = 'down'
    left: str = 'left'
    right: str = 'right'
    a: str = 'z'
    b: str = 'x'
    c: str = 'c'
    d: str = 'a'


class InputController:
    """
    输入控制器
    
    负责将AI决策转换为游戏输入
    """
    
    def __init__(self, keymap: KeyMapping = None, frame_duration: float = 1/60):
        self.keymap = keymap or KeyMapping()
        self.frame_duration = frame_duration
        self.pressed_keys: Set[int] = set()
        
        # 方向状态
        self.facing_right = True  # 是否面向右边
    
    def _get_vk(self, key_name: str) -> int:
        """获取虚拟键码"""
        return VK_CODES.get(key_name.lower(), 0)
    
    def _press(self, vk: int):
        """按下键"""
        if vk and vk not in self.pressed_keys:
            user32.keybd_event(vk, 0, 0, 0)
            self.pressed_keys.add(vk)
    
    def _release(self, vk: int):
        """释放键"""
        if vk in self.pressed_keys:
            user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
            self.pressed_keys.discard(vk)
    
    def _tap(self, vk: int, duration: float = 0.03):
        """点击键"""
        self._press(vk)
        time.sleep(duration)
        self._release(vk)
    
    def release_all(self):
        """释放所有按键"""
        for vk in list(self.pressed_keys):
            user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        self.pressed_keys.clear()
    
    def set_facing(self, facing_right: bool):
        """设置面向方向"""
        self.facing_right = facing_right
    
    @property
    def forward_key(self) -> str:
        """前方向键"""
        return self.keymap.right if self.facing_right else self.keymap.left
    
    @property
    def backward_key(self) -> str:
        """后方向键"""
        return self.keymap.left if self.facing_right else self.keymap.right
    
    # === 基础输入方法 ===
    
    def press_button(self, button: SokuButton):
        """按下按钮"""
        key_map = {
            SokuButton.UP: self.keymap.up,
            SokuButton.DOWN: self.keymap.down,
            SokuButton.LEFT: self.keymap.left,
            SokuButton.RIGHT: self.keymap.right,
            SokuButton.A: self.keymap.a,
            SokuButton.B: self.keymap.b,
            SokuButton.C: self.keymap.c,
            SokuButton.D: self.keymap.d,
        }
        key = key_map.get(button)
        if key:
            self._press(self._get_vk(key))
    
    def release_button(self, button: SokuButton):
        """释放按钮"""
        key_map = {
            SokuButton.UP: self.keymap.up,
            SokuButton.DOWN: self.keymap.down,
            SokuButton.LEFT: self.keymap.left,
            SokuButton.RIGHT: self.keymap.right,
            SokuButton.A: self.keymap.a,
            SokuButton.B: self.keymap.b,
            SokuButton.C: self.keymap.c,
            SokuButton.D: self.keymap.d,
        }
        key = key_map.get(button)
        if key:
            self._release(self._get_vk(key))
    
    def tap_button(self, button: SokuButton, duration: float = 0.03):
        """点击按钮"""
        self.press_button(button)
        time.sleep(duration)
        self.release_button(button)
    
    # === 方向输入 ===
    
    def input_direction(self, numpad: int, hold: bool = False):
        """
        方向输入（小键盘表示法）
        7 8 9
        4 5 6
        1 2 3
        
        会根据面向自动翻转
        """
        self.release_all()
        
        # 翻转处理
        if not self.facing_right:
            flip = {1: 3, 3: 1, 4: 6, 6: 4, 7: 9, 9: 7}
            numpad = flip.get(numpad, numpad)
        
        # 方向映射
        if numpad in [7, 8, 9]:
            self._press(self._get_vk(self.keymap.up))
        if numpad in [1, 2, 3]:
            self._press(self._get_vk(self.keymap.down))
        if numpad in [1, 4, 7]:
            self._press(self._get_vk(self.keymap.left))
        if numpad in [3, 6, 9]:
            self._press(self._get_vk(self.keymap.right))
        
        if not hold:
            time.sleep(self.frame_duration)
    
    # === 动作执行 ===
    
    def execute_action(self, action: SokuAction):
        """
        执行离散动作
        
        这是强化学习环境的主要接口
        """
        self.release_all()
        
        # === 移动类 ===
        if action == SokuAction.NEUTRAL:
            pass  # 不输入
        
        elif action == SokuAction.FORWARD:
            self._press(self._get_vk(self.forward_key))
            time.sleep(self.frame_duration * 3)
        
        elif action == SokuAction.BACKWARD:
            self._press(self._get_vk(self.backward_key))
            time.sleep(self.frame_duration * 3)
        
        elif action == SokuAction.JUMP:
            self._tap(self._get_vk(self.keymap.up), 0.05)
        
        elif action == SokuAction.CROUCH:
            self._press(self._get_vk(self.keymap.down))
            time.sleep(self.frame_duration * 3)
        
        elif action == SokuAction.DASH_FORWARD:
            self._execute_dash(forward=True)
        
        elif action == SokuAction.DASH_BACKWARD:
            self._execute_dash(forward=False)
        
        elif action == SokuAction.HIGH_JUMP:
            self._execute_high_jump()
        
        elif action == SokuAction.FLY:
            self._execute_fly()
        
        # === 站立攻击 ===
        elif action == SokuAction.STAND_A:
            self._tap(self._get_vk(self.keymap.a), 0.05)
        
        elif action == SokuAction.STAND_B:
            self._tap(self._get_vk(self.keymap.b), 0.05)
        
        elif action == SokuAction.STAND_C:
            self._tap(self._get_vk(self.keymap.c), 0.05)
        
        # === 蹲攻击 ===
        elif action == SokuAction.CROUCH_A:
            self._press(self._get_vk(self.keymap.down))
            time.sleep(0.02)
            self._tap(self._get_vk(self.keymap.a), 0.05)
            self._release(self._get_vk(self.keymap.down))
        
        elif action == SokuAction.CROUCH_B:
            self._press(self._get_vk(self.keymap.down))
            time.sleep(0.02)
            self._tap(self._get_vk(self.keymap.b), 0.05)
            self._release(self._get_vk(self.keymap.down))
        
        elif action == SokuAction.CROUCH_C:
            self._press(self._get_vk(self.keymap.down))
            time.sleep(0.02)
            self._tap(self._get_vk(self.keymap.c), 0.05)
            self._release(self._get_vk(self.keymap.down))
        
        # === 前攻击 ===
        elif action == SokuAction.FORWARD_A:
            self._press(self._get_vk(self.forward_key))
            time.sleep(0.02)
            self._tap(self._get_vk(self.keymap.a), 0.05)
            self._release(self._get_vk(self.forward_key))
        
        elif action == SokuAction.FORWARD_B:
            self._press(self._get_vk(self.forward_key))
            time.sleep(0.02)
            self._tap(self._get_vk(self.keymap.b), 0.05)
            self._release(self._get_vk(self.forward_key))
        
        elif action == SokuAction.FORWARD_C:
            self._press(self._get_vk(self.forward_key))
            time.sleep(0.02)
            self._tap(self._get_vk(self.keymap.c), 0.05)
            self._release(self._get_vk(self.forward_key))
        
        # === 必杀技 ===
        elif action == SokuAction.MOTION_236A:
            self._execute_motion([2, 3, 6], SokuButton.A)
        
        elif action == SokuAction.MOTION_236B:
            self._execute_motion([2, 3, 6], SokuButton.B)
        
        elif action == SokuAction.MOTION_623A:
            self._execute_motion([6, 2, 3], SokuButton.A)
        
        elif action == SokuAction.MOTION_623B:
            self._execute_motion([6, 2, 3], SokuButton.B)
        
        elif action == SokuAction.MOTION_214A:
            self._execute_motion([2, 1, 4], SokuButton.A)
        
        elif action == SokuAction.MOTION_214B:
            self._execute_motion([2, 1, 4], SokuButton.B)
        
        # === 防御 ===
        elif action == SokuAction.BLOCK_STAND:
            self._press(self._get_vk(self.backward_key))
            time.sleep(self.frame_duration * 5)
        
        elif action == SokuAction.BLOCK_CROUCH:
            self._press(self._get_vk(self.backward_key))
            self._press(self._get_vk(self.keymap.down))
            time.sleep(self.frame_duration * 5)
        
        # === 空中攻击 ===
        elif action == SokuAction.JUMP_A:
            self._tap(self._get_vk(self.keymap.a), 0.05)
        
        elif action == SokuAction.JUMP_B:
            self._tap(self._get_vk(self.keymap.b), 0.05)
        
        elif action == SokuAction.JUMP_C:
            self._tap(self._get_vk(self.keymap.c), 0.05)
        
        self.release_all()
    
    # === 内部执行方法 ===
    
    def _execute_dash(self, forward: bool = True):
        """执行冲刺"""
        key = self.forward_key if forward else self.backward_key
        vk = self._get_vk(key)
        
        self._tap(vk, 0.02)
        time.sleep(0.02)
        self._press(vk)
        time.sleep(0.15)
        self._release(vk)
    
    def _execute_high_jump(self):
        """执行高跳"""
        self._press(self._get_vk(self.keymap.down))
        time.sleep(0.03)
        self._release(self._get_vk(self.keymap.down))
        time.sleep(0.01)
        self._tap(self._get_vk(self.keymap.up), 0.05)
    
    def _execute_fly(self):
        """执行飞翔"""
        vk_d = self._get_vk(self.keymap.d)
        self._tap(vk_d, 0.03)
        time.sleep(0.03)
        self._tap(vk_d, 0.03)
    
    def _execute_motion(self, directions: List[int], button: SokuButton):
        """
        执行方向指令
        
        directions: 方向序列，如 [2, 3, 6] 表示236
        """
        for d in directions:
            self.input_direction(d, hold=False)
            time.sleep(0.02)
        
        self.tap_button(button, 0.05)
    
    # === 连段执行 ===
    
    def execute_combo(self, actions: List[Tuple[SokuAction, int]]):
        """
        执行连段
        
        actions: [(动作, 等待帧数), ...]
        """
        for action, wait_frames in actions:
            self.execute_action(action)
            time.sleep(wait_frames * self.frame_duration)


# === 测试 ===

if __name__ == "__main__":
    print("输入控制器测试")
    print("3秒后开始...")
    time.sleep(3)
    
    controller = InputController()
    controller.set_facing(True)  # 面向右
    
    print("测试前冲...")
    controller.execute_action(SokuAction.DASH_FORWARD)
    time.sleep(0.5)
    
    print("测试236A...")
    controller.execute_action(SokuAction.MOTION_236A)
    time.sleep(0.5)
    
    print("测试完成")
