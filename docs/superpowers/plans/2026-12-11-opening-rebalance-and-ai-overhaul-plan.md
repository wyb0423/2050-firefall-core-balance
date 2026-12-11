# Firefall 开局政权重构、文化去死锁与 AI 全面调优施工计划

> **目标读者**：下游执行代理（`/codex-executor`，强后端/逻辑工程能力）与项目审阅者\
> **目标仓库**：`2050-firefall-core-balance`（Mod ID: `com.wyb.2050-firefall-core-balance`）\
> **参考上游**：`2050: The Fire Falls`（Workshop `3768192009`，v0.1.1）、`[1.15] Tech & Res`（`3472248460`）、`2050-firefall-v115-compat`、`ffpa-cultural-settlement-system`、`2050-firefall-myflavor`、`ffpa-techres-firefall-setting-adapter`\
> **制定日期**：2026-12-11\
> **计划状态**：已完成 3 轮 `/grill-me` 需求对齐，待审核后交由 `/codex-executor` 自主调查核实并实施

---

## 1. 最终目标与量化验收标准

本次改造旨在系统性重构 2050 Firefall 的**开局地缘格局、文化拓殖可达性、开局硬伤修复，以及 AI 的对外战争欲与对内经济/机构发育逻辑**，所有改动统一沉淀在 `2050-firefall-core-balance` 中（通过可复现的 Python 生成器与静态校验脚本管理，不新增独立 Mod）。

### 核心目标与可量化验收 KPI

| 维度 | 现状基线（已核实） | 目标终态 |
|---|---|---|
| **开局认可政权数** | 282（250 城邦 + 20 州政权 + 12 幸存者），欧洲+俄+西伯利亚占 102 国（0.68M/国），中印+印尼 2.23 亿人口仅 32 国（7.0M/国） | **~220–232 个认可政权**；高密区净减 ~66 个，高人口/空洞区净增 ~16 个（沿用上游 `ZZZ*` 规范）；全球单国承载人口差距大幅收敛 |
| **同州双城邦分裂州** | 31 个州内挤着 2 个对半拆人口的双胞胎城邦 | 除受保护的 `STATE_ILLINOIS` 外，其余 **30 个分裂州全部收敛为 ≤1 个认可政权** |
| **开局体量与跨区人口** | 最大 1,064 万 / 最小 5.1 万（差 207×）；5 省城邦塞 520–728 万；6 个幸存者 50 级兵营；中印人口池断层领先 | 5 省城邦 ≤250–300 万、布宜诺斯艾利斯/南满 ~450–550 万；中印松散人口池下调 15–25%；保留欧美锚点适度补血且全图保留国下限 ≥15–20 万；6 个 50 营幸存者下调至 **20–25 级** |
| **FFCS 文化死锁** | 31 个松散州（1,724 万人口，28 种文化）全球 0 主流文化匹配；5–6 个开局国直接卡死；19 个非欧国携带跨洲欧系主流文化 | **全球 0 个死锁松散州**（不放宽 FFCS 规则，通过新设政权 + 就近补文化 + 巴勒斯坦补 `arab` 故土解决）；**清理跨洲错配欧系主流文化** |
| **开局硬伤修复** | 90 个幽灵港口（43 完全内陆 + 47 沿海无港口枢纽省）；省 `30772` 被 `N53`/`M63` 双重归属 | **0 个幽灵港口**（不改动 `map_data/state_regions`）；**0 个省份归属冲突** |
| **AI 战争欲与恶名** | 98.6% 国家选 `uw_reclaim_homelands` 且全局无差别好战；1.15 无理由战争抑制被上游抹除；非宣称征服仅 5–8 恶名 | **对宣称/非松散主流文化故土保持强战意**；对无关领土适度克制但**不变小绵羊**（无理由抑制 `0.35`，非故土征服恶名 **~8–12**，释放原生修正主义/扩张战略）；**不动统一战争 (`uw_union_war`)** |
| **AI 国内经济发育** | `INJECT:` 被上游 `REPLACE:` 覆盖导致美洲/非洲/中东/大洋洲 0 工业扩张、全图仅 1 国资源扩张；白送建造点陷阱导致 10/17 州政权（含佐治亚）与 100% 幸存者造 0 建造部门 | **系统性根治全图 AI 经济停滞**（不仅限佐治亚）：`REPLACE:` 恢复全球工业/资源战略、`wanted_construction_output` 纳入免费建造基准，观察局 4–5 年内富余州政权/幸存者正常扩建建造部门与工业 |
| **AI 国内机构升级** | 76.1% 殖民机构、90% 教育、92.2% 医疗卡 1 级（GDP 上限锁死 + 警察/内政抢跑 + 行政力上限过紧） | 放宽 2050 低人均 GDP 机构支出帽与行政力冗余，引入 FFCS 拓殖期殖民机构动态高权及教育/医疗补权；观察局 4–5 年内拓殖期 AI 普遍将 `institution_colonial_affairs` 升至 2–4 级且教育/医疗同步跟进 |

---

## 2. 硬性边界、不做项与受保护资产清单

### 2.1 明确不做项（Out of Scope）
1. **不动统一战争 (`uw_union_war`)**：不改 `uw_union_war.txt`、`ffpa_union_war_*` 的开战条件、军力倍率或恶名规则。
2. **不放宽 `ffpa-cultural-settlement-system` 的核心拓殖规则**：保持 `is_homeland_of_country_cultures` 严格故土限制不变。
3. **不动 `map_data/state_regions/*.txt`**：避免破坏 `2050-firefall-v115-compat/tools/build_resources.py` 的真实资源生成管线与 `zzzz_ffpa_alaska_compensation.txt` 同步检查。
4. **不管孤立幸存者拓殖死路**：不针对 `WHY`/`WNZ`/`WIS`/`WMG`/`WUY` 的零可拓殖目标/海路距离做特殊改造。
5. **不动极寒低耕地**：不改 `WGL`（格陵兰）、`WAK`（阿拉斯加）耕地数量。
6. **不硬编码本机路径**：所有 Python 生成器与校验脚本必须通过 CLI 参数（如 `--game-root`、`--firefall-root`、`--techres-root`、`--compat-root`）接收外部路径，遵循 `2050-firefall-core-balance/AGENTS.md`。

### 2.2 绝对受保护标签清单（禁止删除或改名）

- **Tier 1 — 深度风味可成立国**（`2050-firefall-myflavor` + 上游 `tff_formables.txt`）：`TUR`、`BYZ`、`USA`、`GRE` 以及全部 57 个 `tff_formables`。
- **Tier 2 — 21 个硬脚本依赖开局认可标签**（删除会直接打断 `myflavor` 或 `core-balance` 脚本）：
  - **东地中海前驱（5 个）**：`ZZZEASTERNTHRACEWOOD`、`ZZZDIYARBAKIRCITY`、`ZZZATTICAPORT`、`ZZZTHESSALIAWOOD`、`ZZZWESTERNTHRACECITY`
  - **北美前驱（15 个）**：`ZZZCONNECTICUT`、`ZZZGEORGIA`、`ZZZDELAWARECITY`、`ZZZFLORIDACITY`、`ZZZIDAHOWOOD`、`ZZZILLINOISCITY`、`ZZZILLINOISWOOD`、`ZZZIOWAFARM`、`ZZZNEWHAMPSHIREWOOD`、`ZZZNEWMEXICOFARM`、`ZZZNEWYORKFARM`、`ZZZOREGONMINE`、`ZZZSOUTHCAROLINAMINE`、`ZZZWISCONSINMINE`、`ZZZWYOMINGMINE`
  - **Core-Balance 补偿幸存者（1 个）**：`WAK`
