# scripts/play.py
"""
使用训练好的模型进行实时对战
"""

import os
import sys
import argparse
import time
from pathlib import Path

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from stable_baselines3 import PPO
import numpy as np

from soku_env import SokuEnv
from input_controller import SokuAction


def play(args):
    """使用训练好的模型进行对战"""
    print("=" * 60)
    print("  东方非想天则 AI 对战")
    print("=" * 60)
    
    # 加载模型
    print(f"\n加载模型: {args.model}")
    model = PPO.load(args.model)
    
    # 创建环境
    print("创建环境...")
    env = SokuEnv(
        player_id=args.player_id,
        frame_skip=args.frame_skip,
        aggressive_reward=True
    )
    
    # 统计
    total_episodes = 0
    wins = 0
    losses = 0
    total_damage_dealt = 0
    total_damage_taken = 0
    
    try:
        while total_episodes < args.episodes:
            print(f"\n--- 第 {total_episodes + 1} 回合 ---")
            
            obs, info = env.reset()
            episode_reward = 0
            step = 0
            
            while True:
                # 模型预测
                action, _ = model.predict(obs, deterministic=args.deterministic)
                
                # 执行动作
                obs, reward, terminated, truncated, info = env.step(action)
                episode_reward += reward
                step += 1
                
                # 显示状态
                if step % 30 == 0:  # 每半秒显示一次
                    print(f"\r步骤{step:4d} | 动作: {SokuAction(action).name:15s} | "
                          f"我方HP: {info['my_hp']:5d} | 敌方HP: {info['enemy_hp']:5d} | "
                          f"奖励: {episode_reward:+.2f}", end='')
                
                if terminated or truncated:
                    break
            
            # 回合结束
            total_episodes += 1
            total_damage_dealt += info['damage_dealt']
            total_damage_taken += info['damage_taken']
            
            # 判断胜负
            if info['enemy_hp'] <= 0:
                wins += 1
                result = "胜利!"
            elif info['my_hp'] <= 0:
                losses += 1
                result = "失败"
            else:
                result = "平局"
            
            print(f"\n回合结束: {result}")
            print(f"  伤害输出: {info['damage_dealt']}")
            print(f"  伤害承受: {info['damage_taken']}")
            print(f"  总奖励: {episode_reward:.2f}")
            
            time.sleep(2)  # 等待下一回合
    
    except KeyboardInterrupt:
        print("\n\n中断")
    
    finally:
        env.close()
    
    # 最终统计
    print("\n" + "=" * 60)
    print("  最终统计")
    print("=" * 60)
    print(f"  总回合数: {total_episodes}")
    print(f"  胜利: {wins}")
    print(f"  失败: {losses}")
    if total_episodes > 0:
        print(f"  胜率: {wins/total_episodes*100:.1f}%")
        print(f"  平均伤害输出: {total_damage_dealt/total_episodes:.0f}")
        print(f"  平均伤害承受: {total_damage_taken/total_episodes:.0f}")


def random_agent(args):
    """随机动作测试"""
    print("随机动作测试...")
    
    env = SokuEnv(player_id=args.player_id)
    
    try:
        obs, info = env.reset()
        total_reward = 0
        
        for step in range(1000):
            action = env.action_space.sample()
            obs, reward, terminated, truncated, info = env.step(action)
            total_reward += reward
            
            if step % 60 == 0:
                print(f"步骤{step}: 奖励累计={total_reward:.2f}, "
                      f"我方HP={info['my_hp']}, 敌方HP={info['enemy_hp']}")
            
            if terminated or truncated:
                print(f"\n回合结束! 总奖励: {total_reward:.2f}")
                break
    
    except KeyboardInterrupt:
        pass
    
    finally:
        env.close()


def main():
    parser = argparse.ArgumentParser(description="东方非想天则 AI 对战")
    
    subparsers = parser.add_subparsers(dest="command", help="子命令")
    
    # play 子命令
    play_parser = subparsers.add_parser("model", help="使用训练好的模型")
    play_parser.add_argument("model", type=str, help="模型路径")
    play_parser.add_argument("--player-id", type=int, default=0)
    play_parser.add_argument("--frame-skip", type=int, default=4)
    play_parser.add_argument("--episodes", type=int, default=10)
    play_parser.add_argument("--deterministic", action="store_true",
                             help="使用确定性策略")
    
    # random 子命令
    random_parser = subparsers.add_parser("random", help="随机动作测试")
    random_parser.add_argument("--player-id", type=int, default=0)
    
    args = parser.parse_args()
    
    if args.command == "model":
        play(args)
    elif args.command == "random":
        random_agent(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
