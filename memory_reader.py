# core/memory_reader.py
"""
东方非想天则内存读取器 (更新版)
支持指针链解析，解决动态地址问题

更新内容：
- 修正场景ID映射（基于最新版本）
- 整合CE表中的准确地址
- 添加更多游戏状态字段
"""

import pymem
import pymem.process
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
import time


@dataclass
class PlayerState:
    """玩家状态数据"""
    # 基础属性
    x: float = 0.0
    y: float = 0.0
    speed_x: float = 0.0
    speed_y: float = 0.0
    gravity_x: float = 0.0
    gravity_y: float = 0.0
    
    # 角色状态
    hp: int = 10000
    max_hp: int = 10000
    spirit: int = 1000  # 灵力（orbs）
    max_spirit: int = 1000
    spirit_regen_delay: int = 0
    
    # 动画/动作
    action_id: int = 0  # 当前动作ID
    action_block_id: int = 0
    anim_counter: int = 0  # 动画帧计数
    anim_counter_max: int = 0
    frame_count: int = 0
    
    # 受击状态
    hitstun: int = 0
    blockstun: int = 0
    
    # 方向和位置
    facing: int = 1  # 1=右, -1=左（实际是byte，0或1）
    scale_x: float = 1.0
    scale_y: float = 1.0
    
    # 连段和卡片
    combo_count: int = 0
    card_gauge: int = 0
    hand_cards_max: int = 5
    
    # 其他
    air_dash_count: int = 0
    charged: bool = False


@dataclass
class GameState:
    """完整游戏状态"""
    scene_id: int = 0
    in_battle: bool = False
    battle_state: int = 0  # 战斗内部状态
    time_left: int = 99
    weather: int = 0
    weather_counter: int = 0
    p1: PlayerState = field(default_factory=PlayerState)
    p2: PlayerState = field(default_factory=PlayerState)


class AddressConfig:
    """
    内存地址配置 (更新版)
    
    基于:
    1. CE表 (th123_CE_sheet_Giuroll_0_6_18)
    2. 最新场景ID映射
    """
    
    # === 静态基址 ===
    BATTLE_MANAGER = 0x008985E4     # 战斗管理器指针（CE表确认）
    SCENE_ID = 0x008A0044           # 场景ID（待验证）
    
    # === 场景ID值 (更新版) ===
    SCENE_LOGO = 0          # 启动Logo
    SCENE_OPENING = 1       # 开场动画
    SCENE_TITLE = 2         # 标题画面
    SCENE_SELECT = 3        # 本地角色选择
    SCENE_UNKNOWN_4 = 4     # 未知
    SCENE_BATTLE = 5        # 本地对战 ← 关键!
    SCENE_LOADING = 6       # 加载本地游戏
    SCENE_UNKNOWN_7 = 7     # 未知
    SCENE_SELECTSV = 8      # 在线角色选择（服务器）
    SCENE_SELECTCL = 9      # 在线角色选择（客户端）
    SCENE_LOADINGSV = 10    # 在线加载（主机）
    SCENE_LOADINGCL = 11    # 在线加载（客户端）
    SCENE_LOADINGWATCH = 12 # 在线加载（观战）
    SCENE_BATTLESV = 13     # 在线对战（主机）
    SCENE_BATTLECL = 14     # 在线对战（客户端）
    SCENE_BATTLEWATCH = 15  # 在线对战（观战）
    SCENE_SELECTSCENARIO = 16  # 选择剧情
    SCENE_ENDING = 20       # 制作人员名单
    
    # === Battle Manager 偏移 ===
    BATTLE_STATE_OFFSET = 0x88      # 战斗状态
    P1_OFFSET = 0x0C                # P1对象指针（LeftChrMgr）
    P2_OFFSET = 0x10                # P2对象指针（RightChrMgr）
    
    # === 玩家属性偏移 (基于CE表) ===
    PLAYER = {
        # 位置和移动 (Float)
        'x': (0xEC, 'float'),
        'y': (0xF0, 'float'),
        'speed_x': (0xF4, 'float'),
        'speed_y': (0xF8, 'float'),
        'gravity_x': (0xFC, 'float'),
        'gravity_y': (0x100, 'float'),
        
        # 方向和缩放
        'facing': (0x104, 'byte'),      # 面向方向
        'scale_x': (0x11C, 'float'),
        'scale_y': (0x120, 'float'),
        
        # 动画相关
        'action_id': (0x13C, 'short'),          # 动作ID
        'action_block_id': (0x13E, 'short'),    # 动作块ID
        'anim_counter': (0x140, 'short'),       # 动画计数器
        'anim_counter_max': (0x148, 'short'),   # 动画最大帧
        'frame_count': (0x144, 'short'),        # 帧计数（待确认）
        
        # 生命和资源
        'hp': (0x184, 'short'),             # 血量
        'spirit': (0x49E, 'short'),         # 灵力
        'max_spirit': (0x4A0, 'short'),     # 最大灵力
        'spirit_regen_delay': (0x4A2, 'short'),  # 灵力恢复延迟
        
        # 受击状态（需要验证）
        'hitstun': (0x196, 'short'),
        'blockstun': (0x198, 'short'),
        
        # 卡片系统
        'card_gauge': (0x5E4, 'short'),     # 卡片槽
        'hand_cards_max': (0x5F0, 'int'),   # 手牌上限
        
        # 连段（需要验证）
        'combo_count': (0x4B4, 'short'),
        
        # 其他
        'air_dash_count': (0x49B, 'byte'),
    }