- **Core-Balance 边界覆盖关联的 4 个松散标签**：`M32`、`K14`、`L00`、`N12`（被 `zzzz_ffpa_sparse_survivor_borders.txt` 显式引用）。
- **其余 11 个幸存者标签**（原则上全部保留）：`WNZ`、`WIS`、`WTS`、`WPT`、`WMG`、`WHY`、`WPX`、`WMN`、`WGL`、`WFI`、`WUY`。
- **Tier 3 — 推荐开局软引用标签**（列于 `2050-firefall-v115-compat/common/objectives/tff_objectives.txt`）：
  - 州政权（7）：`ZZZSOUTHERNMANCHURIA`、`ZZZBUENOSAIRES`、`ZZZBUNDELKHAND`、`ZZZILEDEFRANCE`、`ZZZALEPPO`、`ZZZQUEENSLAND`、`ZZZYANGHO`
  - 城邦（12）：`ZZZSHANDONGWOOD`、`ZZZWESTBENGALPORT`、`ZZZSHAOZHOUPORT`、`ZZZSHAOZHOUMINE`、`ZZZMADRASCITY`、`ZZZLOWEREGYPTFARM`、`ZZZRAJPUTANAWOOD`、`ZZZMYSOREFARM`、`ZZZGUJARATPORT`、`ZZZZHILIWOOD`、`ZZZGUANGDONGFARM`、`ZZZLUZONMINE`
  - **约束**：减法选点时尽量保留 Tier-3 推荐国；若因消除广东东部双胞胎（`ZZZSHAOZHOUMINE` + `ZZZSHAOZHOUPORT`）而撤销其一，须在 `2050-firefall-v115-compat/common/objectives/tff_objectives.txt`（或 `core-balance` 同路径覆盖）中同步检查/更新推荐列表，避免开局推荐卡片指向已撤销国家。
- **稳定脚本接口 ID（遵循 `core-balance/AGENTS.md`）**：不得改名 `ffpa_innovation_cap_mirror_value`、`ffpa_has_unowned_claimed_state`、`ffpa_has_adjacent_unowned_claimed_state`、`ai_strategy_uw_reclaim_homelands` 及全部既有 `ffpa_*` ID。

---

## 3. 下游 Agent（Codex）开工前必须自主调查与验证的 7 项技术检查点

> **指导原则**：本计划提供已查实的问题诊断、目标配额与设计约束，但在落笔生成文件前，下游代理必须用代码直接核实以下引擎语义、加载顺序与数据细节，并在发现意外冲突时自主选择最健壮的工程实现。

1. **检查点 1 — Vic3 1.15 历史文件覆盖机制（最关键架构决策）**：
   - 上游 Firefall 使用单一整表文件：`common/history/states/00_states.txt`、`common/history/pops/00_pops.txt`、`common/history/buildings/00_buildings.txt`，以及每个国家独立的 `common/history/countries/<tag>.txt`。
   - **待核实**：由于本次涉及**撤销约 66 个国家、削减人口、删除幽灵港口、下调幸存者 50 级兵营**，而 Vic3 的 `history/pops` 中 `create_pop` 是严格累加（无法在后加载 `zzzz_*.txt` 中减人口），且 `history/buildings` 无法在后加载文件中删掉已创建的 `building_port`、对已被剥夺全部省份的国家执行上游 `00_pops.txt`/`00_buildings.txt` 也会在 `error.log` 报错。
   - **推荐方向（需 Codex 验证）**：采用**确定性 Python 管线读取上游 `00_states.txt` / `00_pops.txt` / `00_buildings.txt` 生成同路径完整覆盖文件**（类似 `2050-firefall-v115-compat/tools/build_resources.py`），并将现有的 `zzzz_ffpa_sparse_survivor_borders.txt` 与 `zzzz_ffpa_alaska_compensation.txt` 的逻辑核对好先后执行/合并关系（避免 `WAK`/`WGL`/`WPT`/`WMN` 被重复处理或相互覆盖）；同时核实上游 `common/history/countries/zzz*.txt` 对 0 省份已撤销标签的 `c:ZZZ* ?= { ... }` 是否在 1.15 下安全静默跳过（无 `error.log` 报错）。
2. **检查点 2 — 全 25-Mod 加载栈的 `REPLACE:` vs `INJECT:` 遮蔽审计**：
   - 本次调查已证明 Vic3 1.15 中上游 `REPLACE:` 会彻底压掉下游 `INJECT:`（这就是 `zzzz_ffpa_ai_development.txt` 失效的直接原因）。
   - **待核实**：按真实加载顺序（`原版 → Tech & Res → Firefall → v115-compat → core-balance → ffcs → myflavor → setting-adapter`）逐一扫描以下对象的所有定义文件与前缀模式（裸定义 / `INJECT:` / `REPLACE:`）：
     - `ai_strategy_default`（特别注意 `ztr_default_strategy.txt`、`zzzz_ffpa_colonial_region_stances.txt`、`zzzzz_ffcs_disable_native_resettlement.txt`、`zzzzzz_ffpa_survivor_compact.txt` 之间对 `aggression`、`wanted_construction_output`、`institution_scores`、`strategic_region_stance_type_scores` 是否互相覆盖！）
     - `ai_strategy_industrial_expansion`、`ai_strategy_resource_expansion`、`ai_strategy_agricultural_expansion`、`ai_strategy_plantation_economy`
     - `ai_strategy_uw_reclaim_homelands`、`ai_strategy_security_state_revisionism`、`ai_strategy_territorial_expansion`、`ai_strategy_colonial_expansion`
     - `conquer_state`、`return_state`
     - `common/country_definitions/*`（确认用 `REPLACE:ZZZ...` 改文化、裸定义建新 `ZZZ...` 是否产生重复键告警）
   - **特别警报**：`ffpa-techres-firefall-setting-adapter` 加载在 `core-balance` **之后**！如果它在 `zzzzzz_ffpa_survivor_compact.txt` 里定义了 `INJECT:ai_strategy_default = { institution_scores = { ... } }`，必须核实其是否会覆盖 `core-balance` 的 `institution_scores`；如会覆盖，需确定正确的跨模块协同处理或汇报边界冲突。
3. **检查点 3 — 新增 `ZZZ*` 国家所需的完整数据库条目核查**：
   - 检查上游 `3768192009` 中普通 `ZZZ*` 城邦/州政权一共出现在哪些目录：`common/country_definitions/tff_countries.txt`、`common/country_creation/`、`common/flag_definitions/`、`common/history/countries/`、`common/history/states/00_states.txt`、`common/history/pops/00_pops.txt`、`common/history/buildings/00_buildings.txt`、`localization/{english,simp_chinese}/`。
   - 核实新增 `ZZZ*` 标签是否需要配套旗帜定义或 `country_creation` 条目，确保新国家拥有正常国旗、颜色、政府名称、中英双语名与形容词键，且不与上游已有任何标签撞名。
4. **检查点 4 — 3 个北美 Tier-2 前驱标签的欧系次级文化安全性**：
   - `ZZZNEWHAMPSHIREWOOD`（`french`）、`ZZZNEWMEXICOFARM`（`spanish`）、`ZZZNEWYORKFARM`（`italian`）属于 `2050-firefall-myflavor` 的 15 个北美前驱。删除这 3 个欧系主流文化前，务必 `rg` 扫描 `2050-firefall-myflavor` 确认没有任何北美事件/日志/成立条件依赖它们拥有 `french`/`spanish`/`italian` 主流文化。
5. **检查点 5 — 新设政权与港口省划转的精确省份拓扑**：
   - 必须从上游 `map_data/state_regions/*.txt`、省像素邻接（或 `Firefall 开局地图.html` / `ffcs_generated_province_routes.txt` 的邻接图）读取真实连通省份簇：
     - 每个新增城邦默认取以目标枢纽省（`city`/`port`/`mine`/`wood`/`farm`）为中心的 **5 个陆路连通省份**（若该州总省数极小或海岛，则按实际连通度取合理省数，且若给港口建筑则必须包含该州 `port` 枢纽省）；
     - 47 个沿海无港口省的保留国，必须用图距离核实该州 `port` 枢纽省当前归属松散政权且可与该国当前领土连通（或仅隔 1–2 个松散沿海省可顺带划入），否则直接删除其非法 `building_port` 而不制造飞地。
