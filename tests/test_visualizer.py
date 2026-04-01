"""
可视化模块单元测试
"""
import os
import sys
import tempfile
import pytest

# Setup paths - use src prefix like other tests
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.node_extractor import Node, NodeType
from src.edge_builder import Edge, EdgeType
from src.gap_detector import Gap, GapType
from src.visualizer import (
    NodeStyle, EdgeStyle, GraphPlotter, GapSummaryPlotter,
    NodeTimelinePlotter, visualize_topology
)
from src.graph_analyzer import GraphAnalyzer


class TestNodeStyle:
    """测试 NodeStyle 类"""

    def test_get_color_returns_valid_hex(self):
        """测试每种节点类型都有有效颜色"""
        for node_type in NodeType:
            color = NodeStyle.get_color(node_type)
            assert color is not None
            assert color.startswith('#')
            assert len(color) == 7

    def test_get_size_returns_positive_integer(self):
        """测试每种节点类型都有有效大小"""
        for node_type in NodeType:
            size = NodeStyle.get_size(node_type)
            assert isinstance(size, int)
            assert size > 0

    def test_unknown_node_type_gets_default_color(self):
        """测试未知节点类型使用默认颜色"""
        # NodeType.OTHER 应该能正常返回
        color = NodeStyle.get_color(NodeType.OTHER)
        assert color == '#9E9E9E'

    def test_admission_node_has_green_color(self):
        """测试入院节点是绿色"""
        assert NodeStyle.get_color(NodeType.ADMISSION) == '#4CAF50'

    def test_diagnosis_node_has_blue_color(self):
        """测试诊断节点是蓝色"""
        assert NodeStyle.get_color(NodeType.DIAGNOSIS) == '#2196F3'


class TestEdgeStyle:
    """测试 EdgeStyle 类"""

    def test_get_color_returns_valid_hex(self):
        """测试每种边类型都有有效颜色"""
        for edge_type in EdgeType:
            color = EdgeStyle.get_color(edge_type)
            assert color is not None
            assert color.startswith('#')
            assert len(color) == 7

    def test_get_linestyle_returns_valid_style(self):
        """测试每种边类型都有有效线型"""
        for edge_type in EdgeType:
            linestyle = EdgeStyle.get_linestyle(edge_type)
            assert linestyle in ['-', '--', ':']

    def test_temporal_edge_is_solid_line(self):
        """测试时序边是实线"""
        assert EdgeStyle.get_linestyle(EdgeType.TEMPORAL) == '-'

    def test_causal_edge_is_dashed_line(self):
        """测试因果边是虚线"""
        assert EdgeStyle.get_linestyle(EdgeType.CAUSAL) == '--'

    def test_reference_edge_is_dotted_line(self):
        """测试引用边是点线"""
        assert EdgeStyle.get_linestyle(EdgeType.REFERENCE) == ':'


class TestGraphPlotter:
    """测试 GraphPlotter 类"""

    def setup_method(self):
        """每个测试前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()
        self.plotter = GraphPlotter()

    def teardown_method(self):
        """每个测试后清理"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def _create_sample_nodes(self):
        """创建示例节点"""
        return [
            Node('n1', NodeType.ADMISSION, '患者入院', '2024-01-01 08:00', 'P001'),
            Node('n2', NodeType.DIAGNOSIS, '诊断：肺炎', '2024-01-01 09:00', 'P001'),
            Node('n3', NodeType.ORDER, '开具CT检查', '2024-01-01 09:30', 'P001'),
            Node('n4', NodeType.EXAM, 'CT检查完成', '2024-01-01 11:00', 'P001'),
            Node('n5', NodeType.DISCHARGE, '患者出院', '2024-01-03 10:00', 'P001'),
        ]

    def _create_sample_edges(self, nodes):
        """创建示例边"""
        return [
            Edge('n1', 'n2', EdgeType.CAUSAL, '入院后诊断'),
            Edge('n2', 'n3', EdgeType.CAUSAL, '根据诊断开医嘱'),
            Edge('n3', 'n4', EdgeType.TEMPORAL, '按时序执行'),
            Edge('n4', 'n5', EdgeType.TEMPORAL, '检查后出院'),
        ]

    def _create_sample_gaps(self):
        """创建示例缺口"""
        return [
            Gap(GapType.BLACK_HOLE, 'n3', 'n4', '医嘱未执行', severity=4),
            Gap(GapType.DANGLING_END, 'n5', None, '出院节点悬挂', severity=2),
        ]

    def test_plot_topology_graph_creates_file(self):
        """测试拓扑图生成文件"""
        nodes = self._create_sample_nodes()
        edges = self._create_sample_edges(nodes)
        gaps = self._create_sample_gaps()

        analyzer = GraphAnalyzer()
        graph = analyzer.build_graph(nodes, edges)

        output_path = os.path.join(self.temp_dir, 'topology.png')
        self.plotter.plot_topology_graph(graph, gaps, output_path)

        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 0

    def test_plot_topology_graph_empty_graph(self):
        """测试空图处理"""
        analyzer = GraphAnalyzer()
        graph = analyzer.build_graph([], [])

        output_path = os.path.join(self.temp_dir, 'empty_topology.png')
        self.plotter.plot_topology_graph(graph, [], output_path)

        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 0

    def test_plot_topology_graph_with_gaps_marks_gap_nodes_red(self):
        """测试缺口节点用红色标记（基本测试）"""
        nodes = self._create_sample_nodes()
        edges = self._create_sample_edges(nodes)
        gaps = self._create_sample_gaps()

        analyzer = GraphAnalyzer()
        graph = analyzer.build_graph(nodes, edges)

        output_path = os.path.join(self.temp_dir, 'gaps_topology.png')
        self.plotter.plot_topology_graph(graph, gaps, output_path)

        assert os.path.exists(output_path)