class PointerChainReader:
    """指针链读取器"""
    
    def __init__(self, pm: pymem.Pymem):
        self.pm = pm
    
    def read_pointer_chain(self, base_address: int, offsets: List[int]) -> int:
        """
        读取指针链，返回最终地址
        
        Args:
            base_address: 起始静态地址
            offsets: 偏移量列表
        
        Returns:
            最终计算出的动态地址
        """
        try:
            address = self.pm.read_int(base_address)
            if address == 0:
                return 0
            
            for offset in offsets[:-1]:
                address = self.pm.read_int(address + offset)
                if address == 0:
                    return 0
            
            if offsets:
                address += offsets[-1]
            
            return address
        except Exception:
            return 0
    
    def read_pointer_value(self, base_address: int, offsets: List[int], 
                           value_type: str = 'int') -> Any:
        """读取指针链末端的值"""
        try:
            # 计算最终地址
            if len(offsets) == 0:
                final_address = base_address
            elif len(offsets) == 1:
                ptr = self.pm.read_int(base_address)
                if ptr == 0:
                    return None
                final_address = ptr + offsets[0]
            else:
                address = self.pm.read_int(base_address)
                if address == 0:
                    return None
                
                for offset in offsets[:-1]:
                    address = self.pm.read_int(address + offset)
                    if address == 0:
                        return None
                
                final_address = address + offsets[-1]
            
            # 读取值
            if value_type == 'int':
                return self.pm.read_int(final_address)
            elif value_type == 'float':
                return self.pm.read_float(final_address)
            elif value_type == 'short':
                return self.pm.read_short(final_address)
            elif value_type == 'byte':
                return self.pm.read_uchar(final_address)
            elif value_type == 'uint':
                return self.pm.read_uint(final_address)
            else:
                return self.pm.read_int(final_address)
                
        except Exception:
            return None


