"""
命令行入口模块 - 整合所有模块，提供完整的命令行接口
"""
import argparse
import sys
import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime

from .loader import Loader
from .node_extractor import NodeExtractor, Node, NodeType
from .edge_builder import EdgeBuilder, Edge
from .graph_analyzer import GraphAnalyzer
from .gap_detector import GapDetector, Gap, GapType
from .gap_explainer import explain_gaps, create_explainer
from .visualizer import visualize_topology
from .report_generator import HTMLReportGenerator


# ANSI 颜色代码
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def color_print(text: str, color: str) -> None:
    """带颜色打印"""
    print(f"{color}{text}{Colors.ENDC}")


class TextSummaryGenerator:
    """纯文本格式缺口摘要生成器"""

    # 节点类型中文映射
    NODE_TYPE_NAMES = {
        NodeType.ADMISSION: "入院记录",
        NodeType.DIAGNOSIS: "诊断",
        NodeType.ORDER: "医嘱",
        NodeType.OPERATION: "手术",
        NodeType.EXAM: "检查",
        NodeType.NURSING: "护理",
        NodeType.COURSE: "病程",
        NodeType.DISCHARGE: "出院",
        NodeType.MEDICINE: "用药",
        NodeType.OTHER: "其他",
    }

    # 缺口类型中文映射
    GAP_TYPE_NAMES = {
        GapType.BLACK_HOLE: "信息黑洞",
        GapType.DANGLING_START: "悬挂开头",
        GapType.DANGLING_END: "悬挂结尾",
        GapType.DISCONNECT: "因果断连",
        GapType.ORPHAN: "孤立节点",
        GapType.MISSING_REQUIRED: "必填节点缺失",
        GapType.TEMPORAL_VIOLATION: "时序违规",
    }

    def __init__(self, use_colors: bool = True):
        self.use_colors = use_colors

    def _color(self, text: str, color: str) -> str:
        """应用颜色"""
        if not self.use_colors:
            return text
        return f"{color}{text}{Colors.ENDC}"

    def _bold(self, text: str) -> str:
        """加粗"""
        if not self.use_colors:
            return text
        return f"{Colors.BOLD}{text}{Colors.ENDC}"

    def generate_summary_header(self) -> str:
        """生成标题栏"""
        lines = []
        lines.append(self._color("=" * 60, Colors.CYAN))
        lines.append(self._bold("        病历信息流拓扑分析报告"))
        lines.append(self._color("=" * 60, Colors.CYAN))
        return "\n".join(lines)

    def generate_stats_section(self, nodes: List[Node], edges: List[Edge],
                               analysis_result: Dict[str, Any], gaps: List[Gap]) -> str:
        """生成统计信息区块"""
        lines = []

        # 节点统计
        node_count_by_type: Dict[str, int] = {}
        for node in nodes:
            type_name = self.NODE_TYPE_NAMES.get(node.node_type, node.node_type.value)
            node_count_by_type[type_name] = node_count_by_type.get(type_name, 0) + 1

        lines.append("")
        lines.append(self._bold("【统计摘要】"))
        lines.append("-" * 40)
        lines.append(f"  节点总数: {self._color(str(len(nodes)), Colors.BLUE)}")

        for type_name, count in sorted(node_count_by_type.items()):
            lines.append(f"    - {type_name}: {count}")

        lines.append(f"  边总数: {self._color(str(len(edges)), Colors.BLUE)}")
        lines.append(f"  连通分量: {self._color(str(analysis_result.get('component_count', 0)), Colors.BLUE)}")
        lines.append(f"  循环路径: {self._color(str(analysis_result.get('cycle_count', 0)), Colors.BLUE)}")

        # 缺口统计
        lines.append("")
        lines.append(self._bold("【缺口统计】"))
        lines.append("-" * 40)

        if not gaps:
            lines.append(f"  {self._color('✅ 未检测到信息缺口', Colors.GREEN)}")
        else:
            gap_count_by_type: Dict[str, int] = {}
            for gap in gaps:
                type_name = self.GAP_TYPE_NAMES.get(gap.gap_type, gap.gap_type.value)
                gap_count_by_type[type_name] = gap_count_by_type.get(type_name, 0) + 1

            lines.append(f"  缺口总数: {self._color(str(len(gaps)), Colors.WARNING)}")

            for type_name, count in sorted(gap_count_by_type.items()):
                lines.append(f"    - {type_name}: {count}")

            # 严重度分布
            severity_dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
            for gap in gaps:
                severity_dist[gap.severity] = severity_dist.get(gap.severity, 0) + 1

            lines.append(f"  严重度分布:")
            for sev in sorted(severity_dist.keys(), reverse=True):
                if severity_dist[sev] > 0:
                    stars = self._color("★" * sev + "☆" * (5 - sev), Colors.WARNING if sev >= 3 else Colors.GREEN)
                    lines.append(f"    {sev}级: {stars} ({severity_dist[sev]}个)")

        return "\n".join(lines)

    def generate_gap_detail(self, gaps: List[Gap],
                           explanations: Optional[List[Dict[str, Any]]] = None) -> str:
        """生成缺口详情"""
        lines = []

        lines.append("")
        lines.append(self._bold("【缺口详情】"))
        lines.append("-" * 40)

        if not gaps:
            lines.append(f"  {self._color('✅ 无缺口需处理', Colors.GREEN)}")
        else:
            # 如果没有提供解释，创建空解释
            if not explanations:
                explanations = [{} for _ in gaps]

            for i, (gap, exp) in enumerate(zip(gaps, explanations), 1):
                # 严重度颜色
                if gap.severity >= 4:
                    sev_color = Colors.RED
                elif gap.severity >= 3:
                    sev_color = Colors.WARNING
                else:
                    sev_color = Colors.GREEN

                stars = "★" * gap.severity + "☆" * (5 - gap.severity)

                type_name = self.GAP_TYPE_NAMES.get(gap.gap_type, gap.gap_type.value)
                gap_label = self._color(f"[{type_name}]", sev_color)
                severity_str = self._color(stars, sev_color)

                # 解释来源标记
                source_mark = ""
                if exp:
                    source = exp.get('source', '')
                    if source == 'llm':
                        source_mark = self._color(" [🤖AI解释]", Colors.CYAN)
                    elif source == 'rule_based':
                        source_mark = self._color(" [📋规则解释]", Colors.BLUE)

                lines.append(f"  {i}. {gap_label} {severity_str}{source_mark}")
                lines.append(f"     描述: {gap.description}")

                # 节点信息
                if gap.source_node_id:
                    lines.append(f"     源节点: {gap.source_node_id[:16]}...")
                if gap.target_node_id:
                    lines.append(f"     目标节点: {gap.target_node_id[:16]}...")

                # 解释信息
                reason = exp.get('reason', '') if exp else ''
                suggestion = exp.get('suggestion', '') if exp else ''
                if reason:
                    lines.append(f"     {self._color('可能原因:', Colors.CYAN)} {reason}")
                if suggestion:
                    lines.append(f"     {self._color('改进建议:', Colors.CYAN)} {suggestion}")

                lines.append("")

        return "\n".join(lines)

    def generate_node_timeline(self, nodes: List[Node]) -> str:
        """生成节点时序摘要"""
        lines = []

        lines.append("")
        lines.append(self._bold("【信息流时序】"))
        lines.append("-" * 40)

        # 按类型分组显示
        by_type: Dict[NodeType, List[Node]] = {}
        for node in nodes:
            if node.node_type not in by_type:
                by_type[node.node_type] = []
            by_type[node.node_type].append(node)

        # 按推荐顺序显示
        type_order = [NodeType.ADMISSION, NodeType.DIAGNOSIS, NodeType.ORDER,
                      NodeType.EXAM, NodeType.OPERATION, NodeType.MEDICINE,
                      NodeType.NURSING, NodeType.COURSE, NodeType.DISCHARGE]

        for node_type in type_order:
            if node_type in by_type and by_type[node_type]:
                type_name = self.NODE_TYPE_NAMES.get(node_type, node_type.value)
                count = len(by_type[node_type])
                nodes_preview = [n.content[:15] + "..." if len(n.content) > 15 else n.content
                                for n in by_type[node_type][:3]]
                lines.append(f"  {self._color(type_name, Colors.CYAN)} ({count}个): {', '.join(nodes_preview)}")

        return "\n".join(lines)

    def generate_to_file(self, nodes: List[Node], edges: List[Edge],
                         analysis_result: Dict[str, Any], gaps: List[Gap],
                         output_path: str,
                         explanations: Optional[List[Dict[str, Any]]] = None) -> None:
        """生成完整的文本报告并保存到文件"""
        sections = [
            self.generate_summary_header(),
            self.generate_stats_section(nodes, edges, analysis_result, gaps),
            self.generate_gap_detail(gaps, explanations),
            self.generate_node_timeline(nodes),
            "",
            self._color("=" * 60, Colors.CYAN),
            "报告生成完毕",
            self._color("=" * 60, Colors.CYAN),
        ]

        content = "\n".join(sections)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

    def generate_console_summary(self, nodes: List[Node], edges: List[Edge],
                                 analysis_result: Dict[str, Any], gaps: List[Gap],
                                 explanations: Optional[List[Dict[str, Any]]] = None) -> str:
        """生成控制台摘要（精简版）"""
        lines = []

        lines.append("")
        lines.append(self.generate_summary_header())
        lines.append(self.generate_stats_section(nodes, edges, analysis_result, gaps))
        lines.append(self.generate_gap_detail(gaps, explanations))

        return "\n".join(lines)


