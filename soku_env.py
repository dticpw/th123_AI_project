# env/soku_env.py
"""
东方非想天则 Gymnasium 环境 (更新版)

更新内容:
- 适配新的场景ID
- 增强观测空间
- 改进奖励函数
"""

import gymnasium as gym
from gymnasium import spaces
import numpy as np
from typing import Optional, Tuple, Dict, Any
import time
import sys
import os

# 导入核心模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from memory_reader import SokuMemoryReader, GameState, PlayerState
from input_controller import InputController, SokuAction, KeyMapping


class SokuEnv(gym.Env):
    """
    东方非想天则强化学习环境
    
    观测空间: 游戏状态的数值表示
    动作空间: 离散的格斗游戏操作
    奖励: 基于伤害、距离、连段等因素
    """
    
    metadata = {"render_modes": ["human"], "render_fps": 60}
    
    def __init__(
        self,
        player_id: int = 0,
        render_mode: Optional[str] = None,
        max_episode_steps: int = 5400,
        frame_skip: int = 4,
        aggressive_reward: bool = True,
    ):
        super().__init__()
        
        self.player_id = player_id
        self.enemy_id = 1 - player_id
        self.render_mode = render_mode
        self.max_episode_steps = max_episode_steps
        self.frame_skip = frame_skip
        self.aggressive_reward = aggressive_reward
        
        # 核心组件
        self.memory_reader = SokuMemoryReader()
        self.input_controller = InputController()
        
        # 状态跟踪
        self.current_step = 0
        self.prev_state: Optional[GameState] = None
        self.episode_damage_dealt = 0
        self.episode_damage_taken = 0
        self.episode_spirit_used = 0
        
        # === 定义观测空间（扩展版）===
        self.observation_space = spaces.Box(
            low=-np.inf,
            high=np.inf,
            shape=(28,),  # 扩展到28维
            dtype=np.float32
        )
        
        # === 定义动作空间 ===
        self.action_space = spaces.Discrete(len(SokuAction))
        self.action_map = list(SokuAction)
    
    def _connect(self) -> bool:
        """连接到游戏"""
        if not self.memory_reader.is_connected():
            return self.memory_reader.connect()
        return True
    
    def _get_observation(self) -> np.ndarray:
        """
        获取观测向量（扩展版）
        
        新增:
        - 重力信息
        - 灵力恢复延迟
        - 动画计数器
        - 卡片槽
        """
        state = self.memory_reader.read_game_state()
        
        if not state.in_battle:
            return np.zeros(28, dtype=np.float32)
        
        my = state.p1 if self.player_id == 0 else state.p2
        enemy = state.p2 if self.player_id == 0 else state.p1
        
        # 归一化常数
        screen_width = 1280.0
        screen_height = 960.0
        max_speed = 20.0
        max_hp = 10000.0
        max_spirit = 1000.0
        
        # 更新面向方向
        self.input_controller.set_facing(enemy.x > my.x)
        
        obs = np.array([
            # === 己方状态 (0-13) ===
            my.x / screen_width,
            my.y / screen_height,
            my.speed_x / max_speed,
            my.speed_y / max_speed,
            my.gravity_y / 2.0,  # 重力通常较小
            my.hp / max_hp,
            my.spirit / max_spirit,
            my.spirit_regen_delay / 60.0,
            my.action_id / 1000.0,
            my.anim_counter / 60.0,
            float(my.hitstun) / 60.0,
            float(my.blockstun) / 60.0,
            float(my.facing),
            my.card_gauge / 1000.0,
            
            # === 敌方状态 (14-24) ===
            enemy.x / screen_width,
            enemy.y / screen_height,
            enemy.speed_x / max_speed,
            enemy.speed_y / max_speed,
            enemy.hp / max_hp,
            enemy.spirit / max_spirit,
            enemy.action_id / 1000.0,
            enemy.anim_counter / 60.0,
            float(enemy.hitstun) / 60.0,
            float(enemy.blockstun) / 60.0,
            enemy.card_gauge / 1000.0,
            
            # === 相对信息 (25-27) ===
            (enemy.x - my.x) / screen_width,  # 相对X
            (enemy.y - my.y) / screen_height,  # 相对Y
            abs(enemy.x - my.x) / screen_width,  # 绝对距离
        ], dtype=np.float32)
        
        return obs
    
    def _calculate_reward(self, prev_state: GameState, curr_state: GameState, 
                          action: int) -> float:
        """
        计算奖励（改进版）
        
        奖励设计理念:
        1. 造成伤害 >> 一切
        2. 进攻性行为鼓励（接近、攻击）
        3. 资源管理（灵力）
        4. 连段额外奖励
        5. 防守惩罚（被动挨打）
        """
        reward = 0.0
        
        my_prev = prev_state.p1 if self.player_id == 0 else prev_state.p2
        my_curr = curr_state.p1 if self.player_id == 0 else curr_state.p2
        enemy_prev = prev_state.p2 if self.player_id == 0 else prev_state.p1
        enemy_curr = curr_state.p2 if self.player_id == 0 else curr_state.p1
        
        # === 1. 伤害奖励（核心）===
        damage_dealt = enemy_prev.hp - enemy_curr.hp
        damage_taken = my_prev.hp - my_curr.hp
        
        if damage_dealt > 0:
            reward += damage_dealt * 0.002  # 提高伤害权重
            self.episode_damage_dealt += damage_dealt
        
        if damage_taken > 0:
            reward -= damage_taken * 0.0015  # 受伤惩罚稍轻
            self.episode_damage_taken += damage_taken
        
        # === 2. 进攻性奖励 ===
        if self.aggressive_reward:
            distance_prev = abs(my_prev.x - enemy_prev.x)
            distance_curr = abs(my_curr.x - enemy_curr.x)
            
            # 接近敌人
            if distance_curr < distance_prev:
                reward += 0.002 * (distance_prev - distance_curr)
            
            # 近距离主动进攻
            if distance_curr < 200:
                if self._is_attack_action(action):
                    reward += 0.03
                
                # 在对手面前造成伤害更值钱
                if damage_dealt > 0:
                    reward += 0.05
            
            # 命中确认（敌人进入受击硬直）
            if enemy_curr.hitstun > enemy_prev.hitstun:
                reward += 0.15
            
            # 连段奖励（基于真实连击数）
            if my_curr.combo_count > my_prev.combo_count:
                combo_bonus = 0.1 * my_curr.combo_count
                reward += combo_bonus
        
        # === 3. 资源管理 ===
        # 灵力使用（进攻时）
        spirit_used = my_prev.spirit - my_curr.spirit
        if spirit_used > 0 and distance_curr < 300:
            self.episode_spirit_used += spirit_used
            reward += 0.01  # 鼓励使用技能
        
        # 灵力耗尽惩罚
        if my_curr.spirit < 100:
            reward -= 0.01
        
        # === 4. 惩罚 ===
        # 被动挨打
        if my_curr.hitstun > 0:
            reward -= 0.02
        
        # 被连段惩罚加重
        if my_curr.hitstun > 10:
            reward -= 0.05
        
        # 远距离不作为
        if distance_curr > 500 and action == SokuAction.NEUTRAL:
            reward -= 0.005
        
        # === 5. 终局奖励 ===
        if enemy_curr.hp <= 0:
            reward += 10.0  # 胜利大奖励
        if my_curr.hp <= 0:
            reward -= 10.0  # 失败大惩罚
        
        return reward
    
    def _is_attack_action(self, action: int) -> bool:
        """判断是否是攻击动作"""
        attack_actions = [
            SokuAction.STAND_A, SokuAction.STAND_B, SokuAction.STAND_C,
            SokuAction.CROUCH_A, SokuAction.CROUCH_B, SokuAction.CROUCH_C,
            SokuAction.FORWARD_A, SokuAction.FORWARD_B, SokuAction.FORWARD_C,
            SokuAction.JUMP_A, SokuAction.JUMP_B, SokuAction.JUMP_C,
            SokuAction.MOTION_236A, SokuAction.MOTION_236B,
            SokuAction.MOTION_623A, SokuAction.MOTION_623B,
            SokuAction.MOTION_214A, SokuAction.MOTION_214B,
        ]
        return SokuAction(action) in attack_actions
    
    def _check_terminated(self, state: GameState) -> bool:
        """检查回合是否结束"""
        if not state.in_battle:
            return True
        
        my = state.p1 if self.player_id == 0 else state.p2
        enemy = state.p2 if self.player_id == 0 else state.p1
        
        if my.hp <= 0 or enemy.hp <= 0:
            return True
        
        return False
    
    def _check_truncated(self) -> bool:
        """检查是否超时"""
        return self.current_step >= self.max_episode_steps
    
    def reset(
        self, 
        seed: Optional[int] = None, 
        options: Optional[Dict[str, Any]] = None
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        """重置环境"""
        super().reset(seed=seed)
        
        # 连接游戏
        if not self._connect():
            raise RuntimeError("无法连接到游戏进程")
        
        # 等待进入对战
        print("等待进入对战...")
        wait_count = 0
        while not self.memory_reader.is_in_battle():
            time.sleep(0.1)
            wait_count += 1
            if wait_count % 10 == 0:
                scene_name = self.memory_reader.get_scene_name()
                print(f"当前场景: {scene_name}")
            if wait_count > 300:  # 30秒超时
                raise RuntimeError("等待对战超时")
        
        print("对战开始!")
        
        # 重置状态
        self.current_step = 0
        self.episode_damage_dealt = 0
        self.episode_damage_taken = 0
        self.episode_spirit_used = 0
        self.prev_state = self.memory_reader.read_game_state()
        
        # 释放所有按键
        self.input_controller.release_all()
        
        observation = self._get_observation()
        info = {
            "damage_dealt": 0, 
            "damage_taken": 0,
            "spirit_used": 0
        }
        
        return observation, info
    
    def step(self, action: int) -> Tuple[np.ndarray, float, bool, bool, Dict[str, Any]]:
        """执行一步"""
        # 执行动作
        soku_action = SokuAction(action)
        self.input_controller.execute_action(soku_action)
        
        # 帧跳跃
        for _ in range(self.frame_skip):
            time.sleep(1/60)
        
        # 获取新状态
        curr_state = self.memory_reader.read_game_state()
        
        # 计算奖励
        reward = self._calculate_reward(self.prev_state, curr_state, action)
        
        # 更新状态
        self.prev_state = curr_state
        self.current_step += 1
        
        # 检查结束条件
        terminated = self._check_terminated(curr_state)
        truncated = self._check_truncated()
        
        # 获取观测
        observation = self._get_observation()
        
        # 额外信息
        my = curr_state.p1 if self.player_id == 0 else curr_state.p2
        enemy = curr_state.p2 if self.player_id == 0 else curr_state.p1
        
        info = {
            "damage_dealt": self.episode_damage_dealt,
            "damage_taken": self.episode_damage_taken,
            "spirit_used": self.episode_spirit_used,
            "step": self.current_step,
            "my_hp": my.hp,
            "enemy_hp": enemy.hp,
            "my_spirit": my.spirit,
            "distance": abs(my.x - enemy.x),
        }
        
        return observation, reward, terminated, truncated, info
    
    def render(self):
        """渲染（游戏本身就是可视化的）"""
        pass
    
    def close(self):
        """关闭环境"""
        self.input_controller.release_all()
        self.memory_reader.disconnect()


# === 测试环境 ===

def test_env():
    """测试环境"""
    print("创建环境...")
    env = SokuEnv(player_id=0, aggressive_reward=True)
    
    print("重置环境...")
    obs, info = env.reset()
    print(f"观测维度: {obs.shape}")
    print(f"动作空间: {env.action_space}")
    
    print("\n开始随机动作测试 (10步)...")
    for i in range(10):
        action = env.action_space.sample()
        obs, reward, terminated, truncated, info = env.step(action)
        
        print(f"步骤{i+1}: 动作={SokuAction(action).name:15s}, "
              f"奖励={reward:+.4f}, "
              f"我方HP={info['my_hp']:5d}, 敌方HP={info['enemy_hp']:5d}, "
              f"距离={info['distance']:.1f}")
        
        if terminated or truncated:
            print("回合结束!")
            break
    
    env.close()
    print("测试完成")


if __name__ == "__main__":
    test_env()
