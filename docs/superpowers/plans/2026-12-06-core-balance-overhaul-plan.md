# 2050 Firefall — Core Balance Adapter 全面大翻修计划

- 日期：2026-12-06
- 适用仓库：`2050-firefall-core-balance`（`com.wyb.2050-firefall-core-balance`）
- 对标范式：`2050-firefall-myflavor` 的统一风格总纲（`docs/agent-style-guide.md`）与自制美术规范（`2026-12-03` + `12-04` 返工增补）
- 配套美术规格书：[docs/superpowers/specs/2026-12-06-core-balance-art-spec.md](../specs/2026-12-06-core-balance-art-spec.md)
- 工程红线：**不修改任何平衡数值、衰减时长、AI 策略权重、战争目标恶名系数或开局历史分布**；保留仓库内已有未跟踪的调研文档不触碰。

---

## 1. 现状诊断与核心偏差

本仓库共 15 个双语本地化键（`ffpa_core_balance_l_*.yml`），无自定义日志或事件，核心面向玩家的文本与视觉对象包括 4 个全局静态修正、1 个 AI 策略描述、统一战争与领土恶名规则文案：

1. **文风偏差**：
   - 4 个核心时代修正（`ffpa_postwar_population_recovery`、`ffpa_postwar_reconstruction`、`ffpa_double_innovation_cap`、`ffpa_double_technology_spread`）的 `_desc` 均为纯机械数值复述（例如：“战后重建初期，建造效率提高50%，建造商品花费降低50%。两项效果在十年内线性衰减至零。”、“最大创新力投入提高至未应用此修正时的两倍。”）。
   - 对照 `agent-style-guide.md` §2.2：**修正 `_desc` 应为 45–100 字，告别单句功能复述，交代制度成因、社会动因或时代印记（可用 `#lore` 厚重史笔，具体百分比已由引擎原生修正条目展示，仅保留引擎未直接体现的衰减周期提示即可）**。
   - `ai_strategy_uw_reclaim_homelands_desc` 与统一战争恶名规则（`setting_uw_infamy_tenth_desc` 等）应统一用语与原版深色高亮标签（`#V` / `#O` / `#lore`），确保中英双语自然精准且不丢失精确百分比说明。
2. **表现层与可见条件核查**：
   - 检查 `common/diplomatic_plays/ffpa_union_war_plays.txt`、`common/war_goal_types/` 与 `common/game_rules/ffpa_union_war_rules.txt`，确认零玩家可见裸变量与零跨 Mod 反向依赖。
3. **美术资产缺口**：
   - 4 个核心修正目前借用原版通用图标（`modifier_flag_positive.dds`、`modifier_gear_positive.dds`、`modifier_lightbulb_positive.dds`），缺乏核战后复兴时代的辨识度。按精准高价值档配齐 3 个专属 B 类修正图标（前缀 `ffcb_`）。

---

## 2. 分层改造方案

### 2.1 双语语言重写（Gemini 执行）

| 键组 | 改造要点 |
|---|---|
| `ffpa_postwar_population_recovery_desc` | 55–85 字历史政治笔法：描绘核浩劫与漫长动荡结束后，流离失所的社区重新定居、战后生育潮与语言宗教融合的客观时代进程，尾注简洁点明加成将在五十年间随社会常态化逐步消退（不重复引擎已列出的三项百分比）。 |
| `ffpa_postwar_reconstruction_desc` | 55–85 字历史政治笔法：描绘废墟清理、旧工业管线抢修与战后首批基建动员，以低成本统筹物资重起城镇骨架，尾注点明这项初期红利在十年内逐步递减归零。 |
| `ffpa_double_innovation_cap_desc` | 50–80 字历史政治笔法：交代战前科技档案、残存实验室与新一代工程师如何将国家研发动员推至常规极限的两倍，体现断代后“重拾旧世界知识”的加速窗口。 |
| `ffpa_double_technology_spread_desc` | 50–80 字历史政治笔法：交代无线电中继、跨境工匠流动与幸存文献抄录如何加速技术规范在各继承政权间的扩散传播。 |
| `ai_strategy_uw_reclaim_homelands_desc` & 恶名规则/标尺（6 键） | 保持精准清晰的规则表达与概念链接（`[concept_primary_culture|e]`、`[concept_homeland|e]`、`[concept_diplomatic_play|e]`），统一深色高亮与双语质感。 |

### 2.2 美术资产接入映射（共 3 件，详见配套 Art Spec）

- 源文件落盘目录：`Victoria 3/mod/ffpa-art-src/2050-firefall-core-balance/icons/`
- 成品 `.dds` 路径（本仓库 `gfx/` 下独立命名空间 `ffcb_`）：

| 资产 ID | 类别 | 游戏内 `.dds` 路径 | 接入目标（`common/static_modifiers/ffpa_modifiers.txt`） |
|---|---|---|---|
| `ffcb_icon_population_recovery` | B 图标 | `gfx/interface/icons/ffcb_icons/ffcb_icon_population_recovery.dds` | `ffpa_postwar_population_recovery` |
| `ffcb_icon_postwar_reconstruction` | B 图标 | `gfx/interface/icons/ffcb_icons/ffcb_icon_postwar_reconstruction.dds` | `ffpa_postwar_reconstruction` |
| `ffcb_icon_knowledge_surge` | B 图标 | `gfx/interface/icons/ffcb_icons/ffcb_icon_knowledge_surge.dds` | `ffpa_double_innovation_cap`、`ffpa_double_technology_spread` |

---

## 3. 执行步骤与验证清单

1. **阶段 A（与 GPT Image 生图并行）**：
   - 重写 `localization/simp_chinese/ffpa_core_balance_l_simp_chinese.yml` 与 `localization/english/ffpa_core_balance_l_english.yml`（保持 UTF-8 BOM、键值与动态 token 100% 对齐）；
   - 运行仓库既有静态检查脚本（`scripts/check_ai_development.py`、`scripts/validate_state_wargoal_infamy.py`）与双语校验 + `git diff --check`。
2. **阶段 B（GPT Image 交付 PNG 后）**：
   - 质检 `ffpa-art-src/2050-firefall-core-balance/icons/` 下 3 张 PNG（600×600 RGBA、实心覆盖率 25%–40%、主体 alpha 255、暖黄铜一致、24 px 可辨、无文字）；
   - 转换为 `150×150` BGRA32 `.dds` 写入 `gfx/interface/icons/ffcb_icons/` 并更新 `common/static_modifiers/ffpa_modifiers.txt`；
   - 复跑静态验证并记录待实机视觉验收项（国家面板与州面板修正图标在 24–35 px 下的辨识度与正负观感）。
