# EMR-Info-Topology-Mapper

Medical Record Information Flow Topology Mapper

## Project Overview

Transforms a single medical record into a directed graph, mapping the information flow topology of "admission → diagnosis → orders → progress → nursing → exam → discharge", automatically detecting information black holes (orders without records), dangling nodes (starts without endings), and cross-node semantic disconnections, outputting visualized topology graphs and gap reports.

## Features

- **Information Flow Topology Mapping**: Transforms medical record data into a directed graph, showing temporal, causal, and reference relationships between nodes
- **Gap Detection**: Automatically identifies information black holes, dangling nodes, disconnections, and orphan nodes
- **Visualized Output**: Generates HTML topology reports and CLI gap summaries
- **Strict Mode**: Supports temporal rationality checks and required field validation
- **Batch Processing**: Supports batch analysis of multiple medical records with summary reports

## Input Format

### JSON Format

```json
{
  "patient_id": "P001",
  "records": [
    {
      "record_type": "admission",
      "content": "Patient admitted for 'recurrent abdominal pain with nausea and vomiting for 3 days'...",
      "timestamp": "2024-01-15T09:00:00"
    }
  ]
}
```

### CSV Format

| patient_id | record_type | content | timestamp |
|------------|-------------|---------|-----------|
| P001 | admission | Patient admitted for... | 2024-01-15T09:00:00 |

### Supported record_type

| Type | Description |
|------|-------------|
| admission | Admission record |
| diagnosis | Diagnosis record |
| order | Medical order |
| operation | Operation record |
| exam | Examination record |
| nursing | Nursing record |
| progress | Progress note |
| discharge | Discharge summary |

## Output Format

### HTML Report

HTML reports provide interactive gap analysis and visualization:

- **Summary Statistics**: Node count, edge count, connected components, cycle paths, severity distribution bar chart
- **Topology Graph Visualization**: Displays information flow directed graph, nodes colored by type, gap nodes highlighted with red borders
- **Gap List Table**:
  - Sorted by severity (high to low)
  - Filter by severity level (1-5)
  - Filter by gap type (black hole, dangling start/end, disconnection, orphan nodes, etc.)
  - Each row shows gap type, source node, target node, description, severity score
- **Severity Color Coding**:
  - 5 (Critical): Red background
  - 4 (High): Orange background
  - 3 (Medium): Yellow background
  - 2 (Low): Light green background
  - 1 (Minor): Light blue background

### CLI Summary

```
============================================================
        Medical Record Information Flow Topology Report
============================================================

【Statistics Summary】
----------------------------------------
  Total Nodes: 12
    - Admission: 1
    - Diagnosis: 2
    - Orders: 3
    ...
  Total Edges: 15
  Connected Components: 1
  Cycle Paths: 0

【Gap Statistics】
----------------------------------------
  Total Gaps: 2
    - Causal Disconnection: 1
    - Dangling End: 1
  Severity Distribution:
    Level 5: ★★★★★ (0)
    Level 4: ★★★★☆ (0)
    Level 3: ★★★☆☆ (1)
    Level 2: ★★☆☆☆ (1)
    Level 1: ★☆☆☆☆ (0)

【Gap Details】
----------------------------------------
  1. [Causal Disconnection] ★★★☆☆
     Description: Diagnosis "acute appendicitis" has no associated treatment records
     Source Node: diag_001...

  2. [Dangling End] ★★☆☆☆
     Description: Admission record "patient admitted for abdominal pain..." has subsequent handling but no source information
     Source Node: adm_001...
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
python -m src.cli --input data/sample_normal.json --output output/report
```

### Output JSON Format

```bash
python -m src.cli --input data/sample_normal.json --output output/report --format json
```

### Output Plain Text Summary

```bash
python -m src.cli --input data/sample_normal.json --output output/report --format text
```

### Strict Mode

```bash
python -m src.cli --input data/sample_normal.json --output output/report --strict
```

### Batch Processing

```bash
python -m src.cli --input data/ --output output/batch --batch-summary output/summary.html
```

### Verbose Mode

```bash
python -m src.cli --input data/sample_normal.json --output output/report --verbose
```

## Command Line Arguments

| Argument | Short | Default | Description |
|----------|-------|---------|-------------|
| `--input` | `-i` | (required) | Input medical record file (.json/.csv) or directory path |
| `--output` | `-o` | `./output` | Output report directory path |
| `--format` | `-f` | `html` | Output format: html / json / text |
| `--strict` | - | False | Enable strict mode: extra checks for required nodes and temporal rationality |
| `--verbose` | `-v` | False | Show detailed execution information |
| `--info` | - | False | Show help information and supported formats |

### Output Format Description

- **html**: Generates complete interactive HTML report (with topology graph, gap table, severity filtering)
- **json**: Generates structured JSON file for integration with other tools
- **text**: Generates plain text summary, output to terminal and file

## Gap Type Description

| Type | Description | Severity |
|------|-------------|----------|
| BLACK_HOLE | Information black hole (order exists without execution record) | 3-5 |
| DANGLING_START | Dangling start (has outgoing edges but no incoming edges) | 2-3 |
| DANGLING_END | Dangling end (has incoming edges but no outgoing edges) | 2-3 |
| DISCONNECT | Disconnection (causal chain broken) | 3-5 |
| ORPHAN | Orphan node (unconnected to other nodes) | 1-2 |
| MISSING_REQUIRED | Required node missing (strict mode) | 4-5 |
| TEMPORAL_VIOLATION | Temporal violation (strict mode) | 3-5 |

## Tech Stack

- Python 3.10+
- NetworkX (directed graph construction and analysis)
- Pandas (data loading and processing)
- Matplotlib (visualization)
- Jinja2 (HTML report templating)
- Python-dateutil (time expression parsing)

## Project Structure

```
emr-info-topology-mapper/
├── .gitignore
├── README.md
├── README_EN.md
├── requirements.txt
├── buymeacoffee.png
├── data/                  # Sample data
├── templates/             # HTML report templates
└── src/
    ├── __init__.py
    ├── cli.py             # Command line entry point
    ├── loader.py          # Data loading
    ├── parser.py          # Text parsing
    ├── node_extractor.py  # Node extraction
    ├── edge_builder.py    # Edge construction
    ├── graph_analyzer.py  # Graph analysis
    ├── gap_detector.py    # Gap detection
    ├── visualizer.py      # Visualization
    └── report_generator.py # Report generation
```

## Severity Scoring Rules

Gap severity is calculated based on gap type and position (1-5 points):

- **5 points**: Critical node disconnection (e.g., no treatment after diagnosis)
- **4 points**: Required node missing (strict mode)
- **3 points**: Information black hole (order without record), temporal violation
- **2 points**: Dangling node
- **1 point**: Orphan node
