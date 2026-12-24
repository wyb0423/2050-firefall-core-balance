# 2050 Firefall Core Balance Adapter — Agent 开发指南

## 1. 适用范围

本文件适用于本 Mod 根目录及全部子目录。本 Mod 是加载在 `[1.15] Tech & Res`、`2050: The Fire Falls` 及其 1.15 基础兼容包之后的个人适配层，负责开局分布与文化、统一战争 10% 恶名、州战争目标、AI 国内外战略、殖民塑形和通用平衡。

判断定义是否正确时，必须以“Victoria 3 原版 + Tech & Res + Firefall + 1.15 基础兼容包 + 本 Mod”的实际加载顺序形成的最终数据库为准。

项目身份以 `.metadata/metadata.json` 为准：

- Mod ID：`com.wyb.2050-firefall-core-balance`
- Victoria 3：`1.15.*`
- 依赖：`2050: The Fire Falls`、`[1.15] Tech & Res`、`2050 Firefall — Victoria 3 1.15 Compatibility`
- 推荐顺序：Tech & Res → Firefall → 1.15 基础兼容包 → 本 Mod

## 2. 开工前检查

1. 运行 `git status --short --branch`，保留用户已有修改。
2. 用 `rg --files -uu -g '!/.git/**'` 盘点文件，用 `rg -n` 同时搜索定义、引用、本地化和持久变量。
3. 确认游戏根目录、Workshop 根目录、依赖版本和真实加载顺序，不把机器绝对路径写入实现。
4. 对要改的顶层键依次检查原版、Tech & Res、Firefall 和本 Mod 的最终定义。
5. 在当前安装版本的相同目录、脚本类别和 scope 中寻找已工作的语法先例。

## 3. 模块所有权

### 3.1 统一战争 10% 恶名

所有文件：

- `common/game_rules/ffpa_union_war_rules.txt`
- `common/script_values/ffpa_union_war_values.txt`
- `common/diplomatic_plays/ffpa_union_war_plays.txt`
- `common/war_goal_types/ffpa_union_war_goal.txt`
- `common/scripted_effects/ffpa_union_war_effects.txt`
- 两份本地化中的统一战争键

三个 `REPLACE:` 定义必须在 Firefall 更新后逐段比较，只允许保留 10% 分支这一项差异。`uw_infamy_cost` 的选项顺序就是 UI 顺序。

### 3.2 殖民塑形

所有文件或定义：

- `common/ai_strategies/zzzz_ffpa_colonial_region_stances.txt`
- `common/defines/zzzz_ffpa_colonial_shape_defines.txt`
- `common/institutions/00_institutions.txt` 中的 `institution_colonial_affairs`

AI 地区评分只控制殖民区域；`NDiplomacy` 只控制殖民地内部省份选择；殖民制度只控制增长速度。define 同时影响 AI 和玩家。本 Mod 不拥有同时发展的殖民地数量上限。

### 3.3 通用平衡与生命周期

所有文件或定义：

- `common/history/global/zzz_ffpa_global.txt`
- `common/static_modifiers/ffpa_modifiers.txt`
- `common/scripted_effects/ffpa_innovation_effects.txt`
- `common/on_actions/ffpa_balance_on_actions.txt`
- `common/institutions/00_institutions.txt` 中其余六个制度
- `common/production_methods/ffpa_trade_center.txt`
- 两份本地化中的人口恢复和科研键

创新上限动态 modifier 图的读取旧值、移除旧 modifier 和重建镜像顺序属于逻辑本身。`ffpa_innovation_cap_mirror_value` 是存档接口，改变含义必须创建版本化新键并迁移。

贸易 PM 使用 `INJECT:`，只能增加指定字段，不复制完整 PM，也不接管自动 PM 选择逻辑。

### 3.4 AI 宣称收复

所有文件或定义：

- `common/scripted_triggers/ffpa_ai_claim_triggers.txt`
- `common/ai_strategies/uw_homeland_strategies.txt`
- 两份本地化中的 `ai_strategy_uw_reclaim_homelands_desc`

