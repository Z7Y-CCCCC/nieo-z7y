"""Generate an offline, responsive player manual from this version's real screenshots."""
from pathlib import Path
from html import escape
import sys, json
def guide(out):
    root=out/'app'
    pictures=root/'gm/previews'
    index=json.loads((pictures/'manifest.json').read_text(encoding='utf8'))
    info=json.loads((root/'verification/audit/preview-report.json').read_text(encoding='utf8'))
    atlas=json.loads((root/'gm/content.json').read_text(encoding='utf8'))
    def photo(name,caption,manual=False):
        if manual:src='guide/'+name+'.png'
        else:
            f='frame-'+name+'.webp'
            assert f in index['files'],f
            src='app/gm/previews/'+f
        assert (out/src).is_file(),src
        return '<figure><a href="'+src+'" title="查看原图"><img loading="lazy" src="'+src+'" alt="'+escape(caption)+'"></a><figcaption>'+escape(caption)+'</figcaption></figure>'
    def strip(*items):
        return '<div class="photos">'+''.join(photo(*row) for row in items)+'</div>'
    def facts(rows):
        return '<table><tbody>'+''.join('<tr><th>'+a+'</th><td>'+b+'</td></tr>' for a,b in rows)+'</tbody></table>'
    content='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; base-uri 'none'; object-src 'none'">