6. **检查点 6 — `ai_strategy_default.aggression` 与 1.15 原版触发器兼容性**：
   - 比对原版 Vic3 1.15 `00_default_strategy.txt` 与上游 `ztr_default_strategy.txt` 的完整 `aggression` 块，核实 `ai_conquest_requires_justification`、`has_je_conquest_reason`、`ai_has_systemic_conquest_reason`、`ai_has_systemic_subjugation_reason` 在当前加载栈下是否全部存在且无未知 trigger 报错（避免重演 `can_reach_target_state` 失效问题）。
7. **检查点 7 — `institution_scores` 触发器性能验证**：
   - `ai_strategy_default` 的 `institution_scores` 由引擎周期性对全图所有国家求值。给 `institution_colonial_affairs` 加动态分时，**禁止**写全局 `any_state` 扫描！需核实使用轻量触发器（如 `any_neighbouring_state = { owner = { is_country_type = decentralized } }` 或 `has_variable` / `any_scope_state` 邻接检测，并兼顾海路拓殖国家）的合法性与零卡顿性。

---

## 4. 模块 A：开局政权分布重构、分裂州整理与体量/人口平衡（方向 1 + 体量修正）

### 4.1 区域政权配额蓝图（总人口驱动，282 → ~225–232）

> 原则：以**战略区总人口（认可+松散）**为主要锚点，低人口区（西伯利亚、加拿大、大平原、安第斯等）不硬塞政权；高密低人均区大幅减法，高人口高人均区定向补强；所有 21 个 Tier-2 保护标签与 12 个幸存者完整保留。

| 类别 | 战略区 (`region_*`) | 现状 | 总人口 | 目标 | 净变化 | 选点与执行指导 |
|---|---|---:|---:|---:|---:|---|
| **重度减法** | `region_southern_europe` 南欧 | 21 | 11.95M | **11** | -10 | 优先消亚速尔/阿连特茹双胞胎、卡死的拉古什、及伊比利亚/意半岛重叠微邦 |
| **重度减法** | `region_eastern_europe` 东欧 | 15 | 9.73M | **8** | -7 | 消塔尔图/西普鲁士/基辅双胞胎、卡死的沃鲁/切尔诺维茨、及过密微邦 |
| **重度减法** | `region_russia` 俄罗斯 | 13 | 9.03M | **7** | -6 | 消加利奇/奥廖尔/楚瓦什双胞胎与 10 万以下重叠城邦 |
| **重度减法** | `region_western_europe` 西欧 | 14 | 17.27M | **9** | -5 | 优先撤销首都文化错配的 `ZZZFRENCHLOWCOUNTRIESPORT` 及法/低地/不列颠过密微邦，留均匀空间分布 |
| **重度减法** | `region_balkans` 巴尔干 | 14 | 8.04M | **9** | -5 | **严格保护 4 个东地中海风味标签**；消比萨拉比亚双胞胎、弱势邻居北特兰西瓦尼亚等 |
| **重度减法** | `region_north_africa` 北非 | 11 | 9.85M | **6** | -5 | 消西撒哈拉/费赞/非斯双胞胎与撒哈拉微邦 |
| **重度减法** | `region_central_america` 中美洲 | 14 | 19.39M | **9** | -5 | 消危地马拉双胞胎与过密小国，保留墨西哥/中美洲/加勒比骨架 |
| **中度减法** | `region_northern_europe` 北欧 | 10 | 4.74M | **6** | -4 | 保留 `WGL`、`WIS` + 4 个斯堪的纳维亚均匀锚点 |
| **中度减法** | `region_central_europe` 中欧 | 9 | 8.55M | **6** | -3 | 消石荷双胞胎及德奥重叠城邦；**务必保留**承接 `czech`/`alemannic` 文化的邻邦（如斯洛伐克、巴登） |
| **中度减法** | `region_siberia` 西伯利亚 | 6 | 2.04M | **3** | -3 | 仅留西/中/东 3 个锚点 |
| **中度减法** | `region_central_asia` 中亚 | 8 | 8.32M | **5** | -3 | 消塔里木双胞胎，**保留**承接 `kirgiz`/`pashtun` 文化的邻邦（如浩罕、喀什） |
| **中度减法** | `region_canada` 加拿大 | 5 | 4.21M | **3** | -2 | 留东/中/西 3 锚点 |
| **轻度精简** | `east_africa`(12→10)、`west_africa`(11→10)、`northeast_asia`(11→9)、`oceania`(9→8)、`nile_basin`(6→5)、`arabia`(3→2)、`indochina`(6→6*) | 58 | 154.0M | **50** | -8 | 消除赞比亚/赞比西亚/萨哈林/九州/新南威尔士/科尔多凡/上埃及/也门同州双胞胎，以及东北亚悬殊弱势邻居 `ZZZOUTERMANCHURIAFARM`；印支 2 个分裂州（安南/曼谷）可删 1 + 迁 1 或各消 1 保持 5–6 国 |
| **保持稳定** | `atlantic_coast`(11)、`great_plains`(3)、`pacific_coast`(3)、`near_east`(5*)、`andes`(3)、`southern_africa`(3)、`equatorial_africa`(7)、`himalayas`(2) | 37* | 75.5M | **36** | -1 | 北美 15 保护标签与近东 `ZZZDIYARBAKIRCITY` 零破坏；近东消代尔祖尔双胞胎（撤销弱势邻居 `ZZZDEIREZZORFARM`），保留 4 国或补 1 平衡点 |
| **人口补强** | `region_north_india` 北印度 | 7 | **69.83M** | **10** | **+3** | 在北印空白高人口州（如比哈尔/阿瓦德/中央省/信德等，由 Codex 按空间均匀度+人口选点）新建 3 个 `ZZZ*` 城邦/州政权 |
| **人口补强** | `region_south_india` 南印度 | 4 | **22.61M** | **6** | **+2** | 消马拉巴尔双胞胎（撤销卡死的 `ZZZTRAVANCOREFARM` 或弱势的 `ZZZTRAVANCOREWOOD`），同时在 **`STATE_BOMBAY`（孟买，495 万，带 `marathi`）**、**`STATE_CEYLON`（锡兰，110 万，带 `sinhala`）** 及德干空白大州（如海得拉巴/马哈拉施特拉）共新建 3 国，净增 +2 |
| **人口补强** | `region_south_china` 华南 | 8 | **58.61M** | **10** | **+2** | 消广东东部双胞胎（保留香港或河源其一），在华南空白高人口大州（如四川/湖南/福建/浙江/广西中空缺最大者）新建 3 国，净增 +2 |
| **人口补强** | `region_north_china` 华北 | 7 | **44.30M** | **9** | **+2** | 在华北空白高人口大州（如河南/江苏/安徽/山西/陕西中空缺最大者）新建 2 国 |
| **人口补强** | `region_indonesia` 印尼 | 6 | **27.91M** | **8** | **+2** | 消西里伯斯双胞胎，在爪哇/苏门答腊/婆罗洲/吕宋空白大州新建 3 国，净增 +2 |
| **人口补强** | `region_brazil` 巴西 | 4 | **16.46M** | **6** | **+2** | 在巴西腹地/沿海空白大州（如圣保罗/米纳斯吉拉斯/巴伊亚/伯南布哥中未占者）新建 2 国（巴西本土由 3→5） |
| **空间补强** | `region_greater_persia` 大波斯 | 5 | 10.52M | **7** | **+2** | 补 1 个伊朗高原核心国（如德黑兰/伊斯法罕/法尔斯空白州）+ 1 个阿富汗国（**`STATE_KABUL` 或 `STATE_BALKH`，原生带 `pashtun`**，直接解普什图死锁） |
| **空间调整** | `region_gran_colombia` 大哥伦比亚 | 2 | 4.14M | **3** | **+1** | 原 2 国全挤在 `STATE_BOLIVAR`：撤销其一，在哥伦比亚核心州（如昆迪纳马卡/波哥大）和厄瓜多尔/安蒂奥基亚新建 2 国，净增 +1 |