同路径提供 `ai_strategy_uw_reclaim_homelands`，只调整 Firefall 战略的 `possible`、`weight`、`diplomatic_play_boldness`、`aggression`、`state_value`、`secret_goal_scores`、`wargoal_weights` 和 `wargoal_scores` 以及恶名忍耐、中立、冒险与秘密目标基础权重。Firefall 更新后必须逐段比较，其他顶层字段须与上游逐项一致。

实际宣称优先于无宣称文化故土，但普通征服不得被写成绝对禁令。分权国家持有的宣称不属于可执行收复目标。本模块不拥有全局战略刷新 define，不使用周期 on_action 或持久变量强制 `set_strategy`。

### 3.5 AI 经济发展

- `common/ai_strategies/zzzz_ffpa_ai_development.txt` 完整替换资源/工业战略，仅更改 `weight` 与 `building_group_weights`。默认战略注入建造目标、机构表和带 0.35 抑制的完整上游进攻表。
- `common/scripted_triggers/ffpa_ai_supply_triggers.txt` 补齐上游稳定调用名 `kai_has_high_supply`；它是有意保留的非 ffpa 前缀兼容入口，不引入 Kuromi 依赖。
- `common/buildings/zzzz_ffpa_opening_investment.txt` 仅接管首级投资候选的 `ai_value`。保留上游基值和日志分支。对应州级触发器在 `common/scripted_triggers/ffpa_ai_opening_investment.txt`。更新上游时按完整加载栈运行 README 中的 `check_opening_investment.py` 命令，复核缺口、投入和排重。
- `common/defines/zzzz_ffpa_ai_development_defines.txt` 拥有四项经济/PM 参数与五项机构/行政力参数；不改变债务停建门槛、原生盈利/短缺评分或全局战略刷新。
- 更新上游时复核上述完整子表、供应 trigger 的原生市场商品 scope 和 define；不得扩展成世界扫描、强制切换战略或 PM 状态机。
- 解析、键合并及顺序规则由 `scripts/pdx_script.py` 提供，生成器和检查器直接导入此模块。
- 运行 `python3 scripts/check_ai_development.py --game-root GAME --techres-root TECHRES --firefall-root FIREFALL`。静态场景不能证明原生评分、Auto-Apply 后写和实际发展结果。

### 3.6 开局历史和州恶名

`scripts/pdx_script.py` 读取有序字段和分层定义。AI、开局投资与州恶名的离线检查共用 `scripts/ai_simulation.py`，生成器不依赖检查入口。

用 `scripts/opening_spec.py` 维护筛选配额、最终配额、迁移来源、保护标签、新城邦、文化、十组关系与飞地编成。`scripts/opening_politics.py` 维护法律分派，沿用上游首次激活入口，保留非名册调用方的默认分支。用 `scripts/generate_opening_rebalance.py` 同步三份开局历史、国家定义、国家与外交历史、法律效果、`docs/opening_roster.tsv`、城邦双语本地化、推荐目标与 `common/history/military_formations/zzzz_ffpa_enclave_fleets.txt`。推荐目标从 1.15 基础兼容包的 `common/objectives/tff_objectives.txt` 同路径生成，移除已撤销标签，在幸存者末尾追加 WWA，法兰西岛位置换为罗讷和乌拉尔，保留插图和其余卡片顺序。保留省色、持久标签与稀疏幸存者边界，完整命令见 README。工业与资源战略要对照上游完整子表。通过启动器加载清单检查下游机构表是否覆盖本包。

开局校验覆盖 13 个幸存者。WWA 保持以珀斯为中心的 12 块连通聚落和同海域海岸，远端港口枢纽留给 K48。WTS 两处立足点各取包含港口的两块连续海岸，保持原有大陆与岛屿分量。五国按州、文化与职业等比补员，WAK 先计入育空迁回人口再扣除后加载量。不可重写稀疏边界和补偿文件。

沿海 12 国使用 1.15.3 的 `ship` 编成、`building_shipyard` 和 `building_naval_administration`。从实际舰型与招募 PM 核对解锁和每国满员水兵上限至少为需求的 1.45 倍。兼容包遮蔽现代运兵舰，统一用 `ship_type_troop_ship`。WMN 不配舰队、海军机构或舰队补贴。同步核对两档百年衰减补贴、WWA 旗帜和 `ffpa_wwa_enclave_l_*.yml`。建筑清理只读复核，不跨包修改。

