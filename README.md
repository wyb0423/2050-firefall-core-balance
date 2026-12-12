# 2050 Firefall — Core Balance Adapter

面向 Victoria 3 1.15、`2050: The Fire Falls` 与 `[1.15] Tech & Res` 的个人核心平衡适配。该 Mod 从旧版 `2050 Firefall — Personal Preferences Adapter`（现 `FFPA — Firefall Flavor Pack`）中独立拆出，负责开局政权与人口、统一战争、AI 对外与国内战略、殖民塑形和通用平衡。

## 依赖与加载顺序

必需依赖：

- `2050: The Fire Falls`
- `[1.15] Tech & Res`
- `2050 Firefall — Victoria 3 1.15 Compatibility`

推荐完整加载顺序：

1. `[1.15] Tech & Res`
2. `Auto-Apply PMs`
3. `Auto-Apply Automation PMs`
4. `2050: The Fire Falls`
5. `2050 Firefall — Victoria 3 1.15 Compatibility`
6. `2050 Firefall — Core Balance Adapter`
7. `FFPA — Low-Workforce Building Pruning`
8. `FFPA — Building Pruning: Tech & Res Compatibility`
9. `FFPA — Tech & Res Auto PM Adapter`
10. `FFPA — Firefall Flavor Pack`

本 Mod 本身不依赖两个 Auto-Apply Mod 或 FFPA Firefall Flavor Pack。将本 Mod 放在 Firefall 与 Tech & Res 之后，是为了让覆盖和注入针对完整上游数据库生效。

使用相邻 `2050-firefall-v115-compat` 仓库的 `tools/build_resources.py` 同步真实资源地图与本包阿拉斯加覆盖。阿拉斯加仅保留安克雷奇农场枢纽，撤销固定 140 耕地，采用真实资源的 13；人口和历史建筑补偿保留。`generate_sparse_survivor_borders.py --check` 核对本覆盖除枢纽外与相邻兼容包地图一致。生成及存档迁移方法见兼容包 README。

## 可选公司兼容

### 立陶宛公司

启用 More Unique Companies 后，基础兼容包的 tools/build_optional.py 在本包生成同路径的 00_flavoured_companies_Lithuania.txt。Stumbras 和 Sanitas 各有五处地理条件改用考纳斯州。原文件的其他内容及水培、制药兼容补丁保持不变。此文件由 .optional-lithuania-files.json 单独校验，随播放集在本机生成或清理。

### 飞机名品

播放集同时启用 More Unique Companies 时，本包位于公司包及其 Tech & Res 兼容补丁之后。1.15 基础兼容包的 tools/build_optional.py 可在此生成两份同路径脚本和两份本地化文件，把喷火与容克合并为“欧洲名制飞机”。原版西科斯基飞机和日本飞机保持独立，飞机工业的建筑类型仍由公司兼容补丁提供。

飞机和立陶宛公司的生成文件及两份校验清单均随仓库发布。切换播放集后，请将重新生成的文件和清单一并提交。切换播放集或停用公司包后，按基础兼容包 README 重新执行 --apply 和 --check。撤回整组可选兼容前执行 --clear，勿手工改动生成文件。

### 更新后如何核对公司覆盖

1. 核对实际加载顺序。1.15 基础兼容包生成文件，后置的 Core Balance 提供同路径覆盖。改了前置包的脚本而最终文件仍由公司包提供时，游戏会继续读旧条件。
2. 在立陶宛公司的总部、解锁、成立、AI 意愿和建造目标五处核对考纳斯州。进入公司界面检查两家公司，再推进一次月度结算。只看首选总部会漏掉其他入口。
3. 飞机名品应为西科斯基、欧洲名制飞机和日本飞机。核对 Supermarine、Junkers 与 SCADTA 的引用和双语名称。其他商品另行统计，食品超限不能靠飞机方案推断已经解决。

生成或切换可选覆盖后，在基础兼容包运行 `tools/build_optional.py` 的 `--check`，并检查本仓库相应的产物和两份清单。若未启用公司包，核对旧覆盖已按清单清理。