def run_pipeline(input_path: str, output_path: str,
                 format: str = 'html',
                 strict: bool = False,
                 verbose: bool = False,
                 use_llm: bool = False) -> Dict[str, Any]:
    """
    执行完整的分析管道

    Args:
        input_path: 输入病历文件/目录路径
        output_path: 输出报告路径
        format: 输出格式 ('html', 'json', 'text')
        strict: 是否启用严格模式
        verbose: 是否显示详细信息
        use_llm: 是否使用 LLM 生成解释（默认使用规则引擎）

    Returns:
        分析结果字典
    """
    if verbose:
        color_print("🔄 加载病历数据...", Colors.CYAN)

    # 1. 加载数据
    loader = Loader()
    try:
        records = loader.load_all(input_path)
        if not records:
            print("错误: 未找到有效的病历记录")
            sys.exit(1)
        if verbose:
            color_print(f"✅ 加载了 {len(records)} 条病历记录", Colors.GREEN)
    except Exception as e:
        print(f"错误: 加载数据失败 - {e}")
        sys.exit(1)

    # 2. 抽取节点
    if verbose:
        color_print("🔄 抽取信息流节点...", Colors.CYAN)

    node_extractor = NodeExtractor()
    nodes = node_extractor.extract_all(records)

    if not nodes:
        print("错误: 未能抽取到任何节点")
        sys.exit(1)

    if verbose:
        color_print(f"✅ 抽取了 {len(nodes)} 个节点", Colors.GREEN)

    # 3. 构建边
    if verbose:
        color_print("🔄 构建信息流边...", Colors.CYAN)

    edge_builder = EdgeBuilder()
    edges = edge_builder.build(nodes, records)

    if verbose:
        color_print(f"✅ 构建了 {len(edges)} 条边", Colors.GREEN)

    # 4. 拓扑分析
    if verbose:
        color_print("🔄 执行拓扑分析...", Colors.CYAN)

    graph_analyzer = GraphAnalyzer()
    analysis_result = graph_analyzer.analyze(nodes, edges)

    if verbose:
        color_print(f"✅ 拓扑分析完成", Colors.GREEN)
        color_print(f"   - 连通分量: {analysis_result.get('component_count', 0)}", Colors.BLUE)
        color_print(f"   - 循环路径: {analysis_result.get('cycle_count', 0)}", Colors.BLUE)
        color_print(f"   - 桥接边: {analysis_result.get('bridge_count', 0)}", Colors.BLUE)

    # 5. 缺口检测
    if verbose:
        mode_str = " (严格模式)" if strict else ""
        color_print(f"🔄 检测信息缺口{mode_str}...", Colors.CYAN)

    gap_detector = GapDetector(strict_mode=strict)
    gaps = gap_detector.detect(nodes, edges, analysis_result)

    if verbose:
        color_print(f"✅ 检测到 {len(gaps)} 个信息缺口", Colors.GREEN)

    # 5.5 生成缺口解释
    explanations = []
    if gaps:
        if verbose:
            llm_str = " (使用 LLM)" if use_llm else ""
            color_print(f"🔄 生成缺口解释{llm_str}...", Colors.CYAN)

        context = {'nodes': nodes, 'edges': edges, 'analysis': analysis_result}
        explainer_type = 'llm' if use_llm else 'rule'
        explanations = explain_gaps(gaps, context, explainer_type)

        if verbose:
            explained_count = len([e for e in explanations if e.get('reason')])
            color_print(f"✅ 生成了 {explained_count} 个缺口解释", Colors.GREEN)

    # 6. 生成可视化
    if verbose:
        color_print("🔄 生成可视化图表...", Colors.CYAN)

    try:
        image_paths = visualize_topology(
            graph_analyzer.graph,
            nodes,
            edges,
            gaps,
            output_path
        )
        if verbose:
            color_print(f"✅ 可视化图表已生成", Colors.GREEN)
    except Exception as e:
        if verbose:
            color_print(f"⚠️ 可视化生成失败: {e}", Colors.WARNING)
        image_paths = {}

    # 7. 生成报告
    if format == 'html':
        if verbose:
            color_print("🔄 生成 HTML 报告...", Colors.CYAN)

        output_file = Path(output_path) / 'report.html'
        generator = HTMLReportGenerator()
        generator.generate(nodes, edges, analysis_result, gaps, image_paths, str(output_file), explanations)

        if verbose:
            color_print(f"✅ HTML 报告已生成: {output_file}", Colors.GREEN)

    elif format == 'json':
        if verbose:
            color_print("🔄 生成 JSON 报告...", Colors.CYAN)

        output_file = Path(output_path) / 'report.json'
        result = {
            'nodes': [n.to_dict() for n in nodes],
            'edges': [e.to_dict() for e in edges],
            'analysis': analysis_result,
            'gaps': [g.to_dict() for g in gaps],
            'explanations': explanations
        }

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        if verbose:
            color_print(f"✅ JSON 报告已生成: {output_file}", Colors.GREEN)

    elif format == 'text':
        if verbose:
            color_print("🔄 生成文本摘要...", Colors.CYAN)

        output_file = Path(output_path) / 'report.txt'
        text_generator = TextSummaryGenerator(use_colors=False)
        text_generator.generate_to_file(nodes, edges, analysis_result, gaps, str(output_file), explanations)

        if verbose:
            color_print(f"✅ 文本摘要已生成: {output_file}", Colors.GREEN)

    # 返回结果
    return {
        'nodes': nodes,
        'edges': edges,
        'analysis': analysis_result,
        'gaps': gaps,
        'explanations': explanations,
        'image_paths': image_paths
    }