`scripts/opening_economy.py` 读取开局科技、法律、资源限制与分裂州土地份额。生成时先确定最终边界和人口，再添加首都贸易中心和地块资源；校验时重读落盘建筑和后加载补偿。更新上游后按 README 复核建筑前置条件、贸易中心自持与普通交易量 PM、已探明资源、优质土地权重以及渔场实占海岸。WAK 在阿拉斯加的两级历史伐木是唯一超限例外，只能由原补偿文件提供，计入三级总额。生成器和校验器都应能报告零资源地块。

`ffpa_state_wargoal_infamy.txt` 仅注入普通征服与归还的恶名。运行 `scripts/validate_state_wargoal_infamy.py --game-root GAME` 对照原版附庸修正与各档人口费用。统一战争继续独立维护。

### 3.7 国土环境治理

`ffpa_env_*` 独立维护开局规则、州特质、核化和水利两类政府建筑、月结、AI 季度调度、通知与全国日志。原版四个 on_action 只追加包装入口。治理站不进入私人投资、自动清理或普通工业扩张权重。日志使用 `custom_widget_container_2` 留出原生按钮区，名单和计数共用辖区状态。原版与 CMF 均须核对。

地理数据与数值来自同级 `ffpa-worldbuilding/plans/data/2050-environment-states.json`。用 `scripts/generate_environment.py` 同步 `state_traits/ffpa_env_traits.txt`、`scripted_triggers/ffpa_env_traits.txt` 和 `scripted_effects/ffpa_env_{atlas,stages}.txt`，提交源数据和对应仓库产物。逐州落点、每档效果、工作量与降档路径变更时一并复查世界观仓库的环境图和计划 08–10。

存档接口包括初始化标记 `ffpa_env_initialized_v1`、固定州区列表 `ffpa_env_regions_v1`、季度计数 `ffpa_env_month_v1` 和州区上各档进度 `ffpa_env_<数据键>_v1`。只有新局首次进入时播种。月结以州区为单位，自然恢复只计一次，分治各方的本地施工量分别计算。两个维度分别降档、撤站和检查迟到的旧订单。改变州界、易主和同版读档均不得重置进度。

外部脚本可在 `state_region` 调用 `ffpa_env_has_<数据键>` 查询当前档位，用 `ffpa_env_prepare_hazmat = { MONTHS = 12 }` 或 `ffpa_env_prepare_hydro = { MONTHS = 12 }` 注入基础工艺满编月数。筹备量只加至当前档位阈值以下。禁止从本包反向调用故土拓殖或地区故事。

## 4. 外部边界

本 Mod 不拥有：

- Tech & Res 自动 PM 兼容、生成器或生成产物；
- 低人力亏损建筑清理；
- TUR、GRE、BYZ 身份、日志、事件或地区建设；
- Auto-Apply PMs 的设置变量和日志。

不得调用 FFPA Firefall Flavor Pack 的 scripted effect、读取其临时变量或复制其定义。双方只分别向原版 on_action 数据库登记各自的模块包装入口。

## 5. 覆盖与存档接口

修改前必须检查：

| 对象 | 方式 | 必查上游 |
|---|---|---|
| `uw_infamy_cost` | `REPLACE:` | Firefall |
| `uw_estimated_union_war_infamy` | `REPLACE:` | Firefall |
| `uw_start_union_war` | `REPLACE:` | Firefall |
| `ai_strategy_default` | `INJECT:` | 原版、Tech & Res、Firefall |
| `ai_strategy_uw_reclaim_homelands` | 同路径单对象替换 | Firefall |
| `NDiplomacy` | define 覆盖 | 原版及所有 define Mod |
| `institution_*` | 同名顶层定义 | 原版、Firefall |
| `pm_trade_center*` | `INJECT:` | 原版、Tech & Res、Firefall |

以下 ID 是稳定接口，不因文件移动、排序或重构而改名：

- `ffpa_innovation_cap_mirror_value`
- `ffpa_has_unowned_claimed_state`
- `ffpa_has_adjacent_unowned_claimed_state`
- `ai_strategy_uw_reclaim_homelands`
- 所有 `ffpa_*` modifier、effect、game rule、外交战和战争目标 ID
- 统一战争的 Firefall 上游 ID