## 统一战争 10% 恶名

- 为 Firefall 的 `uw_infamy_cost` 增加 10% 规则选项。
- 新增 `dp_union_war_tenth` 与 `ffpa_union_war_annex_country_tenth`。
- 把 10% 分支接入 Firefall 的 AI 恶名估值和四种统一战争开战流程。
- 不修改 Firefall 原有的 0%、25%、50% 与 100% 分支。
- 10% 分支从基础兼容包读取原有的总人口倍率上限 50。普通征服与归还州使用独立的州战争目标公式。

## 2050 开局分布

新开局有 227 个认可政权。原有 282 国中撤销 75 国，另建 20 个五省城邦。北印度、南印度、华南、华北、印尼、巴西、大波斯和大哥伦比亚分别有 10、6、10、9、8、6、7、3 国。伊利诺伊保留两个北美前驱。同州撤销方的人口归还当地松散政权，原本仅有双城邦的四州并入保留国。

北印、华南和华北的剩余松散人口池各下调 20%。超密微邦削至 275 万，布宜诺斯艾利斯与南满各 500 万，南卡罗来纳 95 万。六个原有 50 级兵营的幸存者降至 24 级。新城邦沿用 Firefall 的低科技、法律组、百年衰减修正与通用旗帜机制。

埃里温获得阿塞拜疆与格鲁吉亚文化，巴勒斯坦增加阿拉伯故土。其余增配与清理逐国列在 `scripts/opening_spec.py`。静态验收分别检查松散州的全球故土匹配，以及保留的大陆政权是否有实际相邻的匹配目标。海岛远征、疟疾门槛和项目调度要在游戏内观察。

开局省份按有效州表与像素地图生成。历史港口沿用既有的港口省划转规则，实际拥有海岸或本州港口枢纽的政权保留港口。沿海新城邦开局获得 1 级港口，其中宿迁、巴达维亚和达沃在现有领土上补建。当前 110 个沿海认可政权均有港口，海路定居仍使用州表里的原有登陆地块。

重复省 `xC02050` 仅归南喀麦隆 N53。1.15 对照存档中南喀麦隆有 38 省、北安哥拉有 22 省；地图源分别列 38 和 23 省。北安哥拉 M63 原有的 34,421 人按原文化并入本州 M62。稀疏幸存者与阿拉斯加补偿仍由三个既有后加载文件各应用一次。

227 个认可政权各在首都拥有一级贸易中心，沿用原版建筑自持和普通交易量生产方式。资源建筑按各国实占的 `region_state` 分配。地块人口不足 50 万、50 万至不足 150 万、至少 150 万时，铁矿、煤矿、伐木场与渔场的合计目标分别为 1、2、3 级。已有合法等级计入总数，新增等级优先分给地块上等级较少的可建种类。当前 232 个地块中，合计 0、1、2、3 级的分别有 7、65、103、57 个。

生成器读取各国历史中的开局科技和法律，以及兼容包地图按建筑键记录的固定资源和已探明矿藏。铁、煤需要 `shaft_mining`，渔场要求实占至少一个临海省。1.15.3 的分裂州容量按各持有方可通行省份的加权份额计算，普通省权重为 1，优质土地取 `SPLIT_STATE_PRIME_LAND_WEIGHT`（当前为 5），资源等级就近取整。没有合法容量时保留空地。阿拉斯加是唯一历史例外：WAK 的 2 级伐木补偿由原补偿文件提供，超过其开局伐木上限 0，仍占用两个名额；主建筑历史仅为该地块补 1 级渔场。历史写入量与引擎在新战役中最终保留的等级需分别核对。

### 生成与验证

从 Mod 根目录执行以下命令。GAME、TECHRES、FIREFALL、COMPAT 替换为安装目录，LOAD_ORDER 为启动器的 content_load.json。地图生成与检查使用 Python 3、NumPy 与 Pillow。

