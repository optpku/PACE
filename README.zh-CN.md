# PACE

**Research Proving Agent for Adaptive Conjecture Exploration**

**面向开放猜想的自适应研究与证明 agent**

[English](README.md) · [简体中文](README.zh-CN.md)

[论文（arXiv）](https://arxiv.org/abs/2610.33690) · [标志性成果](#标志性成果) · [快速开始](#快速开始) · [安装说明](docs/installation.md) · [使用手册](docs/user-guide.md) · [结果总览](docs/results/README.md)

PACE 是面向**开放数学猜想**的自然语言研究 agent。它同步推进候选命题与证明：提出精确问题、检验关键论证、寻找反例，并将局部发现组织为完整证明。研究可以跨多轮任务持续进行，已有结论连同其成立条件被保留，尚未解决的步骤成为下一轮的研究目标。

**在线试用：** 你可以在 [Reaslab](https://reaslab.io/) 中试用 PACE。

## 面向开放猜想的研究

开放猜想研究需要同时回答：**什么结论能够成立，以及如何证明它。** PACE 研究候选命题、数学构造、上下界与反例，尤其面向应用数学和优化，也支持陈述已确定的直接证明任务。

- **让猜想与证明共同推进。** 根据新论证、失败尝试和反例，调整下一步研究目标。
- **让结论携带成立条件。** 保留已确立的结果，以及支撑它们的假设和证据。
- **持续推进一条研究路线。** 跨轮次积累发现与未解决问题，并针对原始目标进行独立审查。

各环节如何衔接，见下文[研究流程](#研究流程)。

## 标志性成果

以下两项成果分别展示 PACE 对经典收敛阶问题和近期优化动力学开放问题的研究。另两项复杂度结果汇总在表格中，可通过链接阅读完整案例。

### 1. BFGS：延续四十余年的收敛阶问题

**开放问题。** 这一问题源于 Powell 在 1983/1984 年对精确线搜索变尺度法的研究。[Yuan（1984）](https://lsec.cc.ac.cn/pub/yyx/papers/1984IMAJNA-4-233-239.pdf)在 $C^2$ 凸函数类中证明 Q 阶下确界为 1，构造了一族收敛阶趋近于 1 的例子。一个无限光滑、强凸目标函数和一条固定轨迹，能否真正达到这一边界？

**PACE 解决了什么。** 对每个固定维数 $n\ge2$，PACE 构造一个全局 $C^\infty$、全局强凸目标函数，以及一条收敛到其唯一极小点的非终止精确线搜索 BFGS 轨迹，使得

> **最小 Q 阶 $\rho_n=1$，且由一个固定目标函数和一条固定轨迹达到。**

**研究意义。** 关键推进是从“一族例子趋近边界”到“一个光滑强凸实例达到边界”。该轨迹 Q 超线性收敛，却不满足任何固定 $p>1$ 的最终相邻误差幂次界。这回答了光滑强凸情形下的边界可达性问题，推进了源自四十余年前的收敛阶研究。

[案例详情（Markdown）](docs/results/bfgs-q-order.md) · [论文与历史背景](https://arxiv.org/abs/2609.00596)

---

### 2. Heavy-Ball：回答 2025 年提出的动力学开放问题

**开放问题。** Goujaud、Taylor 与 Dieuleveut 在 [*Two Riddles in Heavy-Ball Dynamics*（2025）第 3 节](https://arxiv.org/html/2502.19916v1#S3)提出：当 Heavy-Ball 参数既没有指定的两点线性／二次 Lyapunov 证书，也没有非恒定周期轨道时，算法会怎样演化？它是否仍能全局收敛？

**PACE 解决了什么。** 令 $q=\mu/L$、$a=L\gamma$、$b=\beta$，PACE 给出明确参数点

$$
(q,a,b)=\left(\frac1{100},\frac{113}{50},\frac35\right),
$$

并证明在该点，指定证书与任何非恒定有限周期轨道均不存在。进一步，PACE 证明**以该点为中心、三个坐标半径均为 $10^{-5}$ 的闭盒内，算法全局线性收敛**，适用于任意相应强凸光滑目标、任意有限维数和任意初始点对。

**研究意义。** 这以明确的全局收敛区域回答了第二个动力学问题，将指定证书族的适用范围与 Heavy-Ball 实际的收敛行为区分开来。保证覆盖一个参数邻域及相应的整个函数类。

[案例详情（Markdown）](docs/results/heavy-ball-dynamics.md) · [原开放问题](https://arxiv.org/html/2502.19916v1#S3)

### 其他成果

| 研究问题 | 结论与意义 | Markdown |
|---|---|---|
| 固定路径网络上的随机优化 | 对固定惰性路径上的本地线性张成方法，建立同时包含统计估计项与网络传播项的下界，与上界的主多项式依赖匹配；即使最优点处局部异质性为零，两项代价仍然存在。 | [案例详情](docs/results/path-network-lower-bound.md) |
| 加性噪声下的随机双层优化 | 在指定的状态无关加性噪声、同样本查询且逐返回计费的 oracle 模型下，确定最优精度指数为 **2**，上下界仅相差一个对数因子。 | [案例详情](docs/results/bilevel-additive-noise.md) |

[查看四项问题的完整题面、结论与参考文献](docs/results/README.md)。

## 研究流程

[![PACE 研究流程](docs/assets/pace-overview.zh-CN.png)](docs/assets/pace-overview.zh-CN.png)

省略 `--mode` 时，首次目标定位会判断模式：只有适合直接证明的问题选择 `proof`；需要机制探索或判断不确定时选择 `research`，也可显式指定其中一种模式。research 采用下述研究流程；proof 在一次初始 Survey 后，围绕同一证明进行最多 5 轮写作、修订与核验，通过即结束。

1. **规划与调研。** Director 选择目标，Planner 制定数学路线。首次 Survey 集中覆盖题目中已经明确的文献需求。后续可补查关键原文。在 standard 研究模式下，若推导中出现新缺口，也可定向查找可能改变证明路线的相关方法。Survey 可通过单独提供的客户端与 Skill 选配 [ReasAtlas](https://atlas.reaslab.io)，详见[检索配置](docs/configuration.md#reasatlas-source-retrieval)。
2. **细化猜想与支撑论证。** RCI（Refined Conjecture Investigation）同时发展候选命题和用于推出结论的中间命题，检查这些中间命题的依据、是否存在循环论证，以及是否覆盖完整结论。通过证明尝试和反例搜索，RCI 区分论证尚待补全与命题本身为假，据此在原始请求范围内修补、修订或拆分问题。
3. **构造与核验证明。** Prover 组织适用论证，Auditor 与 Kernel 针对原始目标分别审查候选证明，采用基于模型的自然语言核验。在 standard 研究模式下，稿件通过后保存核验结果；预算允许时，Director 根据 Reporter 标出的原稿位置和剩余问题，决定继续研究或结束本 turn。
4. **保留证据，组织后续任务。** 每轮研究或一组并行任务完成后，Director 工作流更新记忆，将新增成果和拟引用的论证送交独立核验，再选择下一项任务。带版本的记忆分别记录结果本身及其用途，保留假设、适用范围、来源、依赖和审查记录。候选或条件变化后，重新审查受影响的证据，已确立结果仍按原条件保留。复用前须检查这些条件，并建立旧结论通向新用途的论证。缺失步骤和失败路线指导下一步选题；任务上下文区分已核验前提、探索材料与未解决的证明义务。
5. **汇报与继续研究。** 新增已核验成果及时更新进展；研究结束后，可显式请求研究报告提纲与报告，或独立的论文提纲和 LaTeX/PDF 论文。Web 应用负责用户通知、阅读简介和下载入口。[resume](docs/user-guide.md#resume-an-interrupted-turn) 复用已完成工作、继续未完成环节；[continue](docs/user-guide.md#continue-with-a-new-question) 沿用已有发现开启新一轮研究。

## 快速开始

finding 编号表示一项持续完善的数学结果。核验完整稿件后，核验器明确决定新增、
更新指定编号或不发布；辅助计算、基准复证和已有成果汇编可以保存而不增加编号。
更新替换当前阅读文件，每次送审原稿及核验记录仍保留在固定的 work 路径中，
历史证明绑定对应的原始版本。`results/findings/README.md` 按主题组织成果，
`catalog.md` 列出当前条目，`archive.md` 保留各次核验原稿的入口。
发布不会覆盖主题总览，也不会改变原题验收结论。

### 1. 安装 PACE

需要 **Python 3.11+**，以及能访问所选模型的 **Codex CLI** 或 [Responses API](docs/configuration.md#responses-api)。安装时会自动安装用于读取 PDF 文献的 `pypdf`。使用 Codex 时需单独安装 Codex CLI。构建论文 PDF 还需要 `latexmk` 和支持 XeLaTeX 的 TeX 发行版。详见 [PDF 工具安装](docs/installation.md#paper-pdf-tools)。

以下命令使用 Bash。当前在 macOS/Linux 上运行，Windows 用户请使用 WSL，详见[环境要求](docs/installation.md#requirements)。

获取 `main` 分支并安装。确认 `python3` 的版本为 3.11 或以上；若版本过低，请先换用已安装的受支持解释器，再创建环境。

```bash
git clone https://github.com/optpku/PACE.git
cd PACE
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
pace --help
```

若已下载该分支，从包含 `pyproject.toml` 的源码目录开始执行安装命令。安装过程可能下载 Python 构建工具。`pace --help` 检查命令入口，不调用模型。使用 uv 锁定依赖的安装方式见[安装说明](docs/installation.md)。

### 2. 配置 Codex

若尚未安装 Codex，请参考[官方安装指南](https://developers.openai.com/codex/cli)。已安装 npm 时可以执行：

```bash
npm install -g @openai/codex
```

然后在同一个终端检查：

```bash
codex --version
codex login status
```

需要登录时执行 `codex login`。自定义服务与可执行文件设置见[配置说明](docs/configuration.md)。

PACE 复用登录凭据，并将角色调用与个人 Codex 记忆、插件、hooks 和目录指令隔离。默认允许 Survey 按需检索（`--web-search-mode on`），其余角色显式关闭检索工具；可用 `off` 同时关闭 Survey 检索。请使用支持 `codex exec --ignore-user-config` 的较新版本；`pace doctor` 会在调用模型前检查兼容性。

PACE 使用 `--dangerously-bypass-approvals-and-sandbox` 调用 Codex 执行无人值守任务。请在你愿意授予 agent 文件和命令访问权限的环境中运行，具体说明见[运行要求](docs/installation.md#requirements)。

### 3. 为按需论文写作准备 PDF 工具

显式请求论文时，需安装 `latexmk`、支持 XeLaTeX 的 TeX 发行版和 Poppler，详见 [PDF 工具安装说明](docs/installation.md#paper-pdf-tools)。下方 proof 模式示例可跳过这一步。

### 4. 检查运行环境

在同一个终端、保持 PACE 环境激活的情况下执行：

```bash
pace doctor
```

这会检查 Python、POSIX 工具和 Codex 兼容性，不调用模型。需要论文交付时，再执行 `pace doctor --pdf` 检查 PDF 工具链并编译一个小型本地文档，可能需要几分钟。两种检查均不验证模型访问权限；下方示例会实际调用模型。

### 5. 运行自带示例

开始研究问题前，可以先运行简单的[奇偶性示例](examples/quickstart/EVEN_SQUARE.md)：

```bash
pace run \
  --problem examples/quickstart/EVEN_SQUARE.md \
  --problem-id even-square --output outputs \
  --mode proof \
  --model gpt-6.1-sol --reasoning-effort high \
  --web-search-mode on
```

这条命令会调用模型，请使用账号支持的模型与推理强度。示例使用 proof 模式：起证前做一次 Survey（按需检索），再直接证明与独立核验，不调用 Director 或 RCI，默认不生成长报告和论文。运行状态和核验引用见 `outputs/even-square/work/turn001/final_report.json`。`--max-proof-states` 限制证明状态数，不限制总调用次数、总时长或费用，详见[预算配置](docs/configuration.md)。

## 研究你的猜想

将自含问题保存为 UTF-8 Markdown 文件 `conjecture.md`，写明研究目标、假设、允许的结果及已有起点。使用账号支持的模型与推理强度启动研究：

```bash
pace run --problem conjecture.md --problem-id my-conjecture --output outputs \
  --mode research \
  --model gpt-6.1-sol --reasoning-effort high --web-search-mode on
```

列出研究主题，并打开 `outputs/my-conjecture/work/` 下当前 turn 的 `final_report.json` 阅读结果：

```bash
pace problems --output outputs
```

[报告与论文写作](docs/user-guide.md#write-a-report-or-paper)、[批量执行](docs/user-guide.md#run-a-batch)及[结果汇总](docs/user-guide.md#summarize-recorded-results)见用户手册；模型、检索、预算、自定义服务和论文样式见[配置说明](docs/configuration.md)。

## 阅读研究输出

新研究任务固定分派时采用的材料和路线版本。Planner 完成后由父流程提交路线；普通任务完成不要求重新规划。尝试记录保留上级目标、具体障碍和重新尝试的条件。已有成果能否用于某项待证要求，通过独立的应用核验判断，不以是否发布新成果编号为前提。每次 Research、Prover 或 RCI 交付后都会保存 `progress.md` 和 `research_delta.json`。在 standard 研究流程中，Research 交付一份原稿即可登记。工作单指定了用途和前提，且能对应到唯一原稿时，程序直接将该用途送独立核验。对应关系不清楚时再由 Reporter 整理。完整候选直接进入 Auditor 和 Kernel。恢复时复用已保存的原稿与总结。Planner 仍负责 `route_relations.json`。详见[研究记忆](docs/user-guide.md#research-memory-and-task-context)。

PACE 保存数学原稿、断点与运行记录，外部 Web 应用负责研究简报、活动展示和下载包。

同一固定原稿对当前目标的多项应用合并核验，分别记录各义务的结论，并只作一次成果发布判断。在 standard 研究流程中，中间原稿留供下一项任务引用。当路线选择取决于该结论、后续证明需要经过独立核验的前提，或用户明确要求核验时，Reporter 才提请独立审查。对一份已核验成果的局部加强，核验器独立审查改动、新结论与基稿的衔接以及所需假设。Prover 的完整候选是唯一原稿，Reporter 不引用其重复副本。整体验收通过后，直接按 Kernel 的决定交付；未独立核验的可选路线节点保留原状态，不再阻塞交付，也不因整题通过而自动获批。

| 输出 | 内容 |
|---|---|
| `work/turn001/final_report.json` | 本 turn 的状态、终止原因和核验入口。 |
| `results/findings/` | 当前成果、原稿和核验目录。 |
| `memory/research_index.json` | 义务、应用、尝试与调用成本的可重建索引。 |
| `work/turn001/roundN/assignment/context.json` | 此任务固定的必读材料与按需档案。 |
| `work/turn001/roundN/progress.md`、`research_delta.json` | 本次原稿对应的短进展和结构化变化。 |
| `results/research_report.md` | 用户显式请求的研究报告。 |
| `results/paper/main.tex`、`main.pdf` | 用户显式请求的论文源稿与 PDF。 |

`resume` 接续未完成环节；`continue` 才开启下一 turn。研究结束不会自动写长报告，也不会自动开启下一 turn。

## 源码组织

生产入口为 `pace.cli → pace.pipeline.ProofPipeline.run`。`src/pipeline.py` 实际管理新建、继续和恢复 turn，并组装执行需要的服务。

- `src/orchestrator/` 管理问题级累计记忆、成果发布及版本、历史交接，以及研究报告和论文流程。每个 round 提交后即可更新共享记录；提交中断时复用已完成的作者与核验结果。
- `src/agents/director/` 管理单个 turn 的初始化、Orientation、研究调度、任务执行、预算、并行、独立核验协调和检查点。Director 模型决定任务，harness 执行决定，独立验证器保留数学裁决权。
- 普通角色在 `src/agents/<角色>.py` 中选择并组合自己的固定 `AGENTS.md` 指令、当前调用提示词和局部纠正提示词。`prompt_composer.py` 只提供公共拼装操作。
- 所有角色提示词位于 `src/resources/prompts/<角色>/`，共享指引位于 `shared/`。同一角色的 `standard`、`weak` 文件相邻保存；运行快照只保留所选版本。恢复沿用已有快照，新的 turn 重新选择资源。
- `src/runtime/` 提供模型、工具、进程、原生会话、资源读取和构建能力；`src/artifacts/` 保存原稿、状态、提交回执、调用记录与事件。

RCI 有六个内部角色。猜想探索和机制探索分别负责题面与论证，两类 Critic 独立审查，证明与反例探针按需调用。在 `standard` 下，下一步已明确时，机制 Critic 简述决定性理由和原稿位置，直接交还 Director。后续研究需要的新推导或反例留在可引用的审查段落中。有具体缺口时交原作者修订，仍需作数学判断时才交猜想探索者。机制探索者选定的自包含原稿直接送独立核验。Research 可以在同一份工作单中完成相互依赖的推导及其应用。角色指令位于 `src/resources/prompts/rci/<角色>/`，每个角色在当前 turn 内有自己的 `AGENTS.md`。新阶段和新研究轮次启动新的会话，中断恢复和回执修正接续原会话。续研直接把原题面和选定原稿交给机制探索者。

运行目录中的 `memory/`、`results/` 由外层 orchestrator 管理。当前 turn 的草稿、冻结上下文与检查点保存在 `work/turnNNN/`。共享记忆和历史成果保留原始目标及核验引用，跨 turn 使用时仍需检查当前目标的范围与条件。

## 许可证

PACE 采用 [Apache License 2.0](LICENSE)。继承代码的许可声明保留于 [NOTICE](NOTICE) 和 [LICENSES](LICENSES)。

## 联系与引用

希望 PACE 能为你的研究提供帮助。如果遇到程序错误或有任何建议，欢迎发邮件联系下列作者。

- Feiming Wang — <wangfeiming@mail.nankai.edu.cn>
- Wentao Long — <23307130521@m.fudan.edu.cn>
- Chenyi Li — <lichenyi@stu.pku.edu.cn>
- Kun Yuan — <kunyuan@pku.edu.cn>
- Zaiwen Wen — <wenzw@pku.edu.cn>

如果你在研究中使用 PACE，请引用以下论文。

Shu Miao, Feiming Wang, Wentao Long, Chenyi Li, Kun Yuan, and Zaiwen Wen. *PACE: Research Proving Agent for Adaptive Conjecture Exploration*. 2026. [arXiv:2610.33690](https://arxiv.org/abs/2610.33690)

```bibtex
@misc{miao2026paceresearchprovingagent,
  title         = {{PACE}: Research Proving Agent for Adaptive Conjecture Exploration},
  author        = {Shu Miao and Feiming Wang and Wentao Long and Chenyi Li and
                   Kun Yuan and Zaiwen Wen},
  year          = {2026},
  eprint        = {2610.33690},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  doi           = {10.48550/arXiv.2610.33690},
  url           = {https://arxiv.org/abs/2610.33690},
}
```

软件引用信息见 [CITATION.cff](CITATION.cff)。

## 致谢

感谢 [MathResearchPrompts](https://github.com/optsuite/MathResearchPrompts) 提供的提示词设计思路。

感谢 [VeryMath AI4Math-Writing](https://github.com/VeryMath/AI4Math-Writing/tree/main/skills/paper-writing)、[Tianhua Gao 的 math-prose](https://github.com/TianhuaGao/math-prose) 和 [Haruhisa Enomoto 的 math-paper-skills](https://github.com/haruhisa-enomoto/math-paper-skills) 提供的数学写作思路，为 PACE 的文稿指导设计带来启发。
