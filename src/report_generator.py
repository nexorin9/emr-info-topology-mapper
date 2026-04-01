"""
报告生成模块 - 生成 HTML 格式的完整拓扑分析报告
"""
import json
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

from jinja2 import Template

from .node_extractor import Node
from .edge_builder import Edge
from .gap_detector import Gap


class ReportConfig:
    """报告配置"""

    def __init__(self,
                 title: str = "病历信息流拓扑分析报告",
                 author: str = "EMR-Info-Topology-Mapper"):
        self.title = title
        self.author = author
        self.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class HTMLReportGenerator:
    """HTML报告生成器"""

    def __init__(self, config: Optional[ReportConfig] = None):
        self.config = config or ReportConfig()

    def generate_summary(self, analysis_result: Dict[str, Any],
                         gaps: List[Gap]) -> str:
        """
        生成报告摘要统计

        Returns:
            HTML格式的摘要
        """
        node_count = analysis_result.get('node_count', 0)
        edge_count = analysis_result.get('edge_count', 0)
        component_count = analysis_result.get('component_count', 0)
        cycle_count = analysis_result.get('cycle_count', 0)
        gap_count = len(gaps)

        # 按严重程度统计
        severity_stats = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for gap in gaps:
            severity_stats[gap.severity] = severity_stats.get(gap.severity, 0) + 1

        html = f"""
        <div class="summary">
            <h2>📊 分析摘要</h2>
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-value">{node_count}</div>
                    <div class="stat-label">节点总数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{edge_count}</div>
                    <div class="stat-label">边总数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{component_count}</div>
                    <div class="stat-label">连通分量</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{cycle_count}</div>
                    <div class="stat-label">循环路径</div>
                </div>
                <div class="stat-card {'warning' if gap_count > 0 else 'success'}">
                    <div class="stat-value">{gap_count}</div>
                    <div class="stat-label">信息缺口</div>
                </div>
            </div>

            <h3>缺口严重程度分布</h3>
            <div class="severity-bars">
                <div class="severity-row">
                    <span class="severity-label">严重 (5分)</span>
                    <div class="bar-container">
                        <div class="bar severity-5" style="width: {severity_stats[5] * 20}%;"></div>
                        <span class="bar-count">{severity_stats[5]}</span>
                    </div>
                </div>
                <div class="severity-row">
                    <span class="severity-label">高 (4分)</span>
                    <div class="bar-container">
                        <div class="bar severity-4" style="width: {severity_stats[4] * 20}%;"></div>
                        <span class="bar-count">{severity_stats[4]}</span>
                    </div>
                </div>
                <div class="severity-row">
                    <span class="severity-label">中 (3分)</span>
                    <div class="bar-container">
                        <div class="bar severity-3" style="width: {severity_stats[3] * 20}%;"></div>
                        <span class="bar-count">{severity_stats[3]}</span>
                    </div>
                </div>
                <div class="severity-row">
                    <span class="severity-label">低 (2分)</span>
                    <div class="bar-container">
                        <div class="bar severity-2" style="width: {severity_stats[2] * 20}%;"></div>
                        <span class="bar-count">{severity_stats[2]}</span>
                    </div>
                </div>
                <div class="severity-row">
                    <span class="severity-label">轻微 (1分)</span>
                    <div class="bar-container">
                        <div class="bar severity-1" style="width: {severity_stats[1] * 20}%;"></div>
                        <span class="bar-count">{severity_stats[1]}</span>
                    </div>
                </div>
            </div>
        </div>
        """
        return html

    def generate_gap_table(self, gaps: List[Gap],
                           explanations: Optional[List[Dict[str, Any]]] = None) -> str:
        """
        生成缺口清单 HTML 表格

        Args:
            gaps: 缺口列表
            explanations: 可选的解释列表（每个解释包含 reason 和 suggestion）

        Returns:
            HTML格式的缺口表格
        """
        if not gaps:
            return """
            <div class="no-gaps">
                <h2>🔍 缺口检测结果</h2>
                <p class="success-message">✅ 未检测到信息缺口，病历信息流完整！</p>
            </div>
            """

        # 如果没有提供解释，创建空解释
        if not explanations:
            explanations = [{} for _ in gaps]

        rows = []
        for i, (gap, exp) in enumerate(zip(gaps, explanations), 1):
            severity_class = f"severity-{gap.severity}"
            severity_text = f"{gap.severity}分"

            reason = exp.get('reason', '暂无解释') if exp else '暂无解释'
            suggestion = exp.get('suggestion', '暂无建议') if exp else '暂无建议'

            # 获取解释来源标记
            source_label = ""
            if exp:
                source = exp.get('source', '')
                if source == 'llm':
                    source_label = '<span class="source-badge llm">🤖 AI解释</span>'
                elif source == 'rule_based':
                    source_label = '<span class="source-badge rule">📋 规则解释</span>'

            row = f"""
            <tr class="{severity_class}" data-severity="{gap.severity}" data-type="{gap.gap_type.value}">
                <td>{i}</td>
                <td><span class="gap-type-badge">{gap.gap_type.value}</span>{source_label}</td>
                <td>{gap.source_node_id[:12]}{'...' if len(gap.source_node_id) > 12 else ''}</td>
                <td>{gap.target_node_id[:12] + '...' if gap.target_node_id else '-'}</td>
                <td class="gap-description">{gap.description}</td>
                <td class="gap-reason"><strong>可能原因：</strong>{reason}</td>
                <td class="gap-suggestion"><strong>改进建议：</strong>{suggestion}</td>
                <td><span class="severity-badge {severity_class}">{severity_text}</span></td>
            </tr>
            """
            rows.append(row)

        html = f"""
        <div class="gap-table">
            <h2>🔍 缺口检测结果 ({len(gaps)}个)</h2>
            <div class="filter-section">
                <label for="severityFilter">按严重度筛选:</label>
                <select id="severityFilter">
                    <option value="all">全部</option>
                    <option value="5">严重 (5分)</option>
                    <option value="4">高 (4分)</option>
                    <option value="3">中 (3分)</option>
                    <option value="2">低 (2分)</option>
                    <option value="1">轻微 (1分)</option>
                </select>
                <label for="typeFilter" style="margin-left: 20px;">按类型筛选:</label>
                <select id="typeFilter">
                    <option value="all">全部</option>
                    <option value="信息黑洞">信息黑洞</option>
                    <option value="悬挂开头">悬挂开头</option>
                    <option value="悬挂结尾">悬挂结尾</option>
                    <option value="断连">断连</option>
                    <option value="孤立节点">孤立节点</option>
                    <option value="必填节点缺失">必填节点缺失</option>
                    <option value="时序违规">时序违规</option>
                </select>
            </div>
            <div class="table-wrapper">
            <table>
                <thead>
                    <tr>
                        <th>#</th>
                        <th>缺口类型</th>
                        <th>源节点</th>
                        <th>目标节点</th>
                        <th>描述</th>
                        <th>可能原因</th>
                        <th>改进建议</th>
                        <th>严重度</th>
                    </tr>
                </thead>
                <tbody id="gapTableBody">
                    {''.join(rows)}
                </tbody>
            </table>
            </div>
        </div>
        """
        return html

    def generate_topology_section(self, image_paths: Dict[str, str]) -> str:
        """
        嵌入拓扑图到 HTML

        Args:
            image_paths: 图片路径字典 {'topology': path, 'gap_summary': path, 'timeline': path, 'severity_distribution': path}

        Returns:
            HTML格式的拓扑图部分
        """
        topology_path = image_paths.get('topology', '')
        gap_summary_path = image_paths.get('gap_summary', '')
        timeline_path = image_paths.get('timeline', '')
        severity_path = image_paths.get('severity_distribution', '')

        html = f"""
        <div class="topology-section">
            <h2>🕸️ 信息流拓扑图</h2>
            <div class="image-container">
                <img src="{topology_path}" alt="拓扑图" class="main-topology">
            </div>

            <div class="secondary-images">
                <div class="image-box">
                    <h3>缺口类型汇总</h3>
                    <img src="{gap_summary_path}" alt="缺口汇总">
                </div>
                <div class="image-box">
                    <h3>缺口严重度分布</h3>
                    <img src="{severity_path}" alt="严重度分布">
                </div>
            </div>
            <div class="image-container" style="margin-top: 20px;">
                <div class="image-box" style="max-width: 800px; margin: 0 auto;">
                    <h3>节点时序图</h3>
                    <img src="{timeline_path}" alt="节点时序">
                </div>
            </div>
        </div>
        """
        return html

    def generate(self, nodes: List[Node], edges: List[Edge],
                 analysis_result: Dict[str, Any], gaps: List[Gap],
                 image_paths: Dict[str, str], output_path: str,
                 explanations: Optional[List[Dict[str, Any]]] = None) -> None:
        """
        生成完整 HTML 报告

        Args:
            nodes: 节点列表
            edges: 边列表
            analysis_result: 拓扑分析结果
            gaps: 缺口列表
            image_paths: 可视化图片路径
            output_path: 输出文件路径
            explanations: 可选的解释列表
        """
        # 生成各部分
        summary_html = self.generate_summary(analysis_result, gaps)
        gap_table_html = self.generate_gap_table(gaps, explanations)
        topology_html = self.generate_topology_section(image_paths)

        # 读取模板
        template_path = Path(__file__).parent.parent / 'templates' / 'report_template.html'
        if template_path.exists():
            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
        else:
            template_content = self._get_default_template()

        template = Template(template_content)

        # 渲染
        html_content = template.render(
            title=self.config.title,
            author=self.config.author,
            timestamp=self.config.timestamp,
            summary=summary_html,
            gap_table=gap_table_html,
            topology=topology_html,
            node_count=len(nodes),
            edge_count=len(edges),
            gap_count=len(gaps)
        )

        # 写入文件
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def _get_default_template(self) -> str:
        """获取默认HTML模板"""
        return """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Microsoft YaHei', sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 40px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        h1 {
            text-align: center;
            color: #1a73e8;
            margin-bottom: 10px;
        }
        .meta {
            text-align: center;
            color: #666;
            margin-bottom: 30px;
        }
        h2 {
            color: #333;
            border-bottom: 2px solid #1a73e8;
            padding-bottom: 10px;
            margin: 30px 0 20px;
        }
        h3 { color: #555; margin: 20px 0 10px; }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin: 20px 0;
        }
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
        }
        .stat-card.success { background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); }
        .stat-card.warning { background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); }
        .stat-value { font-size: 2.5em; font-weight: bold; }
        .stat-label { font-size: 0.9em; opacity: 0.9; }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }
        th, td {
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }
        th { background: #f8f9fa; font-weight: 600; }
        tr:hover { background: #f5f5f5; }
        .gap-type-badge {
            background: #e3f2fd;
            color: #1976d2;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 0.85em;
        }
        .severity-badge {
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: bold;
        }
        .severity-5 { background: #d32f2f; color: white; }
        .severity-4 { background: #f57c00; color: white; }
        .severity-3 { background: #fbc02d; color: #333; }
        .severity-2 { background: #7cb342; color: white; }
        .severity-1 { background: #4caf50; color: white; }
        .image-container { text-align: center; margin: 20px 0; }
        .main-topology { max-width: 100%; border-radius: 8px; }
        .secondary-images {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-top: 20px;
        }
        .image-box {
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 10px;
        }
        .image-box h3 { font-size: 1em; color: #666; }
        .image-box img { width: 100%; }
        .no-gaps { text-align: center; padding: 40px; }
        .success-message { color: #4caf50; font-size: 1.2em; margin-top: 20px; }
        .gap-description { max-width: 300px; font-size: 0.9em; }
        .severity-bars { margin: 20px 0; }
        .severity-row {
            display: flex;
            align-items: center;
            margin: 8px 0;
        }
        .severity-label { width: 80px; font-size: 0.9em; }
        .bar-container {
            flex: 1;
            height: 24px;
            background: #f0f0f0;
            border-radius: 4px;
            position: relative;
        }
        .bar {
            height: 100%;
            border-radius: 4px;
            min-width: 20px;
        }
        .bar.severity-5 { background: #d32f2f; }
        .bar.severity-4 { background: #f57c00; }
        .bar.severity-3 { background: #fbc02d; }
        .bar.severity-2 { background: #7cb342; }
        .bar.severity-1 { background: #4caf50; }
        .bar-count {
            position: absolute;
            right: 8px;
            top: 50%;
            transform: translateY(-50%);
            font-size: 0.85em;
            font-weight: bold;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>{{ title }}</h1>
        <div class="meta">
            <p>生成时间：{{ timestamp }}</p>
            <p>作者：{{ author }}</p>
        </div>

        {{ summary | safe }}
        {{ gap_table | safe }}
        {{ topology | safe }}

        <div style="text-align: center; margin-top: 40px; color: #999; font-size: 0.9em;">
            <p>本报告由 EMR-Info-Topology-Mapper 自动生成</p>
        </div>
    </div>
</body>
</html>
        """


def generate_html_report(nodes: List[Node], edges: List[Edge],
                         analysis_result: Dict[str, Any], gaps: List[Gap],
                         image_paths: Dict[str, str], output_path: str) -> None:
    """便捷函数：生成HTML报告"""
    generator = HTMLReportGenerator()
    generator.generate(nodes, edges, analysis_result, gaps, image_paths, output_path)