> *说明：Codex 在执行减法选点时，应使用**确定性打分算法**（优先顺序：① 绝不碰 Tier-2 保护标签与 12 幸存者；② 绝不删掉承担模块 B 死锁州文化承接任务的关键邻邦；③ 优先撤销 30 个非伊利诺伊分裂州的多余双胞胎；④ 优先撤销 `<10万` 迷你炮灰、6 对 11–62× 悬殊邻居的弱势方、以及开局文化卡死国；⑤ 在剩余普通骨架城邦中，使用“最大化剩余政权最小两两间距”的贪心/最大最小距离算法选择撤销目标，并尽量保留 Tier-3 推荐国与州政权）。*

### 4.2 撤销政权的领土、人口与建筑处置
- **领土**：被撤销政权的全部省份划归该州原本的松散政权标签（若该州全由认可政权占据、没有现成松散标签，Codex 须检查 `00_states.txt` 确认其归属策略或避免撤销该州唯一政权）。
- **人口**：默认**归还给该州的松散政权**（按文化/宗教合并进对应 `region_state:<DEC>`，除非该州同时命中 4.4 节的削峰/下调规则）。
- **建筑**：**彻底清除**被撤销政权的全部开局建筑（行政、造纸、兵营、港口等），避免松散政权残留现代建筑。

### 4.3 新增政权的规范（完全沿用上游 Firefall 标准）
- **标签命名**：严格沿用上游格式——城邦为 `ZZZ<STATENAME><HUBTYPE>`（如 `ZZZBOMBAYPORT`、`ZZZCEYLONPORT`、`ZZZKABULCITY`、`ZZZCUNDINAMARCACITY`、`ZZZSAOPAULOCITY`），州政权为 `ZZZ<STATENAME>`（均须校验与上游 `tff_countries.txt` 零重名）。
- **国家定义 (`common/country_definitions/`)**：
  - `color`：从视觉对比度良好、与邻国明显区分的 RGB 中分配；
  - `country_type = recognized`、`tier = city_state`（新增默认城邦，极少数大核心区可用 `principality`）；
  - `cultures`：严格按该州 `add_homeland` 与主要当地人口文化设定（**绝不混入跨洲欧系殖民文化**）；
  - `religion`：按该州最大人口宗教设定；
  - `capital = STATE_XXX`。
- **历史配置 (`common/history/countries/`)**：严格套用上游 `tff_laws_00`..`tff_laws_10`（按地区/随机平衡分配）、`tff_tech_low = yes`，以及 3 个 100 年衰减开局修正（`tff_startup_colonization`、`tff_startup_income_city_state`、`tff_startup_construction_city_state`）。
- **开局建筑与人口**：
  - 领土为围绕该枢纽省的 **5 个连通省份**（含目标枢纽省）；
  - 人口从该州松散人口按比例合理划出 **40 万–150 万**（服从 4.4 节上限与下限）；
  - 建筑严格对照上游同人口规模城邦的中位数标准配置：`building_government_administration`（按人口覆盖行政）、`building_paper_mill`、`building_barrack`（2–6 级），**仅当实际占有该州 `port` 枢纽省时才配置 1 级 `building_port`**。
- **双语本地化**：在 `localization/english/` 与 `localization/simp_chinese/` 同步添加 `<TAG>` 与 `<TAG>_ADJ`（UTF-8 BOM，严格遵循上游命名风味，如 `"Bombay Port"` / `"孟买港邦"`、`"Kabul City"` / `"喀布尔城邦"`）。

### 4.4 开局体量平滑与跨区人口再平衡（Option A：温和平滑）
1. **超密 5 省微型城邦削峰**：任何 5 省以下且开局人口超过 **300 万** 的城邦（如 `ZZZSHANDONGWOOD` 728 万、`ZZZWESTBENGALPORT` 649 万、`ZZZSHAOZHOUMINE`/`PORT` 617 万、`ZZZILEDEFRANCE` 530 万、`ZZZMADRASCITY` 521 万、`ZZZLOWEREGYPTFARM` 498 万、`ZZZRAJPUTANAWOOD` 487 万、`ZZZGUJARATPORT`、`ZZZZHILIWOOD`、`ZZZGUANGDONGFARM` 等），按文化/职业等比例**直接削减人口至 250–300 万**（多余人口直接裁减，不回灌至松散州）。
2. **超大州政权削峰**：`ZZZBUENOSAIRES`（1,064 万，81 省）与 `ZZZSOUTHERNMANCHURIA`（950 万，106 省）直接缩减其开局体量至 **~450–550 万**（可选方案由 Codex 评估：直接等比例削减其过量人口，或同时将外围非核心省归还本地松散政权以减少单国开局直控省数）。
3. **跨区人口总池温和平滑**：
   - 对 **北印 (`region_north_india`)、华南 (`region_south_china`)、华北 (`region_north_china`)** 的巨量松散人口池整体等比例下调 **15–25%**（例如目标收敛到北印 ~52–56M、华南 ~45–48M、华北 ~35–37M），保住东亚/南亚的人口第一梯队特征，同时避免中后期绝对碾压全球；
   - 对保留的 **欧洲核心区（西/中/东/南欧/巴尔干）与美洲核心保留锚点** 进行适度人口补血：确保全图所有保留的认可政权开局人口 **≥15–20 万**（彻底消除 5 万炮灰），其中重点区域锚点政权开局处于 **50–150 万** 区间；受保护的 `ZZZSOUTHCAROLINAMINE` 从 45 万上调至 **~90–100 万** 以缓解与 `ZZZGEORGIA`（511 万）的 11 倍悬殊接壤压制。
4. **幸存者开局兵营理性回调**：将 6 个开局 50 级兵营的幸存者（`WMN`、`WMG`、`WNZ`、`WPX`、`WPT`、`WUY`）回调至 **20–25 级**（高于普通州政权的 2–20 级，保留末世精锐存续设定，但不再开局平推周边或被军费反噬）。

---

## 5. 模块 B：政权文化调整与 FFCS 全球去死锁（方向 2）

### 5.1 31 个死锁松散州全覆盖清单（100% 打通，不改 FFCS 规则）

> 规则：如果某指定接收文化的目标国在模块 A 中被调整/替换，Codex 必须自动将该文化分配给同一地理邻域内的**最终保留政权**，并通过静态校验保证 **0 个死锁州**。

| 区域 | 死锁州 (`STATE_*`) | 所需故土文化 | 推荐解决方式（新设政权 / 邻邦增配主流文化） |
|---|---|---|---|
| **大波斯/高加索** | `STATE_AZERBAIJAN`、`STATE_ELIZAVETPOL`、`STATE_GREATER_CAUCASUS` | `azerbaijani`, `georgian` | 给 **埃里温城邦 (`ZZZARMENIACITY`)** 增加 `azerbaijani`、`georgian` |
| **大波斯/阿富汗** | `STATE_BALKH`、`STATE_KABUL` | `pashtun` | 模块 A 在阿富汗**新建普什图政权原生携带**，并兼给 `ZZZQUETTACITY` 增配 `pashtun` |
| **中欧** | `STATE_BOHEMIA`、`STATE_MORAVIA` | `czech` | 给 **斯洛伐克 (`ZZZSLOVAKIAMINE`)**（及邻近保留德意志城邦如莱比锡/慕尼黑选一）增配 `czech` |
| **中欧** | `STATE_EAST_SWITZERLAND`、`STATE_WEST_SWITZERLAND` | `alemannic` | 给 **巴登 (`ZZZBADENCITY`)** 及法东/萨伏依保留国增配 `alemannic` |
| **巴尔干** | `STATE_ALBANIA`、`STATE_KOSOVO` | `albanian` | 给 **东塞尔维亚 (`ZZZEASTERNSERBIA`)** 与 **阿格里尼翁 (`ZZZTHESSALIAWOOD`，Tier-2)** 增配 `albanian` |
| **巴尔干** | `STATE_SLOVENIA` | `slovene` | 给 **克罗地亚 (`ZZZCROATIAWOOD`)**（或伊斯特拉保留国）增配 `slovene` |
| **东欧/波罗的海** | `STATE_RIGA`、`STATE_COURLAND` | `latvian` | 给 **考纳斯 (`ZZZKAUNASCITY`)** 与 **塔尔图 (`ZZZTARTUCITY`)** 增配 `latvian` |
| **南印** | `STATE_BOMBAY` (4.95M)、`STATE_CEYLON` (1.10M) | `marathi`, `sinhala` | 模块 A 在孟买与锡兰**新建政权原生携带** `marathi` / `sinhala`（可兼给迈索尔/马德拉斯做备份） |
| **喜马拉雅** | `STATE_KASHMIR` | `kashmiri` | 给 **阿姆利则 (`ZZZHILLPUNJABFARM`)** 增配 `kashmiri` |
| **近东** | `STATE_PALESTINE` (0.69M) | `jew` (原仅此 1 个) | 在 `history/states` 为 `STATE_PALESTINE` **补加 `add_homeland = cu:arab`**（由叙利亚/阿勒颇等阿拉伯政权自然拓殖，避免给叙利亚/埃及强加犹太主流文化的违和感） |
| **中亚** | `STATE_KIRGHIZIA` | `kirgiz` | 给 **浩罕 (`ZZZFERGANAFARM`)** 与 **喀什 (`ZZZTIANSHANCITY`)** 增配 `kirgiz` |
| **印支** | `STATE_CAMBODIA` | `khmer` | 给 **曼谷保留国** 与 **荣市 (`ZZZANNAMFARM`)** 增配 `khmer` |
| **安第斯** | `STATE_LA_PAZ`、`STATE_POTOSI`、`STATE_SANTA_CRUZ` | `bolivian`, `quechua`, `aimara` | 给 **伊卡 (`ZZZICAFARM`)**、**亨伯斯通 (`ZZZTARAPACAMINE`)** 与 **巴拉圭 (`ZZZALTOPARAGUAYWOOD`)** 增配 `bolivian`、`quechua`、`aimara` |
| **中美洲** | `STATE_SAN_SALVADOR`、`STATE_NICARAGUA` | `salvadoran`, `nicaraguan` | 给 **洪都拉斯 (`ZZZHONDURASPORT`)** 增配 `salvadoran`/`nicaraguan`，给 **哥斯达黎加 (`ZZZCOSTARICAWOOD`)** 增配 `nicaraguan` |
| **西非** | `STATE_NIGER_DELTA` (2.10M)、`STATE_DAHOMEY` | `ibo`, `ibibio`, `ijaw`, `fon` | 给 **拉各斯 (`ZZZYORUBASTATESPORT`)** 增配 `ibo`、`ibibio`、`ijaw`、`fon` |
| **西非** | `STATE_VOLTA` (1.05M) | `mossi` | 给 **黄金海岸 (`ZZZGOLDCOASTWOOD`)** 增配 `mossi`、`fon` |
| **东非** | `STATE_ZAMBEZI` | `shona` | 给 **赞比亚保留国** 与 **赞比西亚保留国** 增配 `shona` |
| **赤道非** | `STATE_EQUATEUR` | `mongo` | 给 **刚果 (`ZZZCONGOCITY`)** 与 **乌班吉沙立 (`ZZZUBANGISHARIFARM`)** 增配 `mongo` |
| **南非** | `STATE_HEREROLAND` | `herero`, `khoisan` | 给 **博茨瓦纳 (`ZZZBOTSWANAFARM`)** 增配 `herero`、`khoisan` |

### 5.2 清除 19 处非欧政权的跨洲错配欧系主流文化
上游自动生成器按省内历史少数民族人口，将欧洲本土主流文化塞入了以下非欧国家，不仅设定违和，还会在 `uw_reclaim_homelands` 下让非洲/拉美/印尼小国把欧洲视为“未收复故土”。

- **明确删除跨洲欧系文化清单**（对模块 A 后仍保留的标签执行）：
  - 非洲：`ZZZNIGERIAFARM`（删 `british`）、`ZZZBOTSWANAFARM`（删 `british`）、`ZZZSIERRALEONECITY`（删 `british`）、`ZZZSENEGALPORT`（删 `french`）、`ZZZGABONMINE`（删 `french`）、`ZZZZAMBEZIAWOOD`/`PORT`（删 `portuguese`）、`ZZZLOURENCOMARQUESPORT`（删 `portuguese`）、`ZZZWESTSAHARAPORT`/`FARM`（删 `spanish`）
  - 东南亚/大洋洲：`ZZZSOUTHSUMATRACITY`（删 `dutch`）、`ZZZSOLOMONISLANDSWOOD`（删 `british`）
  - 拉美：`ZZZCOSTARICAWOOD`（删 `german`）、`ZZZSANTIAGOWOOD`（删 `german`）、`ZZZTARAPACAMINE`（删 `german`, `spanish`）、`ZZZPANAMAPORT`（删 `spanish`）、`ZZZSINALOAWOOD`（删 `spanish`）
- **需 Codex 单独核验后处理**：
  - `ZZZNEWHAMPSHIREWOOD`（`french`）、`ZZZNEWMEXICOFARM`（`spanish`）、`ZZZNEWYORKFARM`（`italian`）：经检查点 4 确认不破坏 `2050-firefall-myflavor` 北美脚本后，删除这 3 个欧系跨洲文化；
  - `WPX` / `WFI`（幸存者带 `british`）：建议同步删除 `british`（或核实是否影响 `tff_formables` 如 `AST`/`NZL`，经查它们均非英联邦成立必须）以防触发对英国本土的故土战意；
  - `ZZZALRIFCITY`（摩洛哥直布罗陀海峡对岸，带 `spanish`）：因通过 `adjacencies.csv` 与西班牙直接相连，Codex 可按需决定删 `spanish`（更纯粹的北非政权）或保留。
- **保留合理地理毗邻双语文化**：切勿误删俄-中亚（`russian`+`kazak`/`yakut`/`ugrian`/`tatar`）、乌-俄（`ukrainian`+`russian`）、土-希（`ZZZEASTERNTHRACEWOOD`）、希-保（`ZZZWESTERNTHRACECITY`）等真实毗邻文化。

### 5.3 开局卡死政权收口
核查全图所有保留的非岛屿认可政权（不含明确跳过的 `WNZ`/`WIS`/`WMG`/`WUY`/`WHY` 孤立幸存者）：
- `ZZZFRENCHLOWCOUNTRIESPORT`、`ZZZALENTEJOFARM`、`ZZZBUKOVINACITY`、`ZZZTARTUWOOD`、`ZZZTRAVANCOREFARM` 若在模块 A 中被撤销则自然解决；若任一被保留，必须为其补齐本州或接壤松散州的故土文化。

---

## 6. 模块 C：开局硬伤修复（幽灵港口 + 省 `30772` 冲突）

1. **90 个幽灵港口修复（零修改 `map_data/state_regions`）**：
   - **43 个完全内陆国**（无海边像素接触）中仍保留者：在生成的 `common/history/buildings/00_buildings.txt` 中直接**删除 `building_port`**。
   - **47 个已临海但未占本州 `port` 枢纽省的国家**中仍保留者：
     - 程序化检查该州 `port` 枢纽省（从 `map_data/state_regions/*.txt` 读取）当前归属：
     - 若归属**松散政权**且与该国当前领土直接邻接（或通过 ≤2 个同州松散沿海省即可连通且不割裂其他认可国），则在 `00_states.txt` 中将该 `port` 枢纽省（及必要过渡省）划归该国，使其港口合法运转；
     - 若 `port` 枢纽省归属**其他认可政权**或距离过远形成飞地，则直接**删除该国的非法 `building_port`**。
2. **省 `30772` 双重归属 Bug 修复**：
   - 上游 `00_states.txt` 中省 `30772` 同时被 `N53`（`STATE_SOUTH_CAMEROON`）与 `M63`（`STATE_NORTH_ANGOLA`）声明。
   - Codex 读取 `map_data/state_regions/` 核实该省（对应十六进制省 ID）唯一合法归属的 `STATE_*`，并从错误一方的 `owned_provinces` 中移除。

---

## 7. 模块 D：AI 战争欲与恶名梯度重调（方向 3 — 精准定向好战、防小绵羊）