class SokuMemoryReader:
    """非想天则内存读取器（更新版）"""
    
    def __init__(self, process_name: str = "th123.exe"):
        self.process_name = process_name
        self.pm: Optional[pymem.Pymem] = None
        self.ptr_reader: Optional[PointerChainReader] = None
        self.config = AddressConfig()
        self._connected = False
    
    def connect(self) -> bool:
        """连接到游戏进程"""
        try:
            self.pm = pymem.Pymem(self.process_name)
            self.ptr_reader = PointerChainReader(self.pm)
            self._connected = True
            print(f"✓ 已连接到 {self.process_name} (PID: {self.pm.process_id})")
            return True
        except pymem.exception.ProcessNotFound:
            print(f"✗ 未找到进程 {self.process_name}")
            return False
        except Exception as e:
            print(f"✗ 连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开连接"""
        if self.pm:
            try:
                self.pm.close_process()
            except:
                pass
        self._connected = False
    
    def is_connected(self) -> bool:
        return self._connected
    
    # === 基础读取方法 ===
    
    def read_scene_id(self) -> int:
        """读取场景ID"""
        try:
            return self.pm.read_int(self.config.SCENE_ID)
        except:
            return 0
    
    def is_in_battle(self) -> bool:
        """检测是否在对战中"""
        scene = self.read_scene_id()
        # 本地对战或在线对战
        return scene in [
            self.config.SCENE_BATTLE,        # 5: 本地对战
            self.config.SCENE_BATTLESV,      # 13: 在线对战（主机）
            self.config.SCENE_BATTLECL,      # 14: 在线对战（客户端）
        ]
    
    def read_battle_state(self) -> int:
        """读取战斗状态"""
        try:
            return self.ptr_reader.read_pointer_value(
                self.config.BATTLE_MANAGER,
                [self.config.BATTLE_STATE_OFFSET],
                'byte'
            ) or 0
        except:
            return 0
    
    # === 玩家状态读取 ===
    
    def _get_player_base(self, player_id: int) -> int:
        """获取玩家对象的动态基址"""
        offset = self.config.P1_OFFSET if player_id == 0 else self.config.P2_OFFSET
        return self.ptr_reader.read_pointer_chain(
            self.config.BATTLE_MANAGER, 
            [offset]
        )
    
    def read_player_state(self, player_id: int) -> Optional[PlayerState]:
        """读取玩家完整状态"""
        if not self.is_in_battle():
            return None
        
        player_base = self._get_player_base(player_id)
        if player_base == 0:
            return None
        
        try:
            state = PlayerState()
            
            # 遍历所有属性
            for attr, (offset, value_type) in self.config.PLAYER.items():
                try:
                    if value_type == 'float':
                        value = self.pm.read_float(player_base + offset)
                    elif value_type == 'short':
                        value = self.pm.read_short(player_base + offset)
                    elif value_type == 'byte':
                        value = self.pm.read_uchar(player_base + offset)
                    else:
                        value = self.pm.read_int(player_base + offset)
                    
                    setattr(state, attr, value)
                except:
                    pass
            
            # 设置最大血量
            state.max_hp = 10000
            
            return state
            
        except Exception as e:
            print(f"读取玩家{player_id}状态失败: {e}")
            return None
    
    def read_game_state(self) -> GameState:
        """读取完整游戏状态"""
        state = GameState()
        
        state.scene_id = self.read_scene_id()
        state.in_battle = self.is_in_battle()
        
        if state.in_battle:
            state.battle_state = self.read_battle_state()
            
            p1 = self.read_player_state(0)
            p2 = self.read_player_state(1)
            
            if p1:
                state.p1 = p1
            if p2:
                state.p2 = p2
        
        return state
    
    # === 便捷方法 ===
    
    def get_distance(self) -> float:
        """获取双方水平距离"""
        if not self.is_in_battle():
            return 0.0
        
        p1 = self.read_player_state(0)
        p2 = self.read_player_state(1)
        
        if p1 and p2:
            return abs(p1.x - p2.x)
        return 0.0
    
    def get_scene_name(self) -> str:
        """获取场景名称"""
        names = {
            0: "启动Logo",
            1: "开场动画",
            2: "标题画面",
            3: "本地选人",
            4: "未知4",
            5: "本地对战",  # 关键!
            6: "加载中",
            7: "未知7",
            8: "在线选人(服务器)",
            9: "在线选人(客户端)",
            10: "在线加载(主机)",
            11: "在线加载(客户端)",
            12: "在线加载(观战)",
            13: "在线对战(主机)",
            14: "在线对战(客户端)",
            15: "在线对战(观战)",
            16: "选择剧情",
            20: "制作人员",
        }
        return names.get(self.read_scene_id(), f"未知({self.read_scene_id()})")


# === 调试工具 ===

def debug_pointer_chain():
    """调试工具：验证指针链是否正确"""
    reader = SokuMemoryReader()
    if not reader.connect():
        return
    
    print("\n" + "=" * 60)
    print("  指针链调试")
    print("=" * 60)
    
    # 场景ID
    scene_id = reader.pm.read_int(AddressConfig.SCENE_ID)
    print(f"\n1. 场景ID (0x{AddressConfig.SCENE_ID:08X})")
    print(f"   值: {scene_id} ({reader.get_scene_name()})")
    
    # BattleManager
    battle_mgr = reader.pm.read_int(AddressConfig.BATTLE_MANAGER)
    print(f"\n2. BattleManager (0x{AddressConfig.BATTLE_MANAGER:08X})")
    print(f"   指向: 0x{battle_mgr:08X}")
    
    if battle_mgr != 0 and scene_id == 5:  # 本地对战
        # P1对象
        p1_ptr = reader.pm.read_int(battle_mgr + AddressConfig.P1_OFFSET)
        print(f"\n3. P1对象 (BattleManager + 0x{AddressConfig.P1_OFFSET:02X})")
        print(f"   指向: 0x{p1_ptr:08X}")
        
        if p1_ptr != 0:
            # 读取关键属性
            hp = reader.pm.read_short(p1_ptr + 0x184)
            x = reader.pm.read_float(p1_ptr + 0xEC)
            y = reader.pm.read_float(p1_ptr + 0xF0)
            spirit = reader.pm.read_short(p1_ptr + 0x49E)
            action = reader.pm.read_short(p1_ptr + 0x13C)
            
            print(f"\n4. P1属性:")
            print(f"   HP: {hp}")
            print(f"   坐标: ({x:.2f}, {y:.2f})")
            print(f"   灵力: {spirit}")
            print(f"   动作ID: {action}")
    
    print("\n" + "=" * 60)


def monitor_game():
    """实时监控游戏状态"""
    reader = SokuMemoryReader()
    if not reader.connect():
        return
    
    print("\n实时监控中... (Ctrl+C 停止)\n")
    
    try:
        while True:
            state = reader.read_game_state()
            
            print(f"\r场景: {reader.get_scene_name():15s} | ", end='')
            
            if state.in_battle:
                print(f"P1: HP={state.p1.hp:5d} 灵={state.p1.spirit:4d} X={state.p1.x:6.1f} 动作={state.p1.action_id:3d} | "
                      f"P2: HP={state.p2.hp:5d} X={state.p2.x:6.1f} | "
                      f"距离={abs(state.p1.x - state.p2.x):5.1f}", end='')
            
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        print("\n\n监控停止")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'debug':
        debug_pointer_chain()
    else:
        monitor_game()