<title>游玩指南 · 尼尔号 z7y 版本</title><style>
*{box-sizing:border-box}html{scroll-padding-top:18px}body{margin:0;background:#f1f4fa;color:#182944;font:16px/1.8 "Microsoft YaHei UI",sans-serif}
main{max-width:1090px;margin:auto;padding:32px 24px 58px}header,section{border-radius:18px;padding:29px 36px;background:white;border:1px solid #dce4f1;margin:0 0 18px}
header{color:white;background:#142341;border:0}h1,h2,h3,p{margin:0}h1{font-size:32px;margin:4px 0}h2{font-size:23px;margin-bottom:12px}h3{margin-top:16px;font-size:17px}
header b{letter-spacing:1px;color:#79eddb}header p{color:#dce6f8}nav{display:flex;gap:10px;flex-wrap:wrap;padding:12px 0 0}nav a{color:#e1ecff;border:1px solid #667998;padding:3px 12px;border-radius:9px;text-decoration:none;font-size:14px}
a{color:#1855ba;text-underline-offset:.18em}a:focus-visible{outline:3px solid #3691ff}li+li{margin-top:5px}p+p{margin-top:9px}
.photos{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:15px;margin:16px 0 4px}figure{margin:0;min-width:0}figure a{display:block}img{display:block;width:100%;border-radius:11px;border:1px solid #e0e7f1}figcaption{font-size:13px;color:#4b5b76;margin:6px 0}
th,td{text-align:left;vertical-align:top;border-bottom:1px solid #e5ebf3;padding:11px 10px}th{min-width:118px;color:#274d84}table{width:100%;border-collapse:collapse;font-size:15px}
.tip{background:#edf6ff;border-radius:12px;padding:13px 17px;margin-top:15px;color:#234d8a}code{overflow-wrap:anywhere;background:#edf2f8;padding:2px 5px;border-radius:5px;font-size:14px}
footer{font-size:13px;color:#51617c;text-align:center}details{border-top:1px solid #e6ebf2;padding:11px 0}summary{font-weight:700;cursor:pointer}details p{padding:9px 0}
@media(max-width:640px){main{padding:13px}header,section{padding:20px 16px}h1{font-size:25px}h2{font-size:21px}th{min-width:80px}th,td{padding:9px 4px}body{font-size:15px}ol{padding-left:23px}}
</style></head><body><main id="top"><header><b>z7y 版本　/　1.0.0</b><h1>赛尔号 1 · 尼尔号</h1>
<p>双击 z7y.cmd，点「开始游戏」。不用另开服务端。游戏和 GM 都只在本机运行。</p>
<nav><a href="#play">第一次玩</a><a href="#gm">看图用 GM</a><a href="#routes">怀旧路线</a><a href="#state">功能总结</a><a href="#backup">存档与恢复</a><a href="#faq">常见问题</a></nav></header>
<section id="play"><h2>第一次玩</h2>
<ol><li>在本机直接打开 <strong>z7y.cmd</strong>。如果拿到的是完整压缩包，请先全部解压，再打开里面的 z7y 文件夹。不要只拷贝一个启动文件。</li>
<li>点「开始游戏」。新电脑首次显示「准备并启动」，确认后从本地分卷准备环境。此步骤不连接旧服，也不下载资源。</li>
<li>点游戏里的开始，使用本机专用账号，选唯一的「开发专用测试服」。第一次需要本地建角；不要使用线上账号或真实密码。</li>
<li>从左下星图进入帕诺星系 → 克洛斯星草原。点走动的小精灵开战，先试低等级对手。战斗中可选技能、使用胶囊、换宠、用药或逃跑。</li>
<li>回到地图，等约 10 秒再关闭游戏窗口。看到启动器确认备份后，再调整角色或关闭启动器。</li></ol>
<p class="tip"><strong>音量：</strong>F7 调低，F9 调高，F8 静音。旧页面第一次打开会慢一些；等动画结束再点。外部网页提示请取消。</p>'''
    content+=strip(('archive-04-ship','初次登录 · 飞船'),('new-qa-map','克洛斯星 · 草原游走精灵'),('capture-six-capsules','捕捉 · 从胶囊栏选择'))
    content+='''</section><section id="gm"><h2>看图用 GM</h2>
<p>关闭游戏，回到启动器打开「GM 工作台」。核对角色 → 加入修改 → 检查清单 → 备份并保存。草稿可以逐项撤销，保存后下次进游戏生效。游戏占用时只读。</p>'''
    content+=strip(('gm-picture-dex','图鉴与发放 · 可按精灵形象查找',True),('gm-picture-wall','基地与装扮 · 装扮图墙',True))
    content+=facts([('图鉴与发放','搜索名称、编号或属性；点缩略图放大，方向键翻阅，Esc 关大图。支持选择等级、个体、招式和入包位置。'),
      ('精灵管理','换首发、入仓、取回、培养、切形态、回满 HP 和 PP。背包最多 6 只，仓库最多 500 只。满仓时先腾位置。'),
      ('基地与装扮','角色装扮 / 家具 → 看图挑选。可以直接补齐潜水装、喷水套装，也可只补缺件，不改变穿戴。不扣赛尔豆，换下的旧衣留在库存。'),
      ('物品仓库','「增加」与「设定总量」不同。总量设 0 会移除道具，穿戴中的服装应先脱下。'),
      ('战斗设置','分别调整草原三只野怪、草原固定挑战、模拟室投影等级和星球首领等级。可改奖励倍率、战后恢复、胶囊免消耗；免消耗仍需持有胶囊。'),
      ('内容与活动','「实测相册」只看原游戏画面。按星系查看 SPT；加载海报、相关道具和实测画面分开标注。GM 直发不是原活动领奖。'),
      ('地图与任务','可选择 10 个已进过的地点。任务状态不补剧情、不补发奖励；新手 85–88 受保护。卡图时先选飞船或草原，再全队恢复。')])
    content+=strip(('gm-picture-album','实测相册 · 同一画面去重',True),('gm-picture-dive','整套补缺 · 穿戴前核对替换项',True))
    content+='''</section><section id="routes"><h2>三条怀旧路线</h2><h3>① 战斗模拟室 · 三个首领</h3>
<p>在 GM「战斗设置」打开战斗模拟室，设投影等级并勾选下次直达。也可进游戏点右上 SPT → S 级挑战 → 蘑菇怪 → 现在就去。左上蘑菇怪、右侧雷伊、右上哈莫雷特都已在原版窗口打赢并回图。普通本地结算，不发原 S 级首胜奖励。</p>'''
    content+=strip(('spt-grade-destination','战斗模拟室'),('fort-rey-mid','雷伊 · 15 级投影练习'),('reserve-followup','首发倒下 · 可换队友接力'))
    content+='''<h3>② 机械室 → 潜水装 → 海洋星海底</h3><p>星际地图 → 飞船区域第二行第三格 → 机械室。点左侧特殊装置领取舱，选潜水装。按住拖动电池和接线端，按提示合上开关。通过后在背包穿齐三件，再从 SPT → 帕诺星系 → 钢牙鲨 → 现在就去。未穿齐会被送回入口。</p>'''
    content+=strip(('dive-new-open','机械室 · 特殊装置领取舱'),('dive-new-puzzle','潜水装 · 电池测试'),('dive-shark-scene','海底 · 洞口的挑战提示'))
    content+='''<h3>③ 机械室 → 喷水套装 → 火山星深处</h3><p>从同一领取舱选右侧蓝色装置。根据问号提示完成喷水测试，失败能重试。穿齐后，从里奥斯资料页到火山星山洞深处；用画面下方的准星互动，灭火、让上方岩石落下铺路，走到右侧触发海盗对话。</p>'''
    content+=strip(('water-test-b-jet','喷水测试 · 游戏实景'),('water-success-next','原版提示 · 喷水套装已入库'),('water-first-walk','穿过岩石 · 已抵达右侧'))
    content+='''<p class="tip">两套装扮都已在游戏里通关并领取，各增加 3 件，赛尔豆不变。海底与火山星的挑战原先都会进入比比鼠战斗；按原窗请求修正后，后端已核对钢牙鲨和里奥斯的编号，尚未在原游戏里复测修正后两战的结果。</p></section>'''
    content+='<section id="state"><h2>功能总结 · 2026-12-13</h2>'
    content+=facts([('已实际操作','本机登录、建角、换图、重开读档、部分野怪和练习战、捕捉、主动换宠、倒下接力、战中用药、升级、仓库存取、基地布置、两项装置小游戏。'),
        ('图片与目录',f'精灵 {info["pets"]:,}/{info["species"]:,}；可穿装扮 {info["dress"]:,}/{info["dressRecords"]:,}；家具 {info["furniture"]}/{info["furnitureRecords"]}；荣誉手册 47/47。{len(atlas["entries"])} 个内容条目中 {info["entries"]} 个有相关图，实景与资料共 {info["originalScreens"]} 张去重画面。缺图保留名称和编号，不用相似图顶替。'),
        ('首领与活动','SPT 核对 43 个不同编号的资料，另有 3 张 S 级档案。26 条主题线索含 2 张加载海报；33 个小游戏相关条目只实测通关上述两项。44 份旧报有文件，不代表每一期都能打开。'),
        ('部分恢复','签到、本地战斗和捕捉采用简化规则。剧情有 88 个任务模块，但专用配置仅 85–88、94。技能有 2,287 招附加效果不完整，不能把数据测试当成原服复刻。'),
        ('尚未恢复','真人联机、完整剧情、历史限时活动、战队与原版荣誉兑换、专属首领奖励、完整自然进化、融合与孵化。VS 的荣誉手册不是对战匹配。')])
    content+='''<p class="tip">想查细目：<a href="app/verification/audit/content-catalog.csv">全部内容目录</a> · <a href="app/verification/audit/preview-availability.csv">图片覆盖清单</a> · <a href="app/verification/audit/command-coverage.csv">命令核对表</a>。图片可点开查看原图。</p></section>
<section id="backup"><h2>存档与恢复</h2>
<p><strong>程序备份 ≠ 角色备份。</strong>游戏正常关闭后自动做本机加密备份，GM 写入前也会备份。启动器 → 备份与恢复 → 查看备份时间与角色摘要，确认后还原。还原会替换该环境的全部角色；最多保留 12 份不同版本。</p>
<p>GitHub 私有备份只包含程序、运行环境、原客户端、GM 与非个人资料，不上传玩家数据。程序整包可用来重新部署，但不会替你找回旧账号和存档。加密存档只适用于原 Windows 用户与原环境。</p>
<p>请保留 <code>%LOCALAPPDATA%&#92;NieoArchive</code> 和 Ubuntu 专用运行目录，不要删除或重置 Ubuntu。重装系统前应先另行迁移角色。</p></section>
<section id="faq"><h2>常见问题</h2>
<details open><summary>换一台电脑，怎么开始？</summary><p>需要 Windows x64、WSL 2，且已安装并初始化名为 Ubuntu 的 x86-64 发行版，包含 Python 3.10 以上及常用 Linux 工具。建议至少预留 12 GB。启动器会优先使用已安装的 Windows Python 3.11–3.13（含 Tk）；随包也有备用解释器。如系统不允许备用解释器调用 WSL，请使用正常安装的 Python。把完整包解压到普通本地文件夹，启动器会从本地分卷准备专用运行环境。不会静默安装系统功能或更改 Windows 网络。</p></details>
<details><summary>从私有 GitHub 找回程序？</summary><p>进入 nieo-z7y 私有仓库 → Releases → v1.0.0。下载 z7y-restore.cmd 到空文件夹。先在本机安装 GitHub CLI 并用有权限的账号登录，再运行恢复脚本。它会核对下载结果，支持按分卷续传。GitHub 的 Source code 或单独的启动器压缩包不是完整游戏。准备完成后进入 z7y-recovered → z7y → z7y.cmd。</p></details>
<details><summary>为什么打开 GM 看不到角色？</summary><p>先进入游戏创建角色并正常退出。若游戏仍运行，GM 不能写入；退出后点 GM 右上角刷新。不要把下载包里的程序单独打开，也不要删除存档定位文件。</p></details>
<details><summary>启动器显示环境不匹配，或校验失败？</summary><p>不要覆盖或手动清理有进度的旧环境。确认分卷齐全，点「检查安装包」。检查源程序和分卷不会改存档。若启动器打不开，可使用同目录「备用入口.cmd」。</p></details>
<details><summary>为什么有些画面有图但进不去？</summary><p>老包保留了许多历史文件。仅见海报、仅见资源、仅打开界面都不是通关记录；部分旧界面仍会有兼容提示。卡住时重进地图，必要时按上面的办法回飞船。</p></details>
</section><footer>尼尔号 · z7y 版本 1.0.0　 /　 NieoWin2.1.0_R1795949114　 /　 <a href="#top">返回顶部</a></footer></main></body></html>'''
    (out/'开始使用.html').write_text(content,encoding='utf8')
if __name__=='__main__':guide(Path(sys.argv[1]).resolve())