> **核心原则**：**不动统一战争 (`uw_union_war`)**；对**宣称与非松散主流文化故土**维持强进攻欲；对**无关领土**大幅遏制无脑混战，但**保留强国/宿敌/修正主义国家的合理侵略性（绝不变小绵羊）**。

### 7.1 已查实的 4 个代码根因
1. **`uw_reclaim_homelands` 全图霸屏（98.6%）**：`uw_has_unowned_primary_culture_homeland` 未排除松散政权占据的故土，且 `core-balance` 将其权重拉到 `150 + 150(adj) + 250(claim) × 1.5`，碾压和平/均势/修正主义策略。
2. **该策略的进攻参数为全局无差别拉满**：基础 `aggression = 1.0`、`boldness = +50`、`recklessness = +0.35`、`neutrality = 10`、`secret_goal_weights.conquer = 2.0`、`undesirable_infamy = 62.5 / unacceptable = 100`，对无关邻居也同样好战且全图乱卷第三方博弈。
3. **上游抹除 Vic3 1.15 无理由战争抑制**：Firefall 的 `ztr_default_strategy.txt` 用旧版 `aggression` 覆盖了 `ai_strategy_default`，丢掉了原版 1.15 的 `ai_unjustified_war_restraint`（无正当理由侵略乘数），令全图无理由进攻欲凭空放大 6.67×。
4. **旧版恶名公式在 2050 过分廉价**：`core-balance/common/war_goal_types/ffpa_state_wargoal_infamy.txt` 沿用旧版 1.13 绝对人口公式 × `0.85`，在 2050 低人口状态下无理由吃 1 个普通州仅 **5–8 恶名**。

### 7.2 精确改造方案

1. **恢复适度的无理由战争抑制（`ai_strategy_default.aggression`）**：
   - 在 `2050-firefall-core-balance` 的 `INJECT:ai_strategy_default`（须经检查点 2 确认完整承接 `ztr_default_strategy.txt` 的逻辑）末尾补回 1.15 的无正当理由战争判断块；
   - **防小绵羊校准**：系数不照搬原版保守的 `0.15`，而是设为 **`0.35`**（相较现状 `1.0` 压低 65%，但比原版 1.15 活跃 2.3×，强国/宿敌/野心战略依然会发动地缘战争）。
2. **重构 `common/ai_strategies/uw_homeland_strategies.txt` 与 `common/scripted_triggers/ffpa_ai_claim_triggers.txt`**：
   - **新增/修正非松散故土触发器**（例如 `ffpa_has_unowned_non_decentralized_homeland` / `ffpa_has_adjacent_unowned_non_decentralized_homeland`）：只统计被 `NOT = { is_country_type = decentralized }` 国家占据的主流文化故土（松散州靠 FFCS 拓殖，不触发好战战略！）；保留 `ffpa_has_unowned_claimed_state` 等既有接口名不变。
   - **`possible` 与 `weight`**：
     - `possible` 要求存在非松散政权占据的宣称或主流文化故土；
     - 基础 `weight` 从 `150 → 60`，邻接非松散故土 `+80`（不再霸屏，把舞台还给 `rules_based_security`、`security_state_revisionism`、`territorial_expansion`、`superpower_command_hegemony` 等有性格的战略）；保持存在可执行宣称时的高优先级。
   - **定向好战、无关适度克制（居中校准）**：
     - `aggression`：基础从 `1.0 → 0.30`；当 `scope:target_country` 持有本国**宣称或主流文化故土**（且非附庸）时依然叠加 `+2.0`，接壤 `+1.5`，`country_rank <= root.country_rank` 再 `+0.75`；
     - `diplomatic_play_boldness`：基础从 `+50 → +10`；对持有宣称/故土目标叠加 `+50`（净 `+60`）；
     - `diplomatic_play_neutrality`：从 `10 → 70`（显著减少全图乱站队，但保留合理列强干涉）；
     - `recklessness`：从 `+0.35 → +0.10`；
     - `secret_goal_weights`：移除 `conquer = 2.0`（改为 `conquer = 1.0`），完全依托已有的定向 `secret_goal_scores.conquer`（只对宣称/故土持有国加 `+500/+1000`）；
     - `undesirable_infamy_level`：基础从 `50 → 35`（民族主义下 `43.75`）；`unacceptable_infamy_level`：从 `100 → 75`。
3. **重调州战争目标恶名梯度（`common/war_goal_types/ffpa_state_wargoal_infamy.txt`）**：
   - **核心目标（Round 3 Q3 校准）**：让 2050 环境下无宣称、非故土的 `conquer_state` 落在 **~8–12 恶名**（当前约 5–8，太低；14–22 太高会冻结扩张），同时拉开与故土/宣称的清晰差距：
     - **无宣称、非故土 `conquer_state`**：调整基础值 / 缩放倍率，使 2050 典型州（20 万–150 万人口）耗费约 **8–12 恶名**（大人口枢纽州可略高至 ~13–15）；
     - **主流文化故土 `conquer_state`**：给予明显减免（例如综合折扣约 **-45% ~ -50%**，典型耗费 ~4–6 恶名）；
     - **有宣称 `return_state`**：维持低廉恶名（典型 ~2–5 恶名）。
   - 同步更新 `scripts/validate_state_wargoal_infamy.py` 的预期区间断言。

---

## 8. 模块 E：系统性 AI 国内经济发育与机构升级修复（追加方向 — 解决全图普遍问题）

> **强调**：`ZZZGEORGIA`（佐治亚政权）只是典型样本，以下两项改造针对的是**全图所有 AI 国家的系统性底层 Bug**，必须从全局机制层面根治，**禁止写任何针对 `ZZZGEORGIA` 的特判硬编码**！

### 8.1 E1：根治全图 AI 经济与建造部门停滞

#### 已查实的普遍根因（经 2054 实机存档 `autosave.txt` 交叉验证）
1. **根因 1A — `INJECT:` 失效导致全球非欧/非东亚 AI 锁死农业/种植园战略**：
   - 上游 Firefall `ztr_admin_strategies.txt` 使用 `REPLACE:ai_strategy_industrial_expansion`（`value = -50`，仅欧洲 `+250`、东亚 `+1000`、东南亚 `+250`）与 `REPLACE:ai_strategy_resource_expansion`（乘以 `clamp((literacy_rate - 0.1)/0.2, 0, 1)`，而开局 Tick 0 `literacy_rate = 0` 导致权重归零）。
   - `core-balance/common/ai_strategies/zzzz_ffpa_ai_development.txt` 错误使用 `INJECT:`，在 Vic3 1.15 数据库合并中被上游 `REPLACE:` 彻底覆盖！
   - 实机后果：551 个 AI 中，**100% 的 `industrial_expansion`（121/121）局限在欧洲与东亚/东南亚**，美洲/非洲/中东/大洋洲为 0；**`resource_expansion` 全图仅 1 国**；佐治亚等 33 个认可国被迫锁死 `plantation_economy`（`bg_manufacturing = 0.5`，无 `1.25×` 建造倍率），另 146 个认可国被迫锁死 `agricultural_expansion`（`bg_manufacturing = 0.5`）。
   - 同时 `scripts/check_ai_development.py` 存在误判缺陷：它把 `INJECT:` 模拟成了覆盖 `REPLACE:`，导致静态测试全绿而实机完全失效！
2. **根因 1B — 免费虚空建造点陷阱锁死建造部门扩张**：
   - 上游 `tff_startup_construction_*` 白送 `+80`（幸存者）、`+40`（州政权）、`+20`（城邦）虚空建造，加上原版基础 `+10` = 49–86 免费建造。
   - `zzzz_ffpa_ai_development.txt` 重写 `wanted_construction_output` 时移除了原版列强/大国基础值（`+75/+50/+25`），导致佐治亚期望建造仅 `46.8 < 49.0`（直接触发 `EXCESSIVE_THRESHOLD = 1.05` 停建）。
   - 实机后果：**10/17 个州政权与 100% 的幸存者建造部门为 0 级**，眼睁睁看着 £1.5M–£4.2M 投资池和 £25k–£70k/周财政盈余在国库里发霉！

