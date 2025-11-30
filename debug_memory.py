# debug_memory.py
"""
内存调试工具（更新版）

用于：
1. 验证内存地址是否正确
2. 理解指针链的工作原理
3. 实时监控游戏状态
"""

import time
import argparse
from memory_reader import (
    SokuMemoryReader, 
    AddressConfig,
    debug_pointer_chain,
    monitor_game
)


def menu():
    """交互式菜单"""
    print("\n" + "=" * 60)
    print("  东方非想天则 内存调试工具（更新版）")
    print("=" * 60)
    print()
    print("  1. 实时监控游戏状态")
    print("  2. 调试指针链")
    print("  3. 扫描场景ID变化")
    print("  4. 查看地址映射表")
    print("  5. 验证P1/P2数据")
    print("  0. 退出")
    print()
    
    choice = input("请选择: ").strip()
    return choice


def scan_scene_changes():
    """扫描场景ID变化"""
    reader = SokuMemoryReader()
    if not reader.connect():
        return
    
    print("\n在游戏中切换不同场景，观察ID变化...")
    print("按 Ctrl+C 停止\n")
    
    last_scene = -1
    
    try:
        while True:
            scene = reader.read_scene_id()
            if scene != last_scene:
                print(f"场景变化: {last_scene} -> {scene} ({reader.get_scene_name()})")
                last_scene = scene
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\n停止")


def show_address_map():
    """显示地址映射表"""
    print("\n" + "=" * 60)
    print("  内存地址映射表（更新版 - 基于CE表）")
    print("=" * 60)
    
    print("\n【静态基址】")
    print(f"  战斗管理器:    0x{AddressConfig.BATTLE_MANAGER:08X}")
    print(f"  场景ID:        0x{AddressConfig.SCENE_ID:08X}")
    
    print("\n【场景ID值（更新版）】")
    scenes = {
        0: "启动Logo",
        1: "开场动画",
        2: "标题画面",
        3: "本地选人",
        5: "本地对战 ← 关键!",
        6: "加载中",
        8: "在线选人(服务器)",
        9: "在线选人(客户端)",
        13: "在线对战(主机)",
        14: "在线对战(客户端)",
        15: "在线对战(观战)",
        20: "制作人员"
    }
    for sid, name in scenes.items():
        print(f"  {sid:2d}: {name}")
    
    print("\n【Battle Manager 偏移】")
    print(f"  战斗状态: +0x{AddressConfig.BATTLE_STATE_OFFSET:02X}")
    print(f"  P1(Left): +0x{AddressConfig.P1_OFFSET:02X}")
    print(f"  P2(Right): +0x{AddressConfig.P2_OFFSET:02X}")
    
    print("\n【玩家属性偏移（基于CE表验证）】")
    important_attrs = [
        'x', 'y', 'speed_x', 'speed_y', 'hp', 'spirit', 
        'action_id', 'anim_counter', 'facing', 'card_gauge'
    ]
    for attr in important_attrs:
        if attr in AddressConfig.PLAYER:
            offset, vtype = AddressConfig.PLAYER[attr]
            print(f"  {attr:20s}: +0x{offset:03X} ({vtype})")
    
    print()