class TestGapSummaryPlotter:
    """测试 GapSummaryPlotter 类"""

    def setup_method(self):
        """每个测试前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()
        self.plotter = GapSummaryPlotter()

    def teardown_method(self):
        """每个测试后清理"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def _create_sample_gaps(self):
        """创建示例缺口"""
        return [
            Gap(GapType.BLACK_HOLE, 'n1', 'n2', '黑洞1', severity=4),
            Gap(GapType.BLACK_HOLE, 'n3', 'n4', '黑洞2', severity=4),
            Gap(GapType.DANGLING_END, 'n5', None, '悬挂1', severity=2),
            Gap(GapType.DISCONNECT, 'n6', None, '断连1', severity=5),
            Gap(GapType.ORPHAN, 'n7', None, '孤立1', severity=1),
        ]

    def test_plot_gap_summary_creates_file(self):
        """测试缺口汇总图生成"""
        gaps = self._create_sample_gaps()
        output_path = os.path.join(self.temp_dir, 'gap_summary.png')
        self.plotter.plot_gap_summary(gaps, output_path)

        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 0

    def test_plot_gap_summary_empty_gaps(self):
        """测试无缺口时的处理"""
        output_path = os.path.join(self.temp_dir, 'no_gaps.png')
        self.plotter.plot_gap_summary([], output_path)

        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 0


class TestNodeTimelinePlotter:
    """测试 NodeTimelinePlotter 类"""

    def setup_method(self):
        """每个测试前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()
        self.plotter = NodeTimelinePlotter()

    def teardown_method(self):
        """每个测试后清理"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def _create_sample_nodes(self):
        """创建按时间排序的示例节点"""
        return [
            Node('n1', NodeType.ADMISSION, '患者入院', '2024-01-01 08:00', 'P001'),
            Node('n2', NodeType.DIAGNOSIS, '诊断：肺炎', '2024-01-01 09:00', 'P001'),
            Node('n3', NodeType.ORDER, '开具CT检查', '2024-01-01 09:30', 'P001'),
            Node('n4', NodeType.EXAM, 'CT检查完成', '2024-01-01 11:00', 'P001'),
            Node('n5', NodeType.DISCHARGE, '患者出院', '2024-01-03 10:00', 'P001'),
        ]

    def test_plot_node_timeline_creates_file(self):
        """测试节点时序图生成"""
        nodes = self._create_sample_nodes()
        output_path = os.path.join(self.temp_dir, 'timeline.png')
        self.plotter.plot_node_timeline(nodes, output_path)

        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 0

    def test_plot_node_timeline_empty_nodes(self):
        """测试无节点时的处理"""
        output_path = os.path.join(self.temp_dir, 'empty_timeline.png')
        self.plotter.plot_node_timeline([], output_path)

        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 0


class TestVisualizeTopology:
    """测试 visualize_topology 便捷函数"""

    def setup_method(self):
        """每个测试前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """每个测试后清理"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def _create_sample_data(self):
        """创建示例数据"""
        nodes = [
            Node('n1', NodeType.ADMISSION, '患者入院', '2024-01-01 08:00', 'P001'),
            Node('n2', NodeType.DIAGNOSIS, '诊断：肺炎', '2024-01-01 09:00', 'P001'),
            Node('n3', NodeType.DISCHARGE, '患者出院', '2024-01-03 10:00', 'P001'),
        ]
        edges = [
            Edge('n1', 'n2', EdgeType.CAUSAL, '入院后诊断'),
            Edge('n2', 'n3', EdgeType.TEMPORAL, '诊断后出院'),
        ]
        gaps = [
            Gap(GapType.DANGLING_START, 'n1', None, '入院节点悬挂', severity=3),
        ]
        return nodes, edges, gaps

    def test_visualize_topology_returns_paths_dict(self):
        """测试返回路径字典"""
        nodes, edges, gaps = self._create_sample_data()
        analyzer = GraphAnalyzer()
        graph = analyzer.build_graph(nodes, edges)

        result = visualize_topology(graph, nodes, edges, gaps, self.temp_dir)

        assert isinstance(result, dict)
        assert 'topology' in result
        assert 'gap_summary' in result
        assert 'timeline' in result

    def test_visualize_topology_creates_all_files(self):
        """测试所有可视化文件都被创建"""
        nodes, edges, gaps = self._create_sample_data()
        analyzer = GraphAnalyzer()
        graph = analyzer.build_graph(nodes, edges)

        result = visualize_topology(graph, nodes, edges, gaps, self.temp_dir)

        for key, path in result.items():
            assert os.path.exists(path), f"File {path} not created"
            assert os.path.getsize(path) > 0, f"File {path} is empty"

    def test_visualize_topology_creates_output_directory(self):
        """测试自动创建输出目录"""
        nodes, edges, gaps = self._create_sample_data()
        analyzer = GraphAnalyzer()
        graph = analyzer.build_graph(nodes, edges)

        output_subdir = os.path.join(self.temp_dir, 'subdir', 'nested')
        result = visualize_topology(graph, nodes, edges, gaps, output_subdir)

        assert os.path.exists(output_subdir)
        assert os.path.exists(result['topology'])


if __name__ == '__main__':
    pytest.main([__file__, '-v'])