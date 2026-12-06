# 2050 Firefall — Core Balance Adapter

面向 Victoria 3 1.15、`2050: The Fire Falls` 与 `[1.15] Tech & Res` 的个人核心平衡适配。该 Mod 从旧版 `2050 Firefall — Personal Preferences Adapter`（现 `FFPA — Firefall Flavor Pack`）中独立拆出，只拥有统一战争、AI 宣称收复、AI 经济发展、殖民塑形和通用平衡五组功能。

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

## 统一战争 10% 恶名

- 为 Firefall 的 `uw_infamy_cost` 增加 10% 规则选项。
- 新增 `dp_union_war_tenth` 与 `ffpa_union_war_annex_country_tenth`。
- 把 10% 分支接入 Firefall 的 AI 恶名估值和四种统一战争开战流程。
- 不修改 Firefall 原有的 0%、25%、50% 与 100% 分支。
- 10% 分支从基础兼容包读取原有的总人口倍率上限 50。征服与归还州的恶名计算继续使用原有公式和折扣。

## AI 宣称收复

- Firefall 的“收复故土”外交战略同时面向实际宣称与主流文化故土，并优先处理实际宣称。
- 境外实际宣称使该战略压过 Tech & Res 的超级大国霸权战略；只有境外文化故土时仅提高普通出现权重。
- `return_state` 获得强软偏好；`conquer_state` 仍可用于无宣称文化故土和其他高价值目标。
- 分权国家持有的宣称州不触发实际宣称战略加成。
- 不修改全局战略刷新 define，也不使用周期 on_action 强制切换战略。

## AI 经济发展

- 资源与工业战略采用统一的识字率系数（0.75–1.25），基础权重分别为30和40；强势实业家只给工业战略额外10%权重。移除这两个战略原有的国家、地区、年代偏好，保留上游法律准入。
- 资源战略的资源建筑权重提高10%；工业战略的制造业权重提高20%，配套资源建筑权重提高10%。保留上游商品、补贴和盈利评分。
- 建造目标沿用原版收入、人口、法律与外交支出公式，将投资池周收入扣除额从7500降到2500，移除国家等级及历史日志专属加成；投资池积压的建造支出系数从0.75提高到0.85。原生债务停建与恢复门槛不变。
- PM评估时考虑切换的概率从0.1提高到0.2；更高产出候选的惯性系数从0.95提高到1.0，等量或较低产出候选从0.75提高到0.8。后者包含部分自动化方式，也包含降级；盈利、就业和投入品惩罚仍由原生评分决定，不保证采用最新方式。
- 补齐上游调用但约定加载栈缺失的 `kai_has_high_supply`，无需额外安装 Kuromi AI。
- 2050～2054 年，有城邦、州政权或幸存国开局修正、只拥有 1～2 个州的 AI，可以在候选州为首级伐木营地或工具作坊加 250 分。要求州失业率至少 5% 或全国农民占比至少 20%，本州产品价格高于基价 15%，并且消费超过产出至少一级基础产量的四分之一。已建成或排队的同类建筑退出加分。
- 伐木要求州内有林地。粗制工具要求木材有当地供应或接通的市场卖单，州价至多高于基价 15%。本国其他作坊已采用不同配方或自动化时，拟建作坊保留原生评分。

1.15.3 的政府建设和私人投资优先级都经过 `ExecuteBuildingPriorityJob`、生产建筑优先级计算和 `CBuildingType::CalcAIValue(CState)`。公私资金各有准入和后续权重。首级检查使用 `level_after_queued_constructions`，原生会汇总候选州、建筑类型对应的排队等级。按实际加载顺序运行 `python3 scripts/check_opening_investment.py --game-root GAME --techres-root TECHRES --firefall-root FIREFALL --compat-root COMPAT` 可离线复核脚本、原有评分分支和基础配方。

不新增周期扫描、强制战略、PM接管或持久变量。旧档随下一次原生策略重评及建筑评估生效；Auto-Apply 模块随后可能影响最终 PM，需实机观察。此调整缩小决策规则差距，不消除人口、资源、技术或财政带来的实际发展差异。

## 殖民塑形

- AI 优先首都区域、正在发展的殖民地和已有本国或附属国存在的区域。
- 相邻区域不获得额外倍率，但不会受到无落脚点远洋区域的 3% 惩罚。
- 殖民地内部扩张强烈偏好相邻省份，并降低非相邻扩张与随机选点。
- 殖民事务制度每级殖民增长从原版 0.1 调整为 0.2。

殖民 define 同时影响 AI 和玩家。本 Mod 不改变同时发展的殖民地数量上限。

## 通用平衡

- 所有国家在新游戏开始时获得持续 50 年、逐渐衰减的战后人口恢复。
- 开局各国同时获得「战后重建」：建造效率 +50%，建造商品花费 −50%，两项效果在 10 年内线性衰减至零。
- 动态镜像完整的未修正创新力上限，使最终创新力上限保持为两倍。
- 永久提高 100% 科技扩散速度。
- 贸易中心每个充分就业等级提供 100 贸易容量。
- 各档贸易数量生产方式的商船投入为上游基础值的五倍，并覆盖 Tech & Res 的 Ultra 档。
- 保留项目原有的七个制度顶层定义，其中殖民事务具有上述实际数值调整。

## 存档兼容

拆分没有改变任何游戏规则、事件、modifier、scripted effect 或持久变量 ID。旧存档若要维持拆分前的完整功能，需要同时启用本 Mod 与 `FFPA — Firefall Flavor Pack`。

`ffpa_innovation_cap_mirror_value` 是持久存档接口。创新上限刷新会读取旧镜像值、移除旧 modifier、计算新镜像并重新添加动态 modifier；不得改成无状态的简单 remove/add。

AI 宣称收复不新增持久变量。新游戏在初始外交战略选择时使用新权重；旧存档在下一次原生外交战略重抽后生效。

## 覆盖风险

以下对象针对最终加载数据库工作，更新原版或上游 Mod 后需要重新比较：

- `REPLACE:uw_infamy_cost`
- `REPLACE:uw_estimated_union_war_infamy`
- `REPLACE:uw_start_union_war`
- `INJECT:ai_strategy_default`
- `INJECT:ai_strategy_uw_reclaim_homelands` 的八个子表
- Firefall 的 `uw_has_unowned_primary_culture_homeland` 与 `uw_has_adjacent_unowned_primary_culture_homeland`
- 资源/工业战略的 `weight`、`building_group_weights` 与默认战略的 `wanted_construction_output`
- `kai_has_high_supply` 与四项 `NAI` 经济/PM define
- `NDiplomacy`
- 七个 `institution_*` 顶层定义
- 七个贸易中心 PM 注入

文件名前缀只提供加载顺序，不代表冲突已经解决。
# 2050-firefall-core-balance
