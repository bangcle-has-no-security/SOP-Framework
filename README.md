```
2026年2月28日，美以对伊朗开战首日，一枚美军战斧导弹摧毁了伊朗南部米纳布市的
Shajare Tayyiba 小学，造成至少168名儿童和14名教师死亡。

这所学校早在2016年就与相邻的IRGC海军基地用围栏隔开，拥有独立入口。2025年12月的
卫星图像清晰显示数十名儿童在校园里活动。但国防情报局（DIA）向中央司令部提供的
目标坐标已严重过时——仍将学校视为军事设施的一部分。

规则本来存在。五角大楼2022年建立的CHMR（平民伤害缓解与响应）项目拥有约200名
专职人员，负责维护禁击清单（标注学校、医院等）、实时民用环境测绘、打击前风险分析。
如果CHMR还在运转，他们会在战役前数月就开始测绘，那所2016年就已分离的学校会被
标注为民用设施。

但规则被拆除了。2025年初，约90%的CHMR任务被砍掉。中央司令部10人团队缩为1人。
前五角大楼目标分析师 Wes J. Bryant 说它"没有任务、没有授权、没有预算"。

这不是孤例。2021年《纽约时报》获取的数百份五角大楼机密评估记录揭示了系统性模式：
"深层缺陷的情报、仓促且常常不精确的目标定位、以及数以千计的平民死亡。"

规则以文件形式存在，就可以被束之高阁、被裁撤、被遗忘。
规则以机器验证的形式存在，就如同编译器的类型检查——无法被裁撤，无法被遗忘，
因为它根本不依赖人的注意力、预算或政治意愿。它是经典计算，不是概率。
```

