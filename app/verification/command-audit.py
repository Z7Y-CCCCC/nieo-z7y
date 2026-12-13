"""Build a reproducible coverage inventory; command presence is not playability."""
import csv
from collections import Counter
import json
from pathlib import Path
import re

here=Path(__file__).resolve().parent
root=here.parent / "backend"
out=here / "audit"
out.mkdir(exist_ok=True)
def read(p): return (root/p).read_text(encoding="utf8")
lookup=read("game/seer_commands.lua").split("function SeerCommands.getName")[0]
names={int(n):v for n,v in re.findall(r'^\s*\[(\d+)\]\s*=\s*"([^"]+)"',lookup,re.M)}
startup=read("servers/gameserver/localgameserver.lua")
modules=re.findall(r"^\s*'handlers/(\w+_handlers)'",startup,re.M)
registry={}
routes={}
for module in modules:
    path="handlers/"+module+".lua"
    text=read(path)
    for m in re.finditer(r"^[ \t]*(?:Handlers\.register|reg)\((\d+),\s*(\w+)",text,re.M):
        n=int(m[1]);f=m[2]
        location=text.find("local function "+f+"(") if f!="function" else -1
        line=text.count("\n",0,m.start() if location<0 else location)+1
        code=text[location:text.find("\nend",location)] if location>=0 else ""
        registry[n]=(module,path+":"+str(line),f,code)
        routes.setdefault(n,[]).append(module)
for n in [2401,2402,2403]:
    if 'reg('+str(n)+')' in read('handlers/fight_handlers.lua'):
        registry[n]=('fight_handlers','game/archive_link.lua','Link.native','ctx.')
extra={9297:"LOCAL_DAILY_CLAIM",9298:"LOCAL_DAILY_CALENDAR",70003:"LOCAL_HONOR_VIEW"}
local={80008:"游戏服务独立心跳"}
login={104,105,106,108}
notify=set(range(2501,2510))|{2022,2108,2935,2936,8002,8005,8006,8007,8008,8010}
gui={104,105,108,1001,1002,1106,2001,2002,2003,2004,2101,2301,2303,2304,2308,2309,2310,2404,2405,2408,2409,2410,2411,2441,2503,2504,2505,2506,2508,2604,2605,9297,9298}
service={1106,2150,2151,2154,2155,2201,2202,2203,2204,2301,2303,2304,2306,2309,2310,2318,2319,2404,2405,
         2407,2408,2409,2410,2411,2441,2601,2602,2604,2605,2606,2607,2751,2757,9002,9003,9297,9298,10004,10005,
         2314,2315,2351,5001,5002,5003,5052,3201,2415,2425,4001,2902}
gui.update({10003,10006,10007,10008,70003,2407,2406,2201,2601,2606})
service.update({10003,10006,10007,10008,2307,2406,70003})
shell={2751,2757,2150,2354,70001,9003,2052}
issues={2303:"按 16 字节记录，原版 448 只、16 页逐格核对；初开若有筛选可点全部精灵",1106:"余额布局修正后，原版背包实测显示 1,200,100 赛尔豆",
        2408:"已点中草原游走的比比鼠并进入 4 级战斗；不是活动精灵入口",9297:"实测连签两次只加一次经验池 +1000；非旧服活动",
        9298:"后端保存月度位图；原版日历显示和整月奖品未打通",2202:"仅有 5 条任务配置，其他 ID 完成没有相应内容",
        2310:"恢复后如数值未刷新，重新选中或重开精灵包",2309:"只检查现有样本，不代表全图鉴或全套进化",
        2409:"比比鼠、皮皮入包；本地确定捕获，满仓先拒绝不扣胶囊。一次捕捉后任务 90 回调报错",2411:"实测模拟室 336 投影 0、1、2 分别为蘑菇怪、雷伊、哈莫雷特。仅本地普通结算，不代表原 SPT 规则和奖励",
        2401:"仅联机房间的同图好友；原版面板邀请仅适配已知目标格式，建议从 F6 操作",2402:"联机房间支持取消，非跨服匹配",2403:"请从 F6 房间明确接战；不由原版 2403 自动替玩家确认",
        2410:"实测皮皮练习战确认逃跑并返回草原",2505:"多回合已见双方招式与胜负；旧布局曾出现 #2030 或异常回血，详见验收表",
        2601:"机械室原版领取挖矿钻头，库存 1，赛尔豆不变。不是全部商品验证",
        2606:"原版机械室的电池测试和喷水测试均已实测领取，各三件入库，赛尔豆不变；重复领取不增发有后端断言",
        2602:"仅本地可交易物品按目录半价回收；未验证客户端交易",10004:"本地简化家具价 100",10005:"本地简化家具回收价 50",
        2910:"固定战队资料，未完整解析名称或设置",2307:"校验等级、物种、重复与四技能上限；不代表原版替换面板已通过",
        2201:"首次回基地原版接取 123 并重启保留，未完成全剧情验证",
        2406:"实测初级体力药扣 1、回 2，对方反击后可继续出招获胜；非全部药品",
        2407:"原版实测主动换宠和倒下后接力。小火猴体力归零，100 级雷伊接上原战斗，白光刃获胜；下一场仍跳过倒下者",
        2302:"服务端记录昵称，不代表所有页面均显示",2354:"仅空的元神珠列表",70001:"仅兑换记录接口，不等于能兑换",
        1102:"无线上支付或真实商品；不计为可用",1104:"无线上支付或真实商品；不计为可用",
        2305:"当前地图展示响应，不代表全程跟随或存盘",2604:"实际换装样本，仅测已有服装",
        2004:"地图 10 三个独立槽位，已显示小火猴、比比鼠和皮皮",1001:"新手开场按本地流程初始化，不是原服角色",
        2751:"只返回空列表，无完整收发",2757:"固定未读 0",2150:"仅本地关系记录，无旧服好友",
        10001:"房间编号固定；已能回到个人基地，不代表可以互访",
        10003:"原版实测从个人基地打开星图前往火山星并可移动",
        10006:"已见个人基地、分子转化仪和恢复仓，不代表家具功能都可用",
        10007:"返回个人家具库存，排除药品和衣物",
        10008:"实测保存摆放，校验库存和完整性后整批更新",
        70003:"VS 是荣誉兑换手册，六页可浏览；不提供原服兑换或对战",
        2508:"单只参战精灵经验通知"}
partial=set(range(2311,2317))|set(range(2320,2333))|{2343,2351,2352,2353,2354,2356,2357,2358,2393,2234,2609,2751,2757,8004,70001,50008,2901,2902,2251,2065,9004,10009}
simplified={"game_handlers","arena_handlers","teampk_handlers","exchange_handlers"}
counters=Counter()
records=[]
for n in sorted(set(names)|set(registry)|set(extra)):
    module,where,func,code=registry.get(n,("","","",""))
    evidence=[]
    if n in gui: evidence.append("界面有样本")
    elif n in shell: evidence.append("界面仅入口或空状态")
    if n in service: evidence.append("后端断言")
    coverage="＋".join(evidence) or "仅静态检查"
    if n in local: state="独立路由";where="servers/gameserver/localgameserver.lua"
    elif n in login: state="选服 / 登录分流";where=where or "独立登录服务"
    elif n in notify and n not in registry:
        state="通知，不按缺少请求处理器判定"
        if n in {2503,2504,2505,2506,2508}:where="handlers/fight_handlers.lua"
    elif n not in registry: state="未见游戏服专用处理器"
    elif n in partial or module in simplified: state="占位 / 固定或简化响应"
    elif module in ("friend_handlers","team_handlers","teacher_handlers"): state="本地关系或占位，无在线对端"
    elif n in {9297,9298,2409,2411,10001,10004,10005,2202,1102,1104,2602,70003}:state="本地简化规则"
    elif not any(k in code for k in ("ctx.","user.","userDB","saveNonoData","getNonoData")) and func!="function":
        state="需复核实现"
    else:state="有专用处理器，非完成判定"
    if n in {2314,2315,2351,5001,5002,5003,5052,3201,2415,2425,4001,2902,2442,2444,2445,2446,2234}:coverage="后端确认限制"
    if n in {2201,2202,2203,2204}:coverage+="＋88 个剧情编号读写断言"
    if n in {9297,9298}:coverage+="＋732 天跨月跨年断言"
    note=issues.get(n,"")
    if n in (2001,2002,2003,2051,2052,2101,2102,2401,2404,2405,2410,2503,2504,2505,2506):
        coverage+="＋双端联机断言"
    if n in (2401,2402,2403):state="双人房间适配，非完整原服匹配"
    if len(routes.get(n,[]))>1:note+=("；" if note else "")+"注册顺序 "+" → ".join(routes[n])
    if n in {1,2,3,109,111,80001,80002}:note="登录或注册相关，不据游戏服务注册表断言可用性"
    if not note and state.startswith("占位"):note="仅有响应不代表会改变游戏状态或得到奖励"
    records.append([n,names.get(n,extra.get(n,"未命名")),state,coverage,where,func,note])
    counters[state]+=1
with (out/"command-coverage.csv").open("w",encoding="utf-8-sig",newline="") as fp:
    writer=csv.writer(fp)
    writer.writerow(["命令","名称","代码现状","证据等级（样本不代表全流程）","源码位置（相对 backend）","函数","说明 / 限制"])
    writer.writerows(records)
summary={"named":len(names),"modules":len(modules),"registered":len(registry),"overlap":len(names.keys()&registry.keys()),
         "extra":sorted(registry.keys()-names.keys()),"rows":len(records),"groups":dict(counters)}
(out/"command-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
print(summary)