def generate_text_summary(nodes: List[Node], edges: List[Edge], gaps: List[Gap],
                          analysis_result: Dict[str, Any],
                          output_path: str,
                          explanations: Optional[List[Dict[str, Any]]] = None) -> None:
    """生成纯文本格式的摘要"""
    lines = []
    lines.append("=" * 60)
    lines.append("病历信息流拓扑分析报告")
    lines.append("=" * 60)
    lines.append("")

    # 摘要统计
    lines.append("【分析摘要】")
    lines.append(f"  节点总数: {len(nodes)}")
    lines.append(f"  边总数: {len([e for e in edges if hasattr(e, 'edge_type')])}")
    lines.append(f"  连通分量: {analysis_result.get('component_count', 0)}")
    lines.append(f"  循环路径: {analysis_result.get('cycle_count', 0)}")
    lines.append(f"  信息缺口: {len(gaps)}")
    lines.append("")

    # 缺口列表
    lines.append("【缺口详情】")
    if not gaps:
        lines.append("  ✅ 未检测到信息缺口")
    else:
        # 如果没有提供解释，创建空解释
        if not explanations:
            explanations = [{} for _ in gaps]

        for i, (gap, exp) in enumerate(zip(gaps, explanations), 1):
            severity_bar = "★" * gap.severity + "☆" * (5 - gap.severity)
            lines.append(f"  {i}. [{gap.gap_type.value}] {severity_bar}")
            lines.append(f"     描述: {gap.description}")
            lines.append(f"     源节点: {gap.source_node_id[:12]}...")
            if gap.target_node_id:
                lines.append(f"     目标节点: {gap.target_node_id[:12]}...")
            # 解释信息
            reason = exp.get('reason', '') if exp else ''
            suggestion = exp.get('suggestion', '') if exp else ''
            if reason:
                lines.append(f"     可能原因: {reason}")
            if suggestion:
                lines.append(f"     改进建议: {suggestion}")
            lines.append("")

    # 保存
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