```sh
python3 scripts/generate_opening_rebalance.py --game-root GAME --techres-root TECHRES --firefall-root FIREFALL --compat-root COMPAT
python3 scripts/generate_opening_rebalance.py --check --game-root GAME --techres-root TECHRES --firefall-root FIREFALL --compat-root COMPAT
python3 scripts/check_opening_rebalance.py --game-root GAME --techres-root TECHRES --firefall-root FIREFALL --compat-root COMPAT --load-order LOAD_ORDER
python3 scripts/generate_sparse_survivor_borders.py --check FIREFALL
python3 scripts/check_ai_development.py --game-root GAME --techres-root TECHRES --firefall-root FIREFALL --load-order LOAD_ORDER
python3 scripts/validate_state_wargoal_infamy.py --game-root GAME
```

开局推荐沿用 1.15 基础兼容包的三张目标插图和推荐顺序。生成器从兼容包读取 `common/objectives/tff_objectives.txt`，在本包的同路径文件中移除已撤销政权的卡片。当前只移除 `ZZZSHAOZHOUMINE`，保留香港港邦 `ZZZSHAOZHOUPORT`。加载顺序检查会核对每张推荐卡片对应的政权在开局拥有领土且为认可政权。

更新上游时重新生成三份同路径历史表与推荐目标文件，复查 `tff_countries.txt`、州表、枢纽与保护标签。

## AI 宣称收复

- Firefall 的“收复故土”外交战略同时面向实际宣称与主流文化故土，并优先处理实际宣称。
- 境外实际宣称使该战略压过 Tech & Res 的超级大国霸权战略；只有境外文化故土时仅提高普通出现权重。
- `return_state` 获得强软偏好；`conquer_state` 仍可用于无宣称文化故土和其他高价值目标。
- 只有其他非分权政权占有本国宣称或主流文化故土才满足战略资格。无正当理由时，认可政权间的默认进攻倾向乘以 0.35。战略自身基础进攻欲为 0.30，对宣称或故土持有者另加 2，接壤加 1.5，目标级别不高于本国再加 0.75。
- 普通征服沿用 1.15 州估值，在附庸修正前按人口设上下限。20 万至 150 万人口州约 8–12 恶名，主流文化故土减半。归还宣称为 2–5，500 万人口的非故土枢纽约 13–15。
- 不修改全局战略刷新 define，也不使用周期 on_action 强制切换战略。

## AI 经济发展

- 资源与工业战略采用统一的识字率系数（0.75–1.25），基础权重分别为30和40；强势实业家只给工业战略额外10%权重。移除这两个战略原有的国家、地区、年代偏好，保留上游法律准入。
- 资源战略的资源建筑权重提高10%；工业战略的制造业权重提高20%，配套资源建筑权重提高10%。保留上游商品、补贴和盈利评分。
- 建造目标沿用原版收入、人口、法律与外交支出公式，将投资池周收入扣除额从7500降到2500，移除国家等级及历史日志专属加成；投资池积压的建造支出系数从0.75提高到0.85。在支出与法律修正之后按开局类型加入 20、40、80 点免费建造，按百年期限逐年衰减。原生债务停建与恢复门槛继续生效。
- PM评估时考虑切换的概率从0.1提高到0.2；更高产出候选的惯性系数从0.95提高到1.0，等量或较低产出候选从0.75提高到0.8。后者包含部分自动化方式，也包含降级；盈利、就业和投入品惩罚仍由原生评分决定，不保证采用最新方式。
- 补齐上游调用但约定加载栈缺失的 `kai_has_high_supply`，无需额外安装 Kuromi AI。

### 机构升级

机构支出占周 GDP 的基础上限为 4%，每项机构再加 1%。行政力目标与过量阈值为 1.35、1.50，现有投资对机构评分的除数系数为 0.75。学校与医疗基础分各为 70。有殖民法且存在活跃 FFCS 项目或接壤可匹配的分权故土时，殖民机构由 10 分升至 210 分。