> 来源：[CNN](https://edition.cnn.com/2026/03/06/middleeast/iran-minab-elementary-school-investigation-us-strike-intl) · [The Intercept](https://theintercept.com/2026/03/11/iran-school-missile-investigation/) · [ProPublica](https://www.propublica.org/article/trump-defense-department-iran-hegseth-civilian-casualties) · [NYT (2021)](https://www.nytimes.com/interactive/2021/12/18/us/airstrikes-pentagon-records-civilian-deaths.html)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.18972954.svg)](https://doi.org/10.5281/zenodo.18972954)

# SOP框架：AI Agent 的确定性治理

**从概率性合规到确定性执行。**

AI 编程 Agent（Claude Code、Cursor、Codex 等）依赖 prompt 规则和系统指令来约束行为。这些"软控制"存在系统性缺陷：规则会随上下文增长而衰减，在 compaction（上下文压缩）后消失，而且合规是概率性的——单步 90% 的遵守率，经过 10 步后仅剩 35%。

SOP Framework 用**机器验证的约束**取代基于 prompt 的规则。规则存放在结构化 JSON 文件（`sops.json`）中，而非 AI 的上下文窗口里。Validator（验证器）在执行前检查每个计划。Runtime Hook（运行时钩子）拦截不合规的操作。AI 保留完全的自主性——但每个操作都必须通过验证。

## 核心洞察

> **如果一条规则可以被机械化验证，它就不应该存在于 AI 的上下文中。**

效果：CLAUDE.md 从 84 行缩减到 38 行（-55%），合规率从约 65%（软控制）提升到 100%（硬控制）。

## 架构：三个层次

```
┌─────────────────────────────────────────────────────┐
│                  SOP Rules (26)                      │
│  requires_before, requires_after, ordered, self      │
│  "deploy-prod needs tests + staging + smoke first"   │
├─────────────────────────────────────────────────────┤
│                 Scope Graph (9)                       │
│  Hierarchical grouping with cascading rules          │
│  source-code, test-suite, deployment, ...            │
│  release-process = [source + tests + docs + deploy]  │
├─────────────────────────────────────────────────────┤
│                Vocabulary (47 keys)                   │
│  One key per atomic operation, no parameters          │
│  modify-source, run-tests, deploy-production, ...    │
└─────────────────────────────────────────────────────┘
```

- **SOP Rules（SOP 规则）**：26 条规则，定义前置/后置依赖、顺序约束和自检约束。例如"生产环境部署前必须先跑测试 + Staging 验证 + 冒烟测试"。
- **Scope Graph（作用域图）**：9 个作用域，层级分组并支持规则级联。例如 `release-process`（发布流程）= 源码 + 测试 + 文档 + 部署。
- **Vocabulary（词汇表）**：47 个键，每个原子操作一个键，无参数。例如 `modify-source`、`run-tests`、`deploy-production` 等。

## 快速开始

```bash
# 1. 验证 sops.json 完整性
python3 validate_plan.py --dry-run

# 2. 验证一个合规的计划
python3 validate_plan.py examples/pass/basic-source-modify.steps.json

# 3. 查看不合规的计划如何被拒绝
python3 validate_plan.py examples/reject/missing-tests.steps.json

# 4. 运行全部演示
bash demo/run_demo.sh
```

## Validator 检查内容

对于计划中的每一步：

1. **Vocabulary（词汇表）** — 操作键是否合法？
2. **Anti-bypass（反绕过）** — Agent 是否在属于特定 Scope（作用域）的目标上使用了通用键（如对 `src/**` 的文件使用 `modify-file` 而非 `source-code` 域的专用键）？若是，拒绝并建议使用专用键。
3. **SOP matching（SOP 匹配）** — 通过以下方式查找所有适用的 SOP：
   - Direct match（直接匹配）：键级别的 SOP
   - Scope Graph traversal（作用域图遍历）：Scope 级别的 SOP，可选 `scope_filter`
4. **Requirements（依赖检查）** — 对每条匹配的 SOP：
   - `requires_before`：操作 X 必须出现在当前步骤之前
   - `requires_after`：操作 Y 必须出现在当前步骤之后
   - `requires_before_ordered`：多个操作必须按严格顺序出现
   - `self_constraints`：当前步骤必须声明特定约束

## 功能特性

| 特性 | 说明 |
|------|------|
| **Scope cascading（作用域级联）** | 父作用域上的规则自动应用于所有子作用域 |
| **Anti-bypass（反绕过）** | `target_scope_map` 防止在有特定作用域的目标上使用通用键 |
| **Ordered dependencies（有序依赖）** | `requires_before_ordered` 强制执行严格的步骤顺序 |
| **Conflict detection（冲突检测）** | `--dry-run` 可检测矛盾规则（同时要求和禁止某操作） |
| **Lifecycle management（生命周期管理）** | 规则可设为 `active`（活跃）、`deprecated`（已弃用）或 `disabled`（已禁用） |
| **Break-glass repair（紧急修复）** | 当规则本身需要修复时，提供受控的自修复路径 |
| **100% coverage（全覆盖）** | 通用兜底键确保没有任何操作逃脱 SOP 管控 |

## 对比：使用 SOP 前后

| 指标 | 未使用 SOP | 使用 SOP |
|------|-----------|----------|
| CLAUDE.md 体积 | 84 行 | 38 行（-55%） |
| 规则执行力 | 概率性（约 65%） | 确定性（100%） |
| 上下文窗口消耗 | 约 2000 tokens | 约 800 tokens（-60%） |
| 添加新规则 | 编辑文本，期望 AI 能读到 | 添加 JSON 条目，机器强制执行 |
| 扩展到 100+ 规则 | 上下文窗口溢出 | JSON 文件增长，上下文不变 |
| 多 Agent 一致性 | 各 Agent 可能理解不一 | 所有 Agent 统一验证 |

## 文件结构

```
sop-framework/
├── sops.json              # 三层 SOP 定义
├── validate_plan.py       # 静态计划验证器（CLI + 库）
├── gate.py                # 运行时 PreToolUse Hook
├── examples/
│   ├── pass/              # 8 个合规计划示例
│   ├── reject/            # 6 个不合规计划示例
│   └── conflict/          # 2 个规则冲突示例
├── demo/
│   └── run_demo.sh        # 交互式演示脚本
├── tests/
│   └── test_validator.py  # 自动化测试（pytest）
├── comparison/
│   ├── without_sop/       # 所有规则内联的 CLAUDE.md（84 行）
│   └── with_sop/          # 使用 SOP 系统的 CLAUDE.md（38 行）
└── paper/                 # 学术论文（LaTeX）
```

## 为什么选择"膨胀词汇表"而非参数化？

我们曾尝试过参数化键（如 `modify(target=src/main.py, type=function)`），最终被否决：参数组合会爆炸式增长，而且 Validator 必须理解参数语义。使用膨胀词汇表（每个操作一个键），Validator 只做纯集合匹配——正确性显而易见，扩展性极强。

| 方案 | 词汇表大小 | Validator 复杂度 |
|------|-----------|-----------------|
| Parameterized（参数化） | 19 个键 | 高（需解析参数） |
| Inflated（膨胀词汇表，当前方案） | 47 个键 | 极低（精确匹配） |

更多的键，更简单的验证器，更容易维护。

## 多 Agent 治理

当多个 AI Agent 在同一项目中协作时：
- 所有 Agent 共享同一个 `sops.json`
- 每个 Agent 的计划独立验证
- 团队级别的一致性由共享规则集保证
- 没有任何 Agent 可以绕过其他 Agent 必须遵守的规则

## 许可证

代码：[GPL v2](LICENSE)
论文：[CC BY 4.0](paper/LICENSE)