#### 精确改造方案
1. **修复经济战略覆盖模式（`common/ai_strategies/zzzz_ffpa_ai_development.txt`）**：
   - 将 `ai_strategy_industrial_expansion` 与 `ai_strategy_resource_expansion` 由 `INJECT:` 改为 **`REPLACE:`**（完整承接上游 `ztr_admin_strategies.txt` 的 `subsidies`、`goods_stances`、`possible`、`icon`、`type` 等非权重字段，避免丢任何 Tech & Res 现代商品立场）；
   - 权重计算**完全解除大洲锁死**，并在低/零识字率下保持正基值（例如 `min = 0.75`，确保 Tick 0 也能正常入选）；
   - 检查原版 `ai_strategy_agricultural_expansion` 与 `ai_strategy_plantation_economy` 在低识字率/特定地理区域（如 Dixie `plantation_economy` 权重可达 67.5–101）下的竞争关系：必要时一并调整它们的权重上限或对工业/资源战略给予更具竞争力的权重（如具备 `law_interventionism`/`law_laissez_faire` 或拥有矿产/城市人口的非传统主义国家更倾向选 `industrial_expansion` / `resource_expansion`），使全球各大洲具备工业潜力的国家都能正常工业化，而不再把佐治亚及美洲/非洲/中东国家一刀切塞进 `bg_manufacturing = 0.5`。
2. **修复 `wanted_construction_output` 免费建造点陷阱**：
   - 在 `ai_strategy_default.wanted_construction_output` 中，**显式叠加当前生效的免费建造修正基准**（或者按国家实际拥有的 `tff_startup_construction_city_state` / `_state_regime` / `_survivor` 修正叠加相应基数——注意上游修正是 100 年线性衰减的，可直接按 `has_modifier` 叠加适度基数如 `+15` / `+35` / `+60`，或结合 `country_rank` 基础值与更高的 `fixed_income` / `investment_pool_income` 斜率）；
   - 原则：只要国家正享受巨额盈余与投资池增长（且未触及原生债务停建保护），`wanted_construction_output` 必须明显高于其免费虚空建造值，驱动 AI 持续扩建 `building_construction_sector` 消化投资池；同时保留原生债务/赤字刹车机制，防止穷小国透支破产。
3. **修复 `scripts/check_ai_development.py`**：
   - 修正其合并模拟器，使其严格遵循 Vic3 1.15 的 `REPLACE:` > `INJECT:` 真实语义，并增加对佐治亚、州政权、幸存者及非欧/非东亚国家的回归断言。

### 8.2 E2：根治全图 AI 国内机构（尤其是殖民机构）长期卡 1 级

#### 已查实的普遍根因（经 2054 实机存档验证：76.1% 殖民机构、90% 教育、92.2% 医疗卡 1 级）
1. **2050 低人均 GDP 撞穿机构预算硬帽**：原版 `MAX_INSTITUTION_SPENDING_BASE = 0.015` + `PER_INSTITUTION = 0.005` 按**周 GDP** 设上限，但机构行政力成本按**已整合人口**（及 10 BUR 下限）计算；2050 废土人均 GDP 极低，导致 **57.8% 的 AI 在现有低等级就触发支出上限停升**（尽管国库爆满且行政力盈余）。
2. **政治战略严重饿死殖民/教育/医疗**：保守/反动战略给 `police`/`home_affairs` 高达 `150–200` 分，而 `colonial_affairs` 仅 `50–100`（`consolidation`/`confrontation_agenda` 甚至彻底漏写，只有 `10` 分），加上 `INSTITUTION_CURRENT_INVESTMENT_DIVISOR = 0.25`，AI 会连续 4 年死磕把警察和内政升到 3 级，随后撞预算帽彻底忽略殖民、教育和医疗。
3. **行政力冗余上限偏低**：`MONEY_SPENDING_BUREAUCRACY_DESIRED = 1.20` / `EXCESSIVE = 1.30`，AI 刚超 1.2 倍行政力就停建政府行政机构，24.3% 国家连升 1 级机构的行政力余量都攒不出来。

#### 精确改造方案
1. **调整 AI 机构与行政力 Defines（`common/defines/zzzz_ffpa_ai_development_defines.txt`）**：
   - `MAX_INSTITUTION_SPENDING_BASE = 0.04`（原版 `0.015`）
   - `MAX_INSTITUTION_SPENDING_PER_INSTITUTION = 0.01`（原版 `0.005`）
   - `INSTITUTION_CURRENT_INVESTMENT_DIVISOR = 0.75`（原版 `0.25`，让已升过级的机构得分快速衰减，阻止死磕警察/内政到 3 级才看其他机构）
   - `MONEY_SPENDING_BUREAUCRACY_DESIRED_THRESHOLD = 1.35`（原版 `1.20`）
   - `MONEY_SPENDING_BUREAUCRACY_EXCESSIVE_THRESHOLD = 1.50`（原版 `1.30`）
   - **不改** `DAILY_INSTITUTION_SIZE_CHANGE`（维持原版 `0.0028` 升级耗时不变）。
2. **在 `ai_strategy_default.institution_scores` 注入动态殖民优先级与教育/医疗补权**（须经检查点 2 核实不会被下游 `setting-adapter` 覆盖！）：
   - `institution_colonial_affairs`：当国家启用任一殖民法（`law_colonial_resettlement` / `law_frontier_colonization` / `law_colonial_exploitation`）且满足轻量拓殖需求判定（例如接壤松散政权州，或存在活跃 FFCS 拓殖项目/变量，具体轻量 trigger 由 Codex 按检查点 7 核实优化）时，动态附加 **`+180` ~ `+220`**（确保压过反动/保守战略的警察与内政，并覆盖 `consolidation`/`confrontation_agenda` 漏写的盲区；周围拓殖完成后自动回落）；
   - `institution_schools` 与 `institution_health_system`：各附加 **`+60`** 基础分，促成教育、医疗与安全机构的均衡升级。

---

## 9. 工程实现架构、风险清单与验收闭环

### 9.1 推荐的脚本与文件组织（全部在 `2050-firefall-core-balance/` 内）

建议构建**数据驱动、可幂等复现**的生成与校验管线（风格与本仓库 `scripts/generate_sparse_survivor_borders.py` 和 `v115-compat/tools/build_resources.py` 保持一致）：

- **配置与生成器**：
  - `scripts/opening_rebalance_spec.json`（或 Python 数据模块）：声明化记录区域目标配额、手工锁定的新设 `ZZZ*` 国家设计、文化增删映射表、削峰/调剂参数、幸存者兵营目标，方便日后微调。
  - `scripts/generate_opening_rebalance.py`：读取上游 Firefall 与 `v115-compat` 数据（全部经 CLI 参数传入，零硬编码路径），生成并支持 `--check` 幂等比对：
    - `common/country_definitions/zzzz_ffpa_opening_countries.txt`（文化 `REPLACE:` 修改 + 新 `ZZZ*` 国家定义）
    - `common/history/countries/zzzz_ffpa_new_countries.txt`（新 `ZZZ*` 国家开局法律/科技/修正）
    - `common/history/states/00_states.txt`（或经检查点 1 确定的最优历史覆盖方式，含撤销国归还、新国领土、港口省划转、巴勒斯坦 `add_homeland = cu:arab`、省 `30772` 修复、以及原 `zzzz_ffpa_sparse_survivor_borders.txt` 的无冲突协同）
    - `common/history/pops/00_pops.txt`（撤销国人口归还、新国人口划拨、超密城邦/超大州削峰、中印松散池下调 15–25%、欧美锚点补血及 ≥15–20 万下限、以及 `zzzz_ffpa_alaska_compensation.txt` 协同）
    - `common/history/buildings/00_buildings.txt`（清撤销国建筑、建新国标准建筑、删 43 内陆+无解沿海幽灵港口、幸存者 50 营→20–25 营、以及 `zzzz_ffpa_alaska_compensation.txt` 协同）
    - `localization/english/ffpa_opening_countries_l_english.yml` & `localization/simp_chinese/ffpa_opening_countries_l_simp_chinese.yml`（UTF-8 BOM，中英双语键 100% 同步）
    - （如检查点 3 需要）新国家配套的 `common/flag_definitions/` 或 `common/country_creation/` 文件。
