# PACE

**Research Proving Agent for Adaptive Conjecture Exploration**

[English](README.md) · [简体中文](README.zh-CN.md) · [论文](https://arxiv.org/abs/2610.33690) · [在线试用](https://reaslab.io/)

PACE 面向**开放数学猜想**开展研究，也可以为给定命题撰写自然语言证明。它检验论证、寻找反例，并保存已验证结论及其成立条件，供后续问题使用。

[快速开始](#快速开始) · [标志性成果](#标志性成果) · [断点恢复](#恢复任务或提出新问题) · [报告与论文](#阅读研究输出) · [使用手册](docs/user-guide.md) · [配置说明](docs/configuration.md)

## 研究流程

| 目标 | 模式 | 工作方式 |
|---|---|---|
| 证明一个表述明确的命题 | `--mode proof` | 先做一次文献调研，再撰写、审查并修改证明。默认最多 5 轮，候选证明通过验证后提前结束。 |
| 寻找成立的界，或判断猜想在哪些情形下失效 | `--mode research` | Director 根据已有证据拆分问题，安排反例搜索、局部推导和证明撰写。 |

在 `run` 或 `continue` 中省略 `--mode`，PACE 会根据本次问题选择模式。无法确定能否直接证明时，选择 `research`。两种模式都由模型独立审查自然语言论证。`standard` 和 `weak` 是另行设置的[提示词版本](docs/configuration.md#packaged-resource-defaults)。

新建的 `standard` 研究任务由 Director 在[共享研究图谱](docs/user-guide.md#research-memory-and-task-context)上提出方法并分派子问题。不同方法可以共用同一命题。研究者可以在推导过程中交流发现、提出异议。每次正式交稿后，图谱将原稿和报告的进展关联到相应命题。独立核验分别记录原稿证明了什么，以及它在指定前提下能否用于当前推导。`weak` 研究模式保留独立的 Planner 维护路线依赖。研究者可在已有命题下分享发现和质疑，Reporter 逐次阅读交稿，核验者详细检查每项应用。两种模式判断研究是否停滞时，都把同一次派发的并行任务合计为一次决策。

Director 可在并发名额空出时补派独立任务。研究者也能在推导过程中[请求局部审查](docs/configuration.md#research-scheduling-and-independent-feedback)。整题仍需独立验证。

<details>
<summary>查看研究流程图</summary>

[![PACE 研究流程](docs/assets/pace-overview.zh-CN.png)](docs/assets/pace-overview.zh-CN.png)

</details>

## 快速开始

在 macOS、Linux 或 WSL 上使用 **Python 3.11+**，用 Bash 运行以下命令。

```bash
git clone https://github.com/optpku/PACE.git
cd PACE
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
pace --help
```

运行[平方数奇偶性示例](examples/quickstart/EVEN_SQUARE.md)前，先选择模型接入方式。

- **默认使用 Codex CLI**。[安装并登录](docs/installation.md#2-prepare-codex-cli)后运行 `pace doctor`。无人值守运行时，PACE 会跳过 Codex 的操作审批与沙箱限制。请在允许相应访问的环境中运行。
- **使用自定义 Responses 接口**。[配置地址和密钥](docs/configuration.md#responses-api)后，在命令中添加 `--provider responses` 直接流式调用，或添加 `--provider codex-responses` 经 Codex CLI 调用。直连时可关闭[自动上下文压缩](docs/configuration.md#automatic-compaction)。启用压缩需要 Codex CLI。

将 `YOUR_MODEL` 换成实际可用的模型，并选择其支持的推理强度。以下命令会调用模型，已关闭联网检索，无需安装 TeX。

```bash
pace run --problem examples/quickstart/EVEN_SQUARE.md \
  --problem-id even-square --output outputs --mode proof \
  --model YOUR_MODEL --reasoning-effort high --web-search-mode off
```

打开 `outputs/even-square/work/turn001/final_report.json`，结合 `result`、`target_complete` 和 `answer_mode` 判断证明范围。题目允许部分成果时，即使 `result` 为 `PASS`，`target_complete` 仍可能为 `false`。详见[结果字段说明](docs/user-guide.md#read-results)。

### 研究你的猜想

在 `conjecture.md` 中写清假设、目标和允许的结论类型。以下命令新建一个研究任务，默认允许联网检索。

如果你有 [ReasAtlas Skill](docs/configuration.md#reasatlas-source-retrieval)，将它安装到 `~/.config/pace/skills/reasatlas-query/` 即可。此后，proof 和 research 中的 Survey 都可以检索数学命题并保存完整记录。

```bash
pace run --problem conjecture.md --problem-id my-conjecture \
  --output outputs --mode research --model YOUR_MODEL --reasoning-effort high
```

## 恢复任务或提出新问题

**从断点恢复。** 遇到临时故障，先等[自动重试](docs/configuration.md#retries-and-interruptions)结束。原进程停止后，排除故障并指定原问题目录。PACE 会复用已保存的步骤，继续当前轮次。

```bash
pace resume --run-dir outputs/even-square
```

**提出新问题。** 当前轮次结束后，将新问题写入 `followup.md`。以下命令会开启下一轮，并保留之前的研究证据。

```bash
pace continue --run-dir outputs/even-square --message followup.md \
  --mode research --model YOUR_MODEL --reasoning-effort high
```

如果操作的是上面的猜想任务，将目录换为 `outputs/my-conjecture`。[恢复说明](docs/user-guide.md#resume-an-interrupted-turn)列出了继承的配置、未完成写作和并行任务的处理顺序。

使用本地文件时，可在 `run` 或 `continue` 后添加 `--attachment paper.tex`。
多个文件可重复使用该选项。文件会保存在本轮输入目录，供独立核验使用。
只有旧任务在成果核验阶段暂停且没有绑定过附件时，才能在 `resume` 时补交文件。
补交文件必须与该轮 Survey 留存的副本一致。

## 阅读研究输出

| 要查看的内容 | 问题目录内的路径或生成命令 |
|---|---|
| 本轮结论与验证记录 | `work/turnNNN/final_report.json` 及其中的 `artifact_refs` |
| 精选成果与证明 | `results/findings/results-library.md` 和 `results/findings/manuscripts/catalog.md` |
| Markdown 报告 | `pace outline` → `pace report` → `results/research_report.md` |
| 论文 | `pace paper-outline` → `pace paper` → `results/paper/main.tex`，编译成功后生成 `main.pdf` |

[报告和论文](docs/user-guide.md#write-a-report-or-paper)分别按需生成。请用本次命令返回的 `paper_build` 判断编译状态。修订稿编译失败时，目录中可能仍保留上一次成功生成的 PDF。

[安装说明](docs/installation.md) · [跨轮研究记忆](docs/user-guide.md#research-memory-and-task-context) · [批量运行](docs/user-guide.md#run-a-batch) · [故障排查](docs/installation.md#troubleshooting)

## 标志性成果

前三项成果涉及平面极限环、BFGS 收敛阶和 Heavy-Ball 动力学。下表另列两项随机优化复杂度结果。

### 1. 希尔伯特第 16 问题——Liouvillian 可积场中非代数极限环数的二次增长

**[完整证明（PDF，50 页）](docs/results/hilbert-16/Liouvillian_Limit_Cycles.pdf)** · [完整证明（Markdown）](docs/results/hilbert-16/Liouvillian_Limit_Cycles.md) · [主要结论与证明思路](docs/results/hilbert-16-limit-cycles.md)

**研究问题。** 次数不超过 $d$ 的实平面 Liouvillian 可积多项式向量场，最多有多少条非代数极限环？这里的非代数极限环指不落在任何代数曲线上的极限环，记其个数的最大值为 $A(d)$。

**PACE 辅助研究的结果。** 我们给出显式的二次上下界，并证明 $A(d)/d^2$ 收敛到一个正的常数。

$$
\left\lfloor\frac{d+1}{4}\right\rfloor^2\le A(d)\le\frac{5d^2-d-2}{2},
\qquad \lim_{d\to\infty}\frac{A(d)}{d^2}\in[1/16,5/2].
$$

**研究意义。** 这些非代数极限环都是双曲环。只要一个 Liouvillian 可积场含有一条非代数极限环，其**全部极限环**（包括代数环）的返回重数之和就不超过 $3d^2-2$。

---

### 2. BFGS：延续四十余年的收敛阶问题

**开放问题。** 这一问题源于 Powell 在 1983/1984 年对精确线搜索变尺度法的研究。[Yuan（1984）](https://lsec.cc.ac.cn/pub/yyx/papers/1984IMAJNA-4-233-239.pdf)在 $C^2$ 凸函数类中证明 Q 阶下确界为 1，构造了一族收敛阶趋近于 1 的例子。一个无限光滑、强凸目标函数和一条固定轨迹，能否真正达到这一边界？

**PACE 解决了什么。** 对每个固定维数 $n\ge2$，PACE 构造一个全局 $C^\infty$、全局强凸目标函数，以及一条收敛到其唯一极小点的非终止精确线搜索 BFGS 轨迹，使得

> **最小 Q 阶 $\rho_n=1$，且由一个固定目标函数和一条固定轨迹达到。**

**研究意义。** 关键推进是从“一族例子趋近边界”到“一个光滑强凸实例达到边界”。该轨迹 Q 超线性收敛，却不满足任何固定 $p>1$ 的最终相邻误差幂次界。这回答了光滑强凸情形下的边界可达性问题，推进了源自四十余年前的收敛阶研究。

[案例详情（Markdown）](docs/results/bfgs-q-order.md) · [论文与历史背景](https://arxiv.org/abs/2609.00596)

---

### 3. Heavy-Ball：回答 2025 年提出的动力学开放问题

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

[查看五项问题的完整题面、结论与参考文献](docs/results/README.md)。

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