当前 setting-adapter 的 `common/ai_strategies/zzzzzz_ffpa_survivor_compact.txt` 在最后重写整个机构表。接缝改动为删除该文件末尾的默认战略注入，保留前两个外交战略注入。Firefall 与本包的完整机构表都包含 `institution_environmental_policy = { value = 10 }`。同步后给 AI 检查命令追加 `--require-final-institutions`，可验证最终生效值。当前检查会显式报告已知冲突。

### 小国的开局投资

2050～2054 年，有城邦、州政权或幸存国开局修正、拥有 1～2 个州的 AI 可在候选州为首级项目加 250 分。要求州失业率至少 5% 或全国农民占比至少 20%，本州产品价格高于基价 15%，且实际消费减产出达到下表缺口。缺口是一级基础产量的四分之一。首都设施供货或进口让价格、缺口回落到门槛以下时，或本州同类建筑已建成、已入队时，下一次评估会撤回加分。

| 候选建筑 | 州内每周净缺口 | 选址和投入 |
|---|---:|---|
| 伐木营地、工具作坊 | 分别为 7.5 木材、7.5 工具 | 伐木需要林地。粗制工具每级满员消耗 30 木材 |
| 渔场 | 6.25 鱼 | 州内有可开发渔业资源 |
| 黑麦、小麦、玉米、小米农场 | 5 谷物 | 有可用耕地且本州适种。五种粮食农场共用本州的首级机会 |
| 水稻农场 | 8.75 谷物 | 一级满员有 10,000 个岗位，基础产量比其他粮食农场高 |
| 棉花种植园 | 11.25 布料 | 有可用耕地且本州适种 |
| 纺织厂、家具厂 | 分别为 11.25 衣服、11.25 家具 | 每级满员制衣用 40 布料，家具用 30 木材和 10 布料 |

加工原料要求州价至多高于基价 15%，并有本地产量或接通的市场卖单。本国同类工厂已采用其他配方、奢侈品或自动化方式时，新州的首级加工厂交回原生评估。建筑合法性、招聘估算和预期利润继续参与选址。以满员手工生产、当前基价且无吞吐修正估算，伐木与粗制工具每周产出减投入分别为 605 和 615，含配套数据产出；两者半员时分别为 302.5 和 307.5。新增就业、实际成交价格和被替代的生计产出决定国家净收益。

**公私投资和排队。** 本地 1.15.3 的政府建设和私人投资入口分别是 `SetPotentialBuildingPriorities` 和 `SetPotentialPrivateInvestmentPriorities`。二者都通过 `ExecuteBuildingPriorityJob` 更新候选州与优先级。生产建筑评分 `CalcProductionBuildingImportanceForCountry` 会调用 `CBuildingType::CalcAIValue(CState)`。首级检查 `level_after_queued_constructions` 读取已建等级，并按州、建筑类型汇总队列。投资池准入、成本和利润权重仍会影响私人选厂。例如计划经济禁用投资池的城邦，应单列观察公营建设。按模组顺序运行 `python3 scripts/check_opening_investment.py --game-root GAME --techres-root TECHRES --firefall-root FIREFALL --compat-root COMPAT` 可离线复核脚本分支、缺口边界和配方估算。

**GDP 验收。** 固定比较两组开局都存在的城邦，在同国、同规则、同一统计日比较有无首级加分的 A/B 存档。各取开局与第 1、3、5、10 年的 GDP 和人口，以 GDP 除以同期人口计算人均值。第 5 年两项增长率的同国配对差中位数均须达到 +5 个百分点，开局最穷四分之一的人均结果为正，至少三对独立开局中的两对同向。第 10 年两项优势仍须为正，并伴随非生计就业或固定基价增加值增长。前五个完工项目记录出资方和投产 26 周后的用工、产量。零基期无法计算增长率，单列报告绝对变化和数量。另列吞并、换地和债务停建样本。