def verify_player_data():
    """验证玩家数据读取"""
    reader = SokuMemoryReader()
    if not reader.connect():
        return
    
    print("\n请进入对战模式...")
    print("(本地对战 = 场景5, 在线对战 = 场景13/14)")
    
    while not reader.is_in_battle():
        scene_name = reader.get_scene_name()
        print(f"\r等待中... 当前场景: {scene_name:20s}", end='')
        time.sleep(0.5)
    
    print("\n\n" + "=" * 60)
    print("  验证玩家数据")
    print("=" * 60)
    
    # 读取原始指针
    battle_mgr = reader.pm.read_int(AddressConfig.BATTLE_MANAGER)
    print(f"\nBattleManager: 0x{battle_mgr:08X}")
    
    if battle_mgr == 0:
        print("错误: BattleManager指针为空!")
        return
    
    p1_ptr = reader.pm.read_int(battle_mgr + AddressConfig.P1_OFFSET)
    p2_ptr = reader.pm.read_int(battle_mgr + AddressConfig.P2_OFFSET)
    print(f"P1对象: 0x{p1_ptr:08X}")
    print(f"P2对象: 0x{p2_ptr:08X}")
    
    if p1_ptr == 0 or p2_ptr == 0:
        print("错误: 玩家对象指针为空!")
        return
    
    # 读取关键属性
    print("\n【P1关键属性】")
    attrs_to_check = [
        ('x', 0xEC, 'float'),
        ('y', 0xF0, 'float'),
        ('speed_x', 0xF4, 'float'),
        ('hp', 0x184, 'short'),
        ('spirit', 0x49E, 'short'),
        ('action_id', 0x13C, 'short'),
        ('anim_counter', 0x140, 'short'),
        ('facing', 0x104, 'byte'),
    ]
    
    for name, offset, vtype in attrs_to_check:
        try:
            addr = p1_ptr + offset
            if vtype == 'float':
                value = reader.pm.read_float(addr)
                print(f"  {name:15s}: {value:10.2f} @ 0x{addr:08X}")
            elif vtype == 'short':
                value = reader.pm.read_short(addr)
                print(f"  {name:15s}: {value:10d} @ 0x{addr:08X}")
            elif vtype == 'byte':
                value = reader.pm.read_uchar(addr)
                print(f"  {name:15s}: {value:10d} @ 0x{addr:08X}")
        except Exception as e:
            print(f"  {name:15s}: 读取失败 ({e})")
    
    print("\n【P2关键属性】")
    for name, offset, vtype in attrs_to_check[:5]:
        try:
            addr = p2_ptr + offset
            if vtype == 'float':
                value = reader.pm.read_float(addr)
                print(f"  {name:15s}: {value:10.2f}")
            elif vtype == 'short':
                value = reader.pm.read_short(addr)
                print(f"  {name:15s}: {value:10d}")
        except:
            print(f"  {name:15s}: 读取失败")
    
    print("\n" + "=" * 60)
    print("验证说明:")
    print("  ✓ HP应该在0-10000之间")
    print("  ✓ 坐标应该在-600到600之间")
    print("  ✓ 灵力应该在0-1000之间")
    print("  ✓ 如果数据合理，说明地址配置正确!")
    print("=" * 60)


def continuous_monitor():
    """连续监控（更详细）"""
    reader = SokuMemoryReader()
    if not reader.connect():
        return
    
    print("\n详细监控中... (Ctrl+C 停止)")
    print("=" * 80)
    
    try:
        while True:
            state = reader.read_game_state()
            scene_name = reader.get_scene_name()
            
            print(f"\r场景: {scene_name:15s} ", end='')
            
            if state.in_battle:
                p1, p2 = state.p1, state.p2
                print(f"| P1: HP={p1.hp:5d} 灵={p1.spirit:4d} 动作={p1.action_id:3d} "
                      f"坐标=({p1.x:6.1f}, {p1.y:6.1f}) "
                      f"| P2: HP={p2.hp:5d} 灵={p2.spirit:4d} "
                      f"| 距离={abs(p1.x - p2.x):5.1f}", end='')
            else:
                print(" " * 50, end='')
            
            time.sleep(0.05)
            
    except KeyboardInterrupt:
        print("\n\n监控停止")


def main():
    parser = argparse.ArgumentParser(description="内存调试工具（更新版）")
    parser.add_argument("--auto", type=str, 
                        choices=["monitor", "debug", "scan", "map", "verify", "detail"],
                        help="自动执行指定功能")
    
    args = parser.parse_args()
    
    if args.auto:
        if args.auto == "monitor":
            monitor_game()
        elif args.auto == "debug":
            debug_pointer_chain()
        elif args.auto == "scan":
            scan_scene_changes()
        elif args.auto == "map":
            show_address_map()
        elif args.auto == "verify":
            verify_player_data()
        elif args.auto == "detail":
            continuous_monitor()
        return
    
    # 交互式菜单
    while True:
        choice = menu()
        
        if choice == "1":
            continuous_monitor()
        elif choice == "2":
            debug_pointer_chain()
        elif choice == "3":
            scan_scene_changes()
        elif choice == "4":
            show_address_map()
        elif choice == "5":
            verify_player_data()
        elif choice == "0":
            print("退出")
            break
        else:
            print("无效选项")


if __name__ == "__main__":
    main()
