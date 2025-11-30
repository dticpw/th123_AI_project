# scripts/train.py
"""
东方非想天则 AI 训练脚本

使用 Stable-Baselines3 的 PPO 算法进行强化学习训练
"""

import os
import sys
import argparse
from datetime import datetime
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import (
    CheckpointCallback, 
    EvalCallback,
    CallbackList
)
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv

from soku_env import SokuEnv


def make_env(player_id: int = 0, frame_skip: int = 4):
    """创建环境工厂函数"""
    def _init():
        env = SokuEnv(
            player_id=player_id,
            frame_skip=frame_skip,
            aggressive_reward=True
        )
        env = Monitor(env)
        return env
    return _init


def train(args):
    """训练主函数"""
    print("=" * 60)
    print("  东方非想天则 AI 训练")
    print("=" * 60)
    
    # 创建目录
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = project_root.parent / "logs" / timestamp
    checkpoint_dir = project_root.parent / "checkpoints" / timestamp
    log_dir.mkdir(parents=True, exist_ok=True)
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\n日志目录: {log_dir}")
    print(f"模型目录: {checkpoint_dir}")
    
    # 创建环境
    print("\n创建环境...")
    env = DummyVecEnv([make_env(args.player_id, args.frame_skip)])
    
    # 创建或加载模型
    if args.resume:
        print(f"\n加载模型: {args.resume}")
        model = PPO.load(args.resume, env=env)
    else:
        print("\n创建新模型...")
        model = PPO(
            policy="MlpPolicy",
            env=env,
            learning_rate=args.learning_rate,
            n_steps=args.n_steps,
            batch_size=args.batch_size,
            n_epochs=args.n_epochs,
            gamma=args.gamma,
            gae_lambda=args.gae_lambda,
            clip_range=args.clip_range,
            ent_coef=args.ent_coef,
            verbose=1,
            tensorboard_log=str(log_dir),
            device="auto",  # 自动选择CPU/GPU
        )
    
    # 回调
    callbacks = []
    
    # 检查点回调
    checkpoint_callback = CheckpointCallback(
        save_freq=args.save_freq,
        save_path=str(checkpoint_dir),
        name_prefix="soku_ppo",
        save_replay_buffer=False,
        save_vecnormalize=True,
    )
    callbacks.append(checkpoint_callback)
    
    # 训练
    print(f"\n开始训练 (总步数: {args.total_timesteps:,})...")
    print("请确保游戏正在运行，并进入对战模式!")
    print("-" * 60)
    
    try:
        model.learn(
            total_timesteps=args.total_timesteps,
            callback=CallbackList(callbacks),
            progress_bar=True,
        )
    except KeyboardInterrupt:
        print("\n\n训练被中断")
    
    # 保存最终模型
    final_path = checkpoint_dir / "final_model"
    model.save(str(final_path))
    print(f"\n模型已保存到: {final_path}")
    
    # 清理
    env.close()
    print("\n训练完成!")


def main():
    parser = argparse.ArgumentParser(description="东方非想天则 AI 训练")
    
    # 基础参数
    parser.add_argument("--player-id", type=int, default=0,
                        help="控制的玩家 (0=1P, 1=2P)")
    parser.add_argument("--frame-skip", type=int, default=4,
                        help="帧跳跃")
    parser.add_argument("--resume", type=str, default=None,
                        help="继续训练的模型路径")
    
    # 训练参数
    parser.add_argument("--total-timesteps", type=int, default=1_000_000,
                        help="总训练步数")
    parser.add_argument("--save-freq", type=int, default=10_000,
                        help="保存频率")
    
    # PPO超参数
    parser.add_argument("--learning-rate", type=float, default=3e-4,
                        help="学习率")
    parser.add_argument("--n-steps", type=int, default=2048,
                        help="每次更新收集的步数")
    parser.add_argument("--batch-size", type=int, default=64,
                        help="批次大小")
    parser.add_argument("--n-epochs", type=int, default=10,
                        help="每次更新的epoch数")
    parser.add_argument("--gamma", type=float, default=0.99,
                        help="折扣因子")
    parser.add_argument("--gae-lambda", type=float, default=0.95,
                        help="GAE lambda")
    parser.add_argument("--clip-range", type=float, default=0.2,
                        help="PPO裁剪范围")
    parser.add_argument("--ent-coef", type=float, default=0.01,
                        help="熵系数")
    
    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()
