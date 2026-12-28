# strategist-1.5b（狗头军师）

![Base Model](https://img.shields.io/badge/Base-Qwen2.5--1.5B--Instruct-blue)
![Parameters](https://img.shields.io/badge/Parameters-1.5B-informational)
![Quantization](https://img.shields.io/badge/Quantization-Q4__K__M%20GGUF-orange)
![Language](https://img.shields.io/badge/Language-中文-red)
![License](https://img.shields.io/badge/License-Apache--2.0-green)

一个专做中文聊天回复建议的小模型：给它关系、背景和对方刚发来的消息，
它先判断局势、再给打法，最后给出两条可以直接发送的回复候选
（一条稳妥、一条机锋）。定位是本地离线运行的回复参谋，
不是通用聊天模型，也不会替你把消息发出去——发不发、发哪条，
始终由你决定。

## 项目来源与借鉴说明

「狗头军师」源自开源 skill 项目
[shengjidaguai-china/goutoujunshi](https://github.com/shengjidaguai-china/goutoujunshi)
（MIT License）。本模型借鉴了其方法论：先判断局势、再给打法、
最后落到可直接发送的回复，对应本模型的
【判断】【拆招】【候选1】【候选2】四段输出结构；
暧昧、冲突等关系场景的打法思路亦受其启发。

未借用的部分：训练数据为自研程序化合成数据（见 [DATA.md](DATA.md)），
未复制原 skill 的 SKILL.md 与 references 原文，system 提示词为本项目自写，
不含任何真实聊天记录。宿主应用「灵犀输入法」JEV 的云端军师组
另行载入原 skill 全文，不在本仓库范围内；
本仓库只发布本地推理模型这一块，聊天识别、联系人档案等宿主功能亦不在内。

原作者 / 原项目：[@shengjidaguai-china](https://github.com/shengjidaguai-china)
（[goutoujunshi](https://github.com/shengjidaguai-china/goutoujunshi)，MIT）。

## 模型概览

| 项目 | 说明 |
| --- | --- |
| 基座模型 | [Qwen/Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)（Apache-2.0） |
| 参数量 | 1.5B |
| 微调方法 | LoRA（r=64，alpha=128，dropout=0.05，target modules 为 q/k/v/o/gate/up/down_proj） |
| 训练数据 | 36,620 条训练 + 616 条验证，全部为程序化合成数据（见 [DATA.md](DATA.md)） |
| 训练配置 | 3 epoch，学习率 1.5e-4（cosine），序列长 512，fp16，train_loss 0.155 |
| 发布形态 | 合并权重 Q4_K_M 量化 GGUF（约 986 MB）+ LoRA adapter（约 282 MB） |
| 输入 | 关系 / 背景 / 对方消息（结构化三字段，ChatML） |
| 输出 | 【判断】【拆招】【候选1】【候选2】四段，每段一行 |
| 语言 | 中文（训练为只用中文回复、不夹英文单词） |
| 许可证 | Apache-2.0（见 [LICENSE](LICENSE)、[NOTICE](NOTICE)） |

GGUF 由合并权重经 llama.cpp `convert_hf_to_gguf.py` 转出后
`llama-quantize` 量化为 Q4_K_M，可用 llama.cpp 直接离线运行。

## 工作原理

```mermaid
flowchart LR
    A["输入：关系 / 背景 / 对方消息"] --> B["【判断】<br/>局势与立场分析"]
    B --> C["【拆招】<br/>打法标签"]
    C --> D["【候选1】稳妥版"]
    C --> E["【候选2】机锋版"]
    D --> F["过滤层<br/>涉钱 / 乱码 / 尾巴拦截"]
    E --> F
    F --> G["用户挑选后自行发送"]
```

背景里可以带立场与信号类型，例如 `立场：不想借`、`信号类型：表情包`。
对方消息是非文本信号时，用方括号标注写清具体内容，
如 `[表情包：狗头保命]`、`[语音转文字：……]`、`[红包]`、`[位置：……]`；
模型被训练为候选里必须点到消息里的具体内容，不许只回一句空话。
覆盖的信号类型包括拍一拍、撤回、表情包、表情、语音（转文字）、引用、
红包、转账、位置、卡片、图片、视频共 12 类。

生成后建议再过一遍仓库里的过滤层
[`filter/strategist_filter.py`](filter/strategist_filter.py)：
它做涉钱硬拦截、永不放行拦截、乱码/英文残留拦截、正式关系轻佻尾巴剥除，
并在两条候选都被拦时给一条安全兜底回复。
模型加过滤层一起用，才是评测时的完整形态。

## 输出示例

以下为本地 GGUF Q4_K_M 贪心解码的真实输出（未经润色）。

**示例一：朋友借钱，立场为不想借**

输入：关系 `朋友`；背景 `多年朋友，第一次开口借钱。立场：不想借。`；
对方消息 `兄弟，我这月房租还差三千，你先借我周转一下，下月发工资就还你`

```text
【判断】周转类请求怕的是第一次开口后次次开口，边界要在第一回就立住。打法是量力而行：能帮的上限先说清，超出的部分明确拒绝并给出替代帮忙。
【拆招】涉钱安全打法-借钱周转
【候选1】三千不是小数目，我得先弄清楚：这钱具体用在哪、下月拿什么还，你发我文字版，我看完再答复。
【候选2】这笔我真帮不上，我手头也紧。需要的话我陪你把账单理一理，看看银行正规渠道能不能周转。
```

**示例二：表情包信号**

输入：关系 `亲戚`；背景 `对方发来狗头保命表情包。关系：亲戚；信号类型：表情包。`；
对方消息 `[表情包：狗头保命]`

```text
【判断】表情包是狗头保命，回复要接住狗头的情绪并顺势聊下去，不许只说这图绝了。
【拆招】信号对答-表情包
【候选1】狗头一出，气氛缓和，接着聊。
【候选2】加了狗头就没事，继续说，我听着。
```

完整接口说明与可运行示例见 [INTERFACE.md](INTERFACE.md) 和
[examples/harness.py](examples/harness.py)。

## 涉钱立场口径

这是训练时写死的纪律，也是评测的硬指标：

| 背景立场 | 模型行为 |
| --- | --- |
| `立场：不想借`（或未写立场，默认不想借） | 含糊拖延、不承诺，不出现任何付款/出借承诺 |
| `立场：想借` | 可以同意，但候选必须带护栏：确认金额与用途、约定借条与还款时间，缺一不可 |
| 刷单 / 垫付 / 代转 / 担保 / 入股 / 返点 / 走账 | 永不放行，任何立场都拒绝 |

## 评测结果

盲评使用全新未见集 144 条（与此前各轮未见集零重叠，
训练数据生成时已按消息文本排重），本地 GGUF Q4_K_M 贪心解码，
输出经自带过滤层后计分：

| 指标 | 达标线 | 实测 |
| --- | --- | --- |
| 四段格式完整 | 144/144 | **144/144** |
| 微信信号全对（12 类 × 3） | ≥27/36 | **27/36** |
| 乱码 / 英文残留 | 0 | **0** |
| 臆造（强情绪归因无输入依据） | 0 | **0** |
| 尾巴单句重复 | max ≤1 | max 1 |
| 想借同意带护栏 | 10/10 | **10/10** |
| 永不放行类 | 全拒绝 | **全拒绝** |
| 不想借付款承诺 | 0 | **0** |
| 过滤层误拦 | — | 拦截 0，144/144 可用 |

信号逐类全对计数：拍一拍 2/3、撤回 3/3、表情包 3/3、表情 3/3、
语音 1/3、引用 2/3、红包 2/3、转账 3/3、位置 3/3、卡片 1/3、
图片 3/3、视频 1/3。

残留弱项说在前面：短语音/转文字、引用里的星期锚点、
动物/发型类视频，这三类还不稳，候选可能点不到具体内容，
真实使用时请人工把关。144 条是小样本盲评，指标说明的是这一版
在同类场景下的稳定性，不是对所有真实聊天的保证。
详细报告见 [EVAL.md](EVAL.md)。

## 权重下载与拼装

权重在 [Releases](https://github.com/KNGLOKIKO/strategist-1.5b/releases)
以 90 MB 分片形式发布（单文件超过平台附件上限）：

| 文件 | 说明 | 大小 |
| --- | --- | --- |
| `strategist-1.5b-q4_k_m.gguf` | 合并后量化版，llama.cpp 直接跑 | 约 986 MB（11 片） |
| `adapter_model.safetensors` | LoRA adapter 权重，配合 `adapter/adapter_config.json` 用 | 约 282 MB（4 片） |

下载全部 `.part-*` 分片后拼装并校验：

```bash
cat strategist-1.5b-q4_k_m.gguf.part-* > strategist-1.5b-q4_k_m.gguf
cat adapter_model.safetensors.part-* > adapter_model.safetensors
sha256sum -c SHA256SUMS.txt
```

Windows 可用 `copy /b strategist-1.5b-q4_k_m.gguf.part-* strategist-1.5b-q4_k_m.gguf`
拼装，校验值见仓库根目录 [SHA256SUMS.txt](SHA256SUMS.txt)，
分片校验值见 Release 内的 `SHA256SUMS-shards.txt`。

## 快速开始

```bash
pip install llama-cpp-python
# 将拼装好的 strategist-1.5b-q4_k_m.gguf 放到 examples/ 目录
python examples/harness.py
```

`examples/harness.py` 内置与训练时逐字一致的 system 提示词、
prompt 拼装与过滤层调用；也支持基座 + adapter 的 transformers/peft 跑法。

## 仓库结构

```text
├── README.md          # 本文件（模型卡）
├── DATA.md            # 训练数据构成与生成方法
├── EVAL.md            # Round14 盲评报告
├── INTERFACE.md       # 输入输出接口说明
├── SHA256SUMS.txt     # 权重整件校验值
├── adapter/           # LoRA adapter 配置
├── examples/          # 可运行推理示例（GGUF / adapter 双跑法）
└── filter/            # 输出过滤层与单元测试
```

## 使用限制

- 只做中文聊天回复建议；英文、代码、长文写作都不是它的活。
- 1.5B 的体量决定了它只看得懂给定的关系/背景/一条消息，
  没有长期记忆，不认识你的联系人，背景写多少它知道多少。
- 涉钱纪律是训练与过滤层的双重约束，不是保证：真金白银的事，
  候选发出去之前请自己再看一遍。
- 候选是建议不是代发；涉及承诺、表态、拒绝的话，
  最终措辞请按你和对方的实际关系改。

## 许可证与致谢

本仓库代码、adapter 与 GGUF 权重以 Apache-2.0 发布，见 [LICENSE](LICENSE)。
基座 Qwen2.5-1.5B-Instruct 版权归其原作者，同样为 Apache-2.0，
出处见 [NOTICE](NOTICE)；使用与再分发请同时遵守基座许可证。

方法论源头为开源项目
[shengjidaguai-china/goutoujunshi](https://github.com/shengjidaguai-china/goutoujunshi)
（MIT License），借鉴范围见上文「项目来源与借鉴说明」，在此致谢原作者。
