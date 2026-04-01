# EMR-Info-Topology-Mapper

病历拓扑信息流映射器

## 项目简介

将单份病历转化为有向图，映射「入院→诊断→医嘱→病程→护理→检查→出院」的信息流拓扑，自动检测信息黑洞（有病嘱无记录）、信息悬挂（有开头无结尾）和跨节点语义断连，输出可视化的拓扑图和缺口报告。

## 功能特性

- **信息流拓扑映射**：将病历数据转化为有向图，展示各节点之间的时序、因果和引用关系
- **缺口检测**：自动识别信息黑洞、悬挂节点、断连、孤立节点等问题
- **可视化输出**：生成 HTML 拓扑图报告和 CLI 缺口摘要
- **严格模式**：支持时序合理性检查和必填字段验证
- **批量处理**：支持多份病历批量分析并生成汇总报告

## 输入格式

### JSON 格式

```json
{
  "patient_id": "P001",
  "records": [
    {
      "record_type": "admission",
      "content": "患者因\"反复腹痛伴恶心呕吐3天\"入院...",
      "timestamp": "2024-01-15T09:00:00"
    }
  ]
}
```

### CSV 格式

| patient_id | record_type | content | timestamp |
|------------|-------------|---------|-----------|
| P001 | admission | 患者因... | 2024-01-15T09:00:00 |

### 支持的 record_type

| 类型 | 说明 |
|------|------|
| admission | 入院记录 |
| diagnosis | 诊断记录 |
| order | 医嘱记录 |
| operation | 手术记录 |
| exam | 检查记录 |
| nursing | 护理记录 |
| progress | 病程记录 |
| discharge | 出院小结 |

## 输出格式

### HTML 报告

HTML 报告提供交互式缺口分析和可视化：

- **摘要统计**：节点数、边数、连通分量、循环路径、严重度分布条形图
- **拓扑图可视化**：展示信息流有向图，节点按类型着色，缺口节点用红色边框高亮
- **缺口清单表格**：
  - 按严重度从高到低排序
  - 支持按严重度等级筛选（1-5分）
  - 支持按缺口类型筛选（信息黑洞、悬挂开头/结尾、断连、孤立节点等）
  - 每行显示缺口类型、源节点、目标节点、描述、严重度评分
- **严重度颜色编码**：
  - 5分（严重）：红色背景
  - 4分（高）：橙色背景
  - 3分（中）：黄色背景
  - 2分（低）：浅绿背景
  - 1分（轻微）：浅蓝背景

### CLI 摘要

```
============================================================
        病历信息流拓扑分析报告
============================================================

【统计摘要】
----------------------------------------
  节点总数: 12
    - 入院记录: 1
    - 诊断: 2
    - 医嘱: 3
    ...
  边总数: 15
  连通分量: 1
  循环路径: 0

【缺口统计】
----------------------------------------
  缺口总数: 2
    - 因果断连: 1
    - 悬挂结尾: 1
  严重度分布:
    5级: ★★★★★ (0个)
    4级: ★★★★☆ (0个)
    3级: ★★★☆☆ (1个)
    2级: ★★☆☆☆ (1个)
    1级: ★☆☆☆☆ (0个)

【缺口详情】
----------------------------------------
  1. [因果断连] ★★★☆☆
     描述: 诊断「急性阑尾炎」没有任何关联的治疗记录
     源节点: diag_001...

  2. [悬挂结尾] ★★☆☆☆
     描述: 入院记录「患者因腹痛入院...」有后续处理但无信息来源
     源节点: adm_001...
```

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 基本用法

```bash
python -m src.cli --input data/sample_normal.json --output output/report
```

### 输出 JSON 格式

```bash
python -m src.cli --input data/sample_normal.json --output output/report --format json
```

### 输出纯文本摘要

```bash
python -m src.cli --input data/sample_normal.json --output output/report --format text
```

### 严格模式

```bash
python -m src.cli --input data/sample_normal.json --output output/report --strict
```

### 批量处理

```bash
python -m src.cli --input data/ --output output/batch --batch-summary output/summary.html
```

### 详细输出模式

```bash
python -m src.cli --input data/sample_normal.json --output output/report --verbose
```

## 命令行参数说明

| 参数 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| `--input` | `-i` | （必需） | 输入病历文件(.json/.csv)或目录路径 |
| `--output` | `-o` | `./output` | 输出报告目录路径 |
| `--format` | `-f` | `html` | 输出格式：html / json / text |
| `--strict` | - | False | 启用严格模式：额外检查必填节点和时序合理性 |
| `--verbose` | `-v` | False | 显示详细执行信息 |
| `--info` | - | False | 显示帮助信息和支持的格式 |

### 输出格式说明

- **html**：生成完整的交互式 HTML 报告（含拓扑图、缺口表格、严重度筛选）
- **json**：生成结构化 JSON 文件，便于其他工具调用
- **text**：生成纯文本摘要，直接输出到终端和文件

## 缺口类型说明

| 类型 | 说明 | 严重度 |
|------|------|--------|
| BLACK_HOLE | 信息黑洞（有病嘱无执行记录） | 3-5 |
| DANGLING_START | 悬挂开头（有出边无入边） | 2-3 |
| DANGLING_END | 悬挂结尾（有入边无出边） | 2-3 |
| DISCONNECT | 断连（因果链中断） | 3-5 |
| ORPHAN | 孤立节点（与其他节点无关联） | 1-2 |
| MISSING_REQUIRED | 必填节点缺失（严格模式） | 4-5 |
| TEMPORAL_VIOLATION | 时序违规（严格模式） | 3-5 |

## 技术栈

- Python 3.10+
- NetworkX（有向图构建与分析）
- Pandas（数据加载与处理）
- Matplotlib（可视化）
- Jinja2（HTML 报告模板）
- Python-dateutil（时间表达式解析）

## 项目结构

```
emr-info-topology-mapper/
├── .gitignore
├── README.md
├── requirements.txt
├── buymeacoffee.png
├── data/                  # 示例数据
├── templates/             # HTML 报告模板
└── src/
    ├── __init__.py
    ├── cli.py             # 命令行入口
    ├── loader.py          # 数据加载
    ├── parser.py          # 文本解析
    ├── node_extractor.py  # 节点抽取
    ├── edge_builder.py    # 边构建
    ├── graph_analyzer.py  # 图分析
    ├── gap_detector.py     # 缺口检测
    ├── visualizer.py       # 可视化
    └── report_generator.py # 报告生成
```

## 严重度评分规则

gap severity 评分基于缺口类型和位置计算（1-5 分）：

- **5分**：关键节点断连（如诊断后无任何治疗）
- **4分**：必填节点缺失（严格模式）
- **3分**：信息黑洞（有病嘱无记录）、时序违规
- **2分**：悬挂节点
- **1分**：孤立节点

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