### 后置覆盖、开局数据与目标作用域

- 公司兼容规则归基础兼容包 `tools/optional_companies.py` 和 `tools/optional_aircraft.py`。本仓库只接收登记过的输出。核对上游文件摘要、同路径最终提供者、两份清单和双语引用。撤掉旧注入后再验证替换结果。不要让一次可选模块更新清理另一模块的文件。
- Victoria 3 1.15.3 二进制已证实，`CGoodsPool::SPrestigeEntry::_Amounts[3]` 将整个播放集中每个 `base_good` 的有效名品限制为 3 种（下标 0–2）。第 4 种及以后都会映射到第 3 槽（下标 2）。满槽时让多家公司共用已有名品键，或改选仍有空槽的 `base_good`。
- 用工作区的 `2050-firefall-myflavor/tests/check_playset_guardrails.py` 按最终有效的 `base_good` 核对全播放集名品数量。分别记录静态定义数、DLC 条件、游戏断言与引用公司。合并须先列保留键、退役键、引用迁移、资源与旧档影响并取得用户选择。不能仅删去第四个定义。
- `INJECT` 可能替换整个嵌套表。对比上游字段、顺序及互斥条件，防止同表重复商品或丢失其他商品。征服判断显式传入 `can_reach_target_country_to_conquer = { TARGET_COUNTRY = scope:target_country }`，调用前确认当前路径确实提供目标。对无目标、目标消失及有效目标分别取样。
- 地图检查同时覆盖上游原始输入与最终覆盖。仅放行已核实的候选归属，不能忽略其他冲突。保持省份全集、港口与开局历史一致。生成内容跨系统检出时区分换行差异和语义差异，按字节签名的可选产物仍须逐字节一致。
- 对应复核入口为 [AI 检查](scripts/check_ai_development.py)、[开局检查](scripts/check_opening_rebalance.py)及基础兼容包的可选覆盖检查。将运行期权重选择和日志结果单列。

## 6. 本地化与格式

- 玩家可见对象同步维护英文和简体中文，键集合必须一致。
- 本地化首行保持正确语言头和 UTF-8 BOM。
- 保留现有文件编码、换行、缩进和注释风格。
- 不在本地化或 README 中承诺脚本未实现的行为。

## 7. 最低验证

- 环境变更按 README 运行生成器一致性检查及基础和完整配置下的 `check_env_stations.py`、`check_env_journal.py`、`check_environment.py`。保留对八条路径、分治合并、无人工程、双灾计数、队列、财政门槛和双语资源的独立断言。`environment_replay.py` 只回放脚本逻辑，实机存读档、界面和经济运行需单独记录。
- 开局检查同时运行 `check_opening_rebalance.py` 的基础与完整加载配置。内含 `check_opening_politics.py`，核对 229 国（13/20/196）、36 区、236 处持地、迁移前后的分组人口、法律互斥与私人建设份额、十组关系和双语卡片。检查原名单或人口基线变动时先审阅逐国及分组差异。

- `.metadata/metadata.json` 可解析。
- 修改脚本的括号、字符串、注释和顶层结构正常。
- 英文与简体中文键集合一致且无重复。
- 同一 Mod 内无意外重复自有顶层键。
- `git diff --check` 无新增空白错误。
- 统一战争复核 UI 顺序、AI 估值和四种开战分支。
- 殖民复核地区评分、内部省份形状以及玩家同受 define 影响。
- 新游戏、同版读档和月度刷新分别验证人口恢复与创新镜像。
- 贸易中心复核基础/External Trade II 容量以及五档船运投入。
- AI 宣称收复复核战略资格与权重、目标国家欲望、`return_state`/`conquer_state` 选择、分权国家排除以及超级大国切换。

运行时证据依次区分：文件加载、顶层解析、调度到达、trigger/effect 执行、最终状态未被后加载内容回写。

## 8. Git 与交付

- 开工和交付都运行 `git status --short --branch`。
- 改动通过验证后按仓提交，仅按用户要求推送。保留用户原有修改，禁止强推。
- 不提交本机游戏路径、Workshop 路径、日志、存档、崩溃转储或发布压缩包。
- 交付说明修改文件、上游覆盖、存档接口、静态/运行时验证以及工作树状态。