class BatchProcessor:
    """批量处理：遍历目录下所有病历文件，生成各自独立的报告"""

    def __init__(self, strict: bool = False, verbose: bool = False, use_llm: bool = False):
        self.strict = strict
        self.verbose = verbose
        self.use_llm = use_llm
        self.results = []  # 保存每个文件的分析结果

    def process_file(self, file_path: Path, output_base: Path) -> Optional[Dict[str, Any]]:
        """处理单个文件，返回分析结果"""
        if self.verbose:
            color_print(f"  处理文件: {file_path.name}", Colors.CYAN)

        # 为每个文件创建单独的输出目录
        file_output_dir = output_base / file_path.stem

        try:
            result = run_pipeline(
                input_path=str(file_path),
                output_path=str(file_output_dir),
                format='html',
                strict=self.strict,
                verbose=False,  # 批量模式下不显示每个步骤的详情
                use_llm=self.use_llm
            )
            result['file_name'] = file_path.name
            result['file_path'] = str(file_path)
            result['output_dir'] = str(file_output_dir)
            result['success'] = True
            result['error'] = None
            return result
        except Exception as e:
            if self.verbose:
                color_print(f"    失败: {e}", Colors.WARNING)
            return {
                'file_name': file_path.name,
                'file_path': str(file_path),
                'output_dir': str(file_output_dir),
                'success': False,
                'error': str(e),
                'nodes': [],
                'edges': [],
                'gaps': [],
                'analysis': {}
            }

    def process_directory(self, input_dir: Path, output_dir: Path) -> List[Dict[str, Any]]:
        """处理目录下所有病历文件"""
        from .loader import Loader

        loader = Loader()
        supported_formats = {'.json', '.csv'}
        medical_files = []

        # 查找所有病历文件
        for file_path in input_dir.rglob('*'):
            if file_path.is_file() and file_path.suffix.lower() in supported_formats:
                medical_files.append(file_path)

        if self.verbose:
            color_print(f"找到 {len(medical_files)} 个病历文件", Colors.CYAN)

        self.results = []
        for file_path in sorted(medical_files):
            result = self.process_file(file_path, output_dir)
            if result:
                self.results.append(result)

        return self.results