- **AI 与战争/经济/机构文件**：
  - `common/ai_strategies/uw_homeland_strategies.txt`
  - `common/scripted_triggers/ffpa_ai_claim_triggers.txt`
  - `common/ai_strategies/zzzz_ffpa_ai_development.txt`
  - `common/ai_strategies/zzzz_ffpa_ai_war_and_institutions.txt`（或合入 `zzzz_ffpa_ai_development.txt` / 统一管理 `INJECT:ai_strategy_default`，避免同一 Mod 内多个文件分散注入 `ai_strategy_default` 产生同键覆盖！）
  - `common/war_goal_types/ffpa_state_wargoal_infamy.txt`
  - `common/defines/zzzz_ffpa_ai_development_defines.txt`
- **自动化静态校验器**：
  - `scripts/check_opening_rebalance.py`：一键验证全部硬指标（见 9.3）。
  - 更新既有 `scripts/check_ai_development.py` 与 `scripts/validate_state_wargoal_infamy.py`。
  - 同步更新 `2050-firefall-core-balance/AGENTS.md` 与 `README.md` 的模块所有权与校验命令说明。

### 9.2 关键风险登记簿（Codex 施工中重点防范）

| # | 风险点 | 触发后果 | 规避措施 |
|---|---|---|---|
| **R1** | `INJECT:ai_strategy_default` 在同一 Mod 内或跨 Mod（`setting-adapter`、`ffcs`、`core-balance`）出现同名子表互盖 | `institution_scores`、`aggression`、`wanted_construction_output` 之一被静默抹掉 | 开工前完成检查点 2 全栈扫描；本 Mod 内同一子表只允许在一处定义；如 `setting-adapter` 后加载覆盖了 `institution_scores`，明确记录并协同调整 |
| **R2** | 上游 `REPLACE:` 压掉下游 `INJECT:` | 类似此前 `zzzz_ffpa_ai_development.txt` 静态测试通过但实机完全失效 | 所有目标对象均用真实加载顺序模拟器核验；`industrial_expansion` / `resource_expansion` 改用 `REPLACE:` |
| **R3** | `00_states/pops/buildings.txt` 同路径替换与既有 `zzzz_ffpa_sparse_survivor_borders.txt` / `alaska_compensation.txt` 叠加冲突 | 阿拉斯加人口翻倍或省归属异常 | 显式处理两套文件的先后关系（或在生成器中整合保留其逻辑并确保 `generate_sparse_survivor_borders.py --check` 仍可通过/清晰替代） |
| **R4** | 撤销国后上游 `history/countries/<tag>.txt` 或 `v115-compat/tff_objectives.txt` 残留悬空引用 | `error.log` 报错或开局推荐卡片空白 | 核实 `c:TAG ?= { ... }` 静默跳过机制；尽量不撤销 Tier-3 推荐标签（如撤销广东东部其一则报告/同步 `tff_objectives.txt`） |
| **R5** | 误删模块 B 依赖的邻邦（如埃里温、斯洛伐克、巴登、东塞尔维亚、考纳斯、塔尔图、浩罕、拉各斯等） | 死锁州文化加到了已撤销的空国上 | 在 `check_opening_rebalance.py` 中硬断言“每个文化增配目标国必须在最终保留列表内，且全图 0 个松散州死锁” |
| **R6** | 港口省划转制造飞地或切碎邻国 | 地图视觉破碎、陆路断连 | 严格基于省邻接图检查连通性，仅在可直接连通时划转，否则删非法港口 |
| **R7** | `institution_scores` 使用重型全局扫描 trigger | 游戏每月/周帧率明显掉帧 | 禁止全局 `any_state`，改用 `any_neighbouring_state` / 轻量变量或州级局部判断 |
| **R8** | 新增 `ZZZ*` 国家缺旗帜/本地化/人口宗教错配 | 游戏内显示黑旗/乱码键名/开局暴动 | 核实上游 `flag_definitions` 机制；校验器强制检查双语键、UTF-8 BOM、有效 RGB 颜色与非零人口 |
| **R9** | `wanted_construction_output` 调得过于激进导致小国赤字破产 | AI 小城邦大面积违约 | 保留原生债务与赤字刹车 defines，观察局重点抽查小城邦、佐治亚与幸存者的国库/投资池/建造部门曲线 |
| **R10** | `conquer_state` 恶名偏高或 `aggression` 偏低导致 AI 变小绵羊 | 中后期地图僵化、无大国博弈 | 严格按 Round 3 Q3 校准（无理由抑制 `0.35`、非故土恶名 **8–12**、基础侵略 `0.30`、释放修正主义/扩张战略）并在 5 年观察局实测宣战频次 |

### 9.3 多阶段验收清单

#### 阶段 1：自动化静态校验（Codex 施工后必须全部通过）
1. `python3 scripts/generate_opening_rebalance.py --check ...` 幂等通过；
2. `python3 scripts/check_opening_rebalance.py ...` 全部断言通过：
   - 认可政权总数落在 `220–232`，各战略区符合蓝图配额；
   - **21 个 Tier-2 保护标签 + 12 个幸存者 + 4 个核心松散标签 100% 存活**；
   - 除 `STATE_ILLINOIS` 外，**0 个州存在 ≥2 个认可政权**；
   - **0 个幽灵港口**（每个拥有 `building_port` 的国家均实际占有该州 `port` 枢纽省）；
   - **0 个省份双重归属冲突**（含省 `30772`）；
   - **0 个全球 FFCS 死锁松散州**（全图所有松散州至少与 1 个保留认可国的主流文化故土匹配）；
   - 除明确排除的孤立幸存者外，所有保留的非岛屿国至少有 1 个可达故土拓殖目标；
   - 19 处跨洲错配欧系主流文化已按清单清理；
   - 5 省微型城邦人口 ≤300 万、布宜诺斯艾利斯/南满 ≤550 万、所有保留认可国人口 ≥15 万、6 个幸存者兵营 = 20–25 级；
   - 双语本地化（英文/简体中文）键集合 100% 一致、UTF-8 BOM、零重复键；
   - 所有新增/修改 Paradox Script 括号平衡、零语法错误。
3. `python3 scripts/check_ai_development.py ...`（升级版，含真实 `REPLACE:`/`INJECT:` 加载序验证）通过；
4. `python3 scripts/validate_state_wargoal_infamy.py`（更新至 8–12 目标区间）通过；
5. `git diff --check` 无空白/格式错误；检查 `.metadata/metadata.json` 可解析。

#### 阶段 2：实机观察局验收（由用户或测试环境执行 Day-0 + Year-5 存档抽检）
1. **Day-0 启动日志**：检查 `logs/error.log`，本次改动引入的新错误为 **0**（无无效国家/州/建筑/trigger/重复键报错）。
2. **开局地图核验**：确认总国数、新增国家旗帜与中英文名、孟买/锡兰/阿富汗/哥伦比亚/华南/华北/北印/巴西/印尼布局自然，无飞地与幽灵港口。
3. **Year-5（约 2055 年）AI 行为抽检**：
   - **国内经济**：佐治亚（`ZZZGEORGIA`）、其他富余州政权及幸存者正常走出种植园/0 建造陷阱，建造部门显著增长且投资池正常消耗；欧美/非/拉美均正常出现 `industrial_expansion` / `resource_expansion`；
   - **国内机构**：拓殖期 AI 普遍将 `institution_colonial_affairs` 升至 **2–4 级**，`institution_schools` 与 `institution_health_system` 同步提升，不再大面积卡 1 级；
   - **战争欲与拓殖**：同文化/有宣称领土正常爆发收复战争，强权与修正主义国家保留合理地缘侵略性，同时全图不再出现无脑跨文化混战与大规模乱掺和第三方博弈；高加索（埃里温）、孟买、中欧、巴尔干、波罗的海、安第斯、西非等原死锁区顺利展开文化拓殖。
