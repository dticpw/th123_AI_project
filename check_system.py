#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
系统检查脚本
验证所有依赖和配置是否正确
"""

import sys
import os

def check_python_version():
    """检查Python版本"""
    print("检查Python版本...", end=' ')
    version = sys.version_info
    if version.major == 3 and version.minor >= 8:
        print(f"✓ Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"✗ Python {version.major}.{version.minor}.{version.micro} (需要 >= 3.8)")
        return False


def check_dependencies():
    """检查依赖包"""
    deps = {
        'pymem': 'pymem',
        'numpy': 'numpy',
        'gymnasium': 'gymnasium',
        'stable_baselines3': 'stable-baselines3',
        'torch': 'torch',
    }
    
    all_ok = True
    
    for module, package in deps.items():
        print(f"检查 {package:20s}...", end=' ')
        try:
            __import__(module)
            print("✓")
        except ImportError:
            print(f"✗ (请运行: pip install {package})")
            all_ok = False
    
    return all_ok


def check_game_process():
    """检查游戏进程"""
    print("\n检查游戏进程...", end=' ')
    try:
        import pymem
        try:
            pm = pymem.Pymem("th123.exe")
            pid = pm.process_id
            pm.close_process()
            print(f"✓ 找到进程 (PID: {pid})")
            return True
        except pymem.exception.ProcessNotFound:
            print("✗ 未找到 th123.exe")
            print("  请先启动游戏!")
            return False
    except ImportError:
        print("✗ pymem 未安装")
        return False


def check_admin_privileges():
    """检查管理员权限"""
    print("检查管理员权限...", end=' ')
    try:
        import ctypes
        is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
        if is_admin:
            print("✓ 已获得管理员权限")
            return True
        else:
            print("✗ 需要管理员权限")
            print("  请右键 → 以管理员身份运行")
            return False
    except:
        print("✗ 无法检查（可能不是Windows）")
        return False


def check_modules():
    """检查自定义模块"""
    print("\n检查项目模块...")
    modules = [
        'memory_reader.py',
        'input_controller.py',
        'soku_env.py',
        'train.py',
        'play.py',
        'debug_memory.py',
    ]
    
    all_ok = True
    for module in modules:
        print(f"  {module:25s}...", end=' ')
        if os.path.exists(module):
            print("✓")
        else:
            print("✗ 文件不存在")
            all_ok = False
    
    return all_ok


def test_memory_reader():
    """测试内存读取"""
    print("\n测试内存读取功能...")
    try:
        from memory_reader import SokuMemoryReader
        
        reader = SokuMemoryReader()
        if not reader.connect():
            print("  ✗ 无法连接到游戏")
            return False
        
        scene_id = reader.read_scene_id()
        scene_name = reader.get_scene_name()
        print(f"  当前场景: {scene_name} (ID={scene_id})")
        
        if reader.is_in_battle():
            print("  ✓ 检测到对战状态")
            
            p1 = reader.read_player_state(0)
            if p1:
                print(f"  P1数据: HP={p1.hp}, 坐标=({p1.x:.1f}, {p1.y:.1f})")
                
                # 验证数据合理性
                if 0 <= p1.hp <= 10000 and -1000 <= p1.x <= 1000:
                    print("  ✓ 数据看起来合理")
                    return True
                else:
                    print("  ✗ 数据异常，可能需要重新配置地址")
                    return False
        else:
            print("  提示: 请进入对战模式以完整测试")
            return True
            
    except Exception as e:
        print(f"  ✗ 错误: {e}")
        return False


def main():
    """主函数"""
    print("=" * 60)
    print("  东方非想天则 AI - 系统检查")
    print("=" * 60)
    print()
    
    results = []
    
    # 1. Python版本
    results.append(("Python版本", check_python_version()))
    
    # 2. 依赖包
    print()
    results.append(("依赖包", check_dependencies()))
    
    # 3. 游戏进程
    results.append(("游戏进程", check_game_process()))
    
    # 4. 管理员权限
    results.append(("管理员权限", check_admin_privileges()))
    
    # 5. 项目模块
    results.append(("项目模块", check_modules()))
    
    # 6. 内存读取
    if results[2][1] and results[3][1]:  # 游戏运行且有权限
        results.append(("内存读取", test_memory_reader()))
    
    # 总结
    print("\n" + "=" * 60)
    print("  检查结果")
    print("=" * 60)
    
    all_ok = True
    for name, ok in results:
        status = "✓" if ok else "✗"
        print(f"  {status} {name}")
        if not ok:
            all_ok = False
    
    print()
    if all_ok:
        print("✓ 所有检查通过！可以开始训练。")
        print("\n下一步:")
        print("  1. 进入游戏对战模式")
        print("  2. 运行: python train.py --total-timesteps 100000")
    else:
        print("✗ 存在问题，请根据上述提示解决。")
        print("\n常见问题:")
        print("  - 缺少依赖: pip install -r requirements.txt")
        print("  - 游戏未运行: 启动 th123.exe")
        print("  - 权限不足: 右键 → 以管理员身份运行")
    
    print("=" * 60)
    
    return all_ok


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