class SummaryReportGenerator:
    """汇总报告生成器：生成批量处理的汇总报告"""

    # 节点类型中文映射
    NODE_TYPE_NAMES = {
        'ADMISSION': '入院记录',
        'DIAGNOSIS': '诊断',
        'ORDER': '医嘱',
        'OPERATION': '手术',
        'EXAM': '检查',
        'NURSING': '护理',
        'COURSE': '病程',
        'DISCHARGE': '出院',
        'MEDICINE': '用药',
        'OTHER': '其他',
    }

    # 缺口类型中文映射
    GAP_TYPE_NAMES = {
        'BLACK_HOLE': '信息黑洞',
        'DANGLING_START': '悬挂开头',
        'DANGLING_END': '悬挂结尾',
        'DISCONNECT': '因果断连',
        'ORPHAN': '孤立节点',
        'MISSING_REQUIRED': '必填节点缺失',
        'TEMPORAL_VIOLATION': '时序违规',
    }

    def __init__(self):
        self.results = []

    def generate_text_summary(self, results: List[Dict[str, Any]], output_path: str) -> None:
        """生成纯文本格式的汇总报告"""
        lines = []
        lines.append("=" * 70)
        lines.append("           病历信息流拓扑分析 - 批量处理汇总报告")
        lines.append("=" * 70)
        lines.append("")

        # 汇总统计
        total_files = len(results)
        success_files = sum(1 for r in results if r.get('success', False))
        failed_files = total_files - success_files
        total_nodes = sum(len(r.get('nodes', [])) for r in results)
        total_gaps = sum(len(r.get('gaps', [])) for r in results)

        lines.append("【汇总统计】")
        lines.append("-" * 50)
        lines.append(f"  总文件数: {total_files}")
        lines.append(f"  成功: {success_files}  失败: {failed_files}")
        lines.append(f"  节点总数: {total_nodes}")
        lines.append(f"  缺口总数: {total_gaps}")
        lines.append("")

        # 高风险病历排名
        lines.append("【高风险病历排名】（按缺口严重度加权）")
        lines.append("-" * 50)

        ranked = []
        for r in results:
            if r.get('success', False):
                gaps = r.get('gaps', [])
                # 计算加权严重度分数
                weighted_score = sum(g.severity * 2 for g in gaps)
                ranked.append({
                    'file_name': r['file_name'],
                    'gap_count': len(gaps),
                    'weighted_score': weighted_score,
                    'output_dir': r.get('output_dir', '')
                })

        ranked.sort(key=lambda x: x['weighted_score'], reverse=True)

        if ranked:
            for i, item in enumerate(ranked[:10], 1):
                risk_level = "🔴高" if item['weighted_score'] >= 10 else "🟡中" if item['weighted_score'] >= 5 else "🟢低"
                lines.append(f"  {i}. {risk_level} {item['file_name']}")
                lines.append(f"     缺口数: {item['gap_count']}  风险分: {item['weighted_score']}")
                lines.append(f"     报告: {item['output_dir']}/report.html")
        else:
            lines.append("  无成功处理的病历")
        lines.append("")

        # 各文件详情
        lines.append("【各文件详情】")
        lines.append("-" * 50)

        for i, r in enumerate(results, 1):
            status = "✅ 成功" if r.get('success', False) else f"❌ 失败: {r.get('error', '未知错误')}"
            lines.append(f"  {i}. {r['file_name']} - {status}")

            if r.get('success', False):
                gaps = r.get('gaps', [])
                nodes = r.get('nodes', [])
                lines.append(f"     节点: {len(nodes)}  缺口: {len(gaps)}")

                # 按类型统计缺口
                if gaps:
                    gap_by_type = {}
                    for g in gaps:
                        type_name = self.GAP_TYPE_NAMES.get(g.gap_type.value, g.gap_type.value)
                        gap_by_type[type_name] = gap_by_type.get(type_name, 0) + 1
                    type_str = ", ".join(f"{k}({v})" for k, v in gap_by_type.items())
                    lines.append(f"     缺口类型: {type_str}")
        lines.append("")

        # 保存
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

    def generate_html_summary(self, results: List[Dict[str, Any]], output_path: str) -> None:
        """生成HTML格式的汇总报告"""
        total_files = len(results)
        success_files = sum(1 for r in results if r.get('success', False))
        failed_files = total_files - success_files
        total_gaps = sum(len(r.get('gaps', [])) for r in results)

        # 计算高风险排名
        ranked = []
        for r in results:
            if r.get('success', False):
                gaps = r.get('gaps', [])
                weighted_score = sum(g.severity * 2 for g in gaps)
                ranked.append({
                    'file_name': r['file_name'],
                    'gap_count': len(gaps),
                    'weighted_score': weighted_score,
                    'output_dir': r.get('output_dir', ''),
                    'gaps': gaps
                })
        ranked.sort(key=lambda x: x['weighted_score'], reverse=True)

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>病历信息流分析 - 批量汇总报告</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Microsoft YaHei', sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
            padding: 20px;
        }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 40px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        h1 {{ text-align: center; color: #1a73e8; margin-bottom: 10px; }}
        .meta {{ text-align: center; color: #666; margin-bottom: 30px; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 15px; margin: 20px 0; }}
        .stat-card {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 10px; text-align: center; }}
        .stat-card.success {{ background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); }}
        .stat-card.warning {{ background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); }}
        .stat-value {{ font-size: 2.5em; font-weight: bold; }}
        .stat-label {{ font-size: 0.9em; opacity: 0.9; }}
        h2 {{ color: #333; border-bottom: 2px solid #1a73e8; padding-bottom: 10px; margin: 30px 0 20px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background: #f8f9fa; font-weight: 600; }}
        tr:hover {{ background: #f5f5f5; }}
        .rank-high {{ background: #ffebee; }}
        .rank-medium {{ background: #fff8e1; }}
        .rank-low {{ background: #e8f5e9; }}
        .badge {{ padding: 4px 8px; border-radius: 4px; font-size: 0.85em; }}
        .badge-danger {{ background: #d32f2f; color: white; }}
        .badge-warning {{ background: #f57c00; color: white; }}
        .badge-success {{ background: #4caf50; color: white; }}
        .file-link {{ color: #1976d2; text-decoration: none; }}
        .file-link:hover {{ text-decoration: underline; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 病历信息流拓扑分析 - 批量汇总报告</h1>
        <div class="meta">
            <p>生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-value">{total_files}</div>
                <div class="stat-label">总文件数</div>
            </div>
            <div class="stat-card success">
                <div class="stat-value">{success_files}</div>
                <div class="stat-label">成功</div>
            </div>
            <div class="stat-card warning">
                <div class="stat-value">{failed_files}</div>
                <div class="stat-label">失败</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{total_gaps}</div>
                <div class="stat-label">缺口总数</div>
            </div>
        </div>

        <h2>🚨 高风险病历排名</h2>
        <table>
            <thead>
                <tr>
                    <th>排名</th>
                    <th>文件名</th>
                    <th>缺口数</th>
                    <th>风险评分</th>
                    <th>风险等级</th>
                    <th>报告链接</th>
                </tr>
            </thead>
            <tbody>
"""

        for i, item in enumerate(ranked[:10], 1):
            risk_class = "rank-high" if item['weighted_score'] >= 10 else "rank-medium" if item['weighted_score'] >= 5 else "rank-low"
            badge_class = "badge-danger" if item['weighted_score'] >= 10 else "badge-warning" if item['weighted_score'] >= 5 else "badge-success"
            risk_text = "高风险" if item['weighted_score'] >= 10 else "中风险" if item['weighted_score'] >= 5 else "低风险"
            report_link = f"{item['output_dir']}/report.html"

            html += f"""
                <tr class="{risk_class}">
                    <td>{i}</td>
                    <td>{item['file_name']}</td>
                    <td>{item['gap_count']}</td>
                    <td>{item['weighted_score']}</td>
                    <td><span class="badge {badge_class}">{risk_text}</span></td>
                    <td><a href="{report_link}" class="file-link" target="_blank">查看报告</a></td>
                </tr>
"""

        html += """            </tbody>
        </table>

        <h2>📋 所有文件详情</h2>
        <table>
            <thead>
                <tr>
                    <th>#</th>
                    <th>文件名</th>
                    <th>状态</th>
                    <th>节点数</th>
                    <th>缺口数</th>
                    <th>缺口类型</th>
                    <th>报告</th>
                </tr>
            </thead>
            <tbody>
"""

        for i, r in enumerate(results, 1):
            status = "✅ 成功" if r.get('success', False) else "❌ 失败"
            nodes_count = len(r.get('nodes', [])) if r.get('success', False) else "-"
            gaps_count = len(r.get('gaps', [])) if r.get('success', False) else "-"

            gap_types = ""
            if r.get('success', False) and r.get('gaps'):
                gap_by_type = {}
                for g in r.get('gaps', []):
                    type_name = g.gap_type.value
                    gap_by_type[type_name] = gap_by_type.get(type_name, 0) + 1
                gap_types = ", ".join(f"{k}({v})" for k, v in gap_by_type.items())

            report_link = f"{r.get('output_dir', '')}/report.html" if r.get('success', False) else "-"
            link_html = f'<a href="{report_link}" class="file-link" target="_blank">查看</a>' if r.get('success', False) else "-"

            html += f"""
                <tr>
                    <td>{i}</td>
                    <td>{r['file_name']}</td>
                    <td>{status}</td>
                    <td>{nodes_count}</td>
                    <td>{gaps_count}</td>
                    <td>{gap_types}</td>
                    <td>{link_html}</td>
                </tr>
"""

        html += """            </tbody>
        </table>

        <div style="text-align: center; margin-top: 40px; color: #999; font-size: 0.9em;">
            <p>本报告由 EMR-Info-Topology-Mapper 自动生成</p>
        </div>
    </div>
</body>
</html>
"""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)


def run_batch_pipeline(input_dir: str, output_dir: str,
                       strict: bool = False,
                       verbose: bool = False,
                       batch_summary_format: str = 'html',
                       use_llm: bool = False) -> List[Dict[str, Any]]:
    """
    执行批量处理管道

    Args:
        input_dir: 输入病历目录
        output_dir: 输出报告目录
        strict: 是否启用严格模式
        verbose: 是否显示详细信息
        batch_summary_format: 汇总报告格式 ('html', 'text')
        use_llm: 是否使用 LLM 生成解释

    Returns:
        每个文件的分析结果列表
    """
    from pathlib import Path

    input_path = Path(input_dir)
    output_path = Path(output_dir)

    if not input_path.is_dir():
        raise ValueError(f"输入路径不是目录: {input_dir}")

    if verbose:
        color_print(f"🔄 开始批量处理目录: {input_dir}", Colors.CYAN)
        color_print(f"   输出目录: {output_dir}", Colors.BLUE)

    # 创建批量处理器
    processor = BatchProcessor(strict=strict, verbose=verbose, use_llm=use_llm)

    # 处理所有文件
    results = processor.process_directory(input_path, output_path)

    # 生成汇总报告
    summary_dir = output_path / '_summary'
    summary_dir.mkdir(parents=True, exist_ok=True)

    summary_gen = SummaryReportGenerator()
    summary_gen.results = results

    if batch_summary_format == 'html':
        summary_file = summary_dir / 'batch_summary.html'
        summary_gen.generate_html_summary(results, str(summary_file))
        if verbose:
            color_print(f"✅ 汇总报告已生成: {summary_file}", Colors.GREEN)
    else:
        summary_file = summary_dir / 'batch_summary.txt'
        summary_gen.generate_text_summary(results, str(summary_file))
        if verbose:
            color_print(f"✅ 汇总报告已生成: {summary_file}", Colors.GREEN)

    # 打印汇总信息
    success_count = sum(1 for r in results if r.get('success', False))
    total_gaps = sum(len(r.get('gaps', [])) for r in results)

    if verbose:
        color_print(f"", Colors.CYAN)
        color_print(f"批量处理完成", Colors.GREEN)
        color_print(f"  成功: {success_count}/{len(results)}", Colors.GREEN)
        color_print(f"  总缺口: {total_gaps}", Colors.WARNING)
        color_print(f"  汇总报告: {summary_file}", Colors.BLUE)

    return results


def print_info() -> None:
    """显示帮助信息"""
    info = """
╔══════════════════════════════════════════════════════════════╗
║         EMR-Info-Topology-Mapper 病历信息流拓扑分析工具         ║
╠══════════════════════════════════════════════════════════════╣
║  功能：将病历 JSON/CSV 转化为有向图，检测信息流缺口            ║
║                                                              ║
║  支持的输入格式:                                              ║
║    - JSON: 单文件或包含 records 数组的对象                    ║
║    - CSV: 包含 patient_id, record_type, content, timestamp   ║
║                                                              ║
║  支持的记录类型:                                              ║
║    admission(入院), diagnosis(诊断), order(医嘱)             ║
║    operation(手术), exam(检查), nursing(护理)                 ║
║    course(病程), discharge(出院)                             ║
║                                                              ║
║  缺口类型:                                                   ║
║    BLACK_HOLE: 信息黑洞 (有病嘱无执行记录)                    ║
║    DANGLING_START/END: 悬挂节点                              ║
║    DISCONNECT: 因果链断连                                    ║
║    ORPHAN: 孤立节点                                          ║
║                                                              ║
║  使用示例:                                                   ║
║    python -m src.cli --input data/sample.json --output out   ║
║    python -m src.cli -i data/ -o out --format json            ║
║    python -m src.cli -i data/ -o out --strict                ║
╚══════════════════════════════════════════════════════════════╝
    """
    print(info)


def main():
    """主入口"""
    parser = argparse.ArgumentParser(
        description='EMR-Info-Topology-Mapper: 病历信息流拓扑分析工具',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        '--input', '-i',
        required=False,
        help='输入病历文件(.json/.csv)或目录路径'
    )

    parser.add_argument(
        '--output', '-o',
        default='./output',
        help='输出报告目录路径 (默认: ./output)'
    )

    parser.add_argument(
        '--format', '-f',
        choices=['html', 'json', 'text'],
        default='html',
        help='输出报告格式 (默认: html)'
    )

    parser.add_argument(
        '--strict',
        action='store_true',
        help='启用严格模式：额外检查必填节点和时序合理性'
    )

    parser.add_argument(
        '--info',
        action='store_true',
        help='显示帮助信息和支持的格式'
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='显示详细执行信息'
    )

    parser.add_argument(
        '--batch-summary',
        choices=['html', 'text'],
        default='html',
        help='批量处理时汇总报告格式 (默认: html)'
    )

    parser.add_argument(
        '--llm',
        action='store_true',
        help='使用 LLM（需配置 ANTHROPIC_API_KEY 环境变量）生成缺口解释，默认使用规则引擎'
    )

    args = parser.parse_args()

    if args.info:
        print_info()
        return

    # 验证 --input 在非 info 模式下必须提供
    if not args.input:
        parser.error('以下参数是必需的: --input/-i (当不使用 --info 时)')

    # 判断是目录还是文件，使用不同的处理模式
    input_path = Path(args.input)

    # 执行分析
    try:
        # 如果输入是目录，使用批量处理模式
        if input_path.is_dir():
            results = run_batch_pipeline(
                input_dir=str(input_path),
                output_dir=args.output,
                strict=args.strict,
                verbose=args.verbose,
                batch_summary_format=args.batch_summary,
                use_llm=args.llm
            )

            # 打印汇总信息
            success_count = sum(1 for r in results if r.get('success', False))
            total_gaps = sum(len(r.get('gaps', [])) for r in results)

            print("")
            color_print("=" * 60, Colors.CYAN)
            color_print("         批量处理完成", Colors.GREEN)
            color_print("=" * 60, Colors.CYAN)
            print(f"  成功: {success_count}/{len(results)}")
            print(f"  总缺口: {total_gaps}")
            print(f"  输出目录: {args.output}")
            print(f"  汇总报告: {args.output}/_summary/batch_summary.{args.batch_summary}")
        else:
            # 单文件处理
            result = run_pipeline(
                input_path=str(input_path),
                output_path=args.output,
                format=args.format,
                strict=args.strict,
                verbose=args.verbose,
                use_llm=args.llm
            )

            # 使用 TextSummaryGenerator 打印控制台摘要
            text_generator = TextSummaryGenerator(use_colors=True)
            console_output = text_generator.generate_console_summary(
                result['nodes'],
                result['edges'],
                result['analysis'],
                result['gaps'],
                result.get('explanations')
            )
            print(console_output)

            print("")
            color_print(f"  输出目录: {args.output}", Colors.BLUE)

            if args.format == 'html':
                color_print(f"  报告文件: {args.output}/report.html", Colors.BLUE)
            elif args.format == 'json':
                color_print(f"  报告文件: {args.output}/report.json", Colors.BLUE)
            elif args.format == 'text':
                color_print(f"  报告文件: {args.output}/report.txt", Colors.BLUE)

    except Exception as e:
        color_print(f"错误: {e}", Colors.RED)
        sys.exit(1)


if __name__ == '__main__':
    main()