不新增周期扫描、强制战略、PM接管或持久变量。旧档随下一次原生策略重评及建筑评估生效；Auto-Apply 模块随后可能影响最终 PM，需实机观察。此调整缩小决策规则差距，不消除人口、资源、技术或财政带来的实际发展差异。

## 殖民塑形

- AI 优先首都区域、正在发展的殖民地和已有本国或附属国存在的区域。
- 相邻区域不获得额外倍率，但不会受到无落脚点远洋区域的 3% 惩罚。
- 殖民地内部扩张强烈偏好相邻省份，并降低非相邻扩张与随机选点。
- 殖民事务制度每级殖民增长从原版 0.1 调整为 0.2。

殖民 define 同时影响 AI 和玩家。本 Mod 不改变同时发展的殖民地数量上限。

## 通用平衡

- 2050 年新开局时，有领土的松散政权获得「战后生育潮」，出生率 +50%。其他有领土的国家获得「战后人口恢复」，出生率、文化同化速度和宗教皈依速度各 +50%。两项修正均在 50 年内线性衰减，至 2100 年归零。已有存档不会补发「战后生育潮」。
- 非松散政权在开局时还获得「战后重建」，建造效率 +50%，建造商品花费 −50%，两项效果在 10 年内线性衰减至零。
- 动态镜像完整的未修正创新力上限，使最终创新力上限保持为两倍。
- 永久提高 100% 科技扩散速度。
- 贸易中心每个充分就业等级提供 100 贸易容量。
- 各档贸易数量生产方式的商船投入为上游基础值的五倍，并覆盖 Tech & Res 的 Ultra 档。
- 保留项目原有的七个制度顶层定义，其中殖民事务具有上述实际数值调整。

## 复核开局与 AI

- 若同一省份在两个州出现，先核对最终州表和开局归属。当前 `xC02050` 在南喀麦隆，由 `N53` 持有。原始 Firefall 的重复声明和兼容包已消解的单一声明都要得到相同结果。使用新局验证领土和港口，旧档保留其已有归属。
- 若 AI 的商品偏好缺失，检查最终的整张 `goods_stances` 表及启用条件。以 `space_assets` 为例，工业扩张中的超级大国和满足出口条件的普通国家应走不同分支。再检查其他商品的立场仍然存在。
- 验证目标国家时区分候选是否存在、目标是否可达及是否获得分数。历史日志中 `uw_homeland_strategies.txt` 的缺失目标仍需独立复测，不能用征服可达性检查替代。

## 存档兼容

拆分没有改变任何游戏规则、事件、modifier、scripted effect 或持久变量 ID。旧存档若要维持拆分前的完整功能，需要同时启用本 Mod 与 `FFPA — Firefall Flavor Pack`。

`ffpa_innovation_cap_mirror_value` 是持久存档接口。创新上限刷新会读取旧镜像值、移除旧 modifier、计算新镜像并重新添加动态 modifier；不得改成无状态的简单 remove/add。

历史地图、人口、开局建筑与新标签仅用于新战役。AI 宣称收复不新增持久变量。新游戏在初始外交战略选择时使用新权重；旧存档在下一次原生外交战略重抽后生效。

## 覆盖风险

以下对象针对最终加载数据库工作，更新原版或上游 Mod 后需要重新比较：

- `REPLACE:uw_infamy_cost`
- `REPLACE:uw_estimated_union_war_infamy`
- `REPLACE:uw_start_union_war`
- `INJECT:ai_strategy_default`
- 同路径覆盖 `uw_homeland_strategies.txt`，按校验器列出的字段与上游比较
- 非分权国家的宣称与故土触发器
- 资源/工业战略的 `weight`、`building_group_weights` 与默认战略的 `wanted_construction_output`
- `kai_has_high_supply` 与九项 `NAI` 经济、机构与 PM define
- `NDiplomacy`
- 七个 `institution_*` 顶层定义
- 七个贸易中心 PM 注入

文件名前缀只提供加载顺序，不代表冲突已经解决。
# 2050-firefall-core-balance
