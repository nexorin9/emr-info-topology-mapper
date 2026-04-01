"""
测试图分析模块 graph_analyzer.py
"""
import pytest
import sys
import os

# Add src to path for package-style imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.graph_analyzer import (
    GraphAnalyzer,
    analyze_topology
)
from src.node_extractor import Node, NodeType
from src.edge_builder import Edge, EdgeType


class TestGraphAnalyzerBuildGraph:
    """测试图构建功能"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_build_graph_empty(self):
        """测试空图构建"""
        graph = self.analyzer.build_graph([], [])
        assert graph is not None
        assert len(graph.nodes()) == 0
        assert len(graph.edges()) == 0

    def test_build_graph_with_nodes(self):
        """测试仅节点构建"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "肺炎", "2024-03-15", "P001"),
        ]
        graph = self.analyzer.build_graph(nodes, [])
        assert len(graph.nodes()) == 2
        assert "n1" in graph.nodes()
        assert "n2" in graph.nodes()

    def test_build_graph_with_edges(self):
        """测试节点和边构建"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "肺炎", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "时序")
        ]
        graph = self.analyzer.build_graph(nodes, edges)
        assert len(graph.nodes()) == 2
        assert len(graph.edges()) == 1
        assert graph.has_edge("n1", "n2")

    def test_build_graph_node_attributes(self):
        """测试节点属性正确设置"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
        ]
        graph = self.analyzer.build_graph(nodes, [])
        assert graph.nodes["n1"]["node_type"] == "入院"
        assert graph.nodes["n1"]["content"] == "入院"
        assert graph.nodes["n1"]["timestamp"] == "2024-03-15"
        assert graph.nodes["n1"]["patient_id"] == "P001"

    def test_build_graph_edge_attributes(self):
        """测试边属性正确设置"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "肺炎", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.CAUSAL, 2.0, "因果关系")
        ]
        graph = self.analyzer.build_graph(nodes, edges)
        edge_data = graph.edges["n1", "n2"]
        assert edge_data["edge_type"] == "因果"
        assert edge_data["weight"] == 2.0
        assert edge_data["description"] == "因果关系"


class TestFindConnectedComponents:
    """测试连通分量检测"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_connected_components_empty(self):
        """测试空图的连通分量"""
        self.analyzer.build_graph([], [])
        components = self.analyzer.find_connected_components()
        assert components == []

    def test_single_node_component(self):
        """测试单节点的连通分量"""
        nodes = [Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001")]
        self.analyzer.build_graph(nodes, [])
        components = self.analyzer.find_connected_components()
        assert len(components) == 1
        assert "n1" in components[0]

    def test_multiple_disconnected_components(self):
        """测试多个不相连的连通分量"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院1", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断1", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P002"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "时序")
        ]
        self.analyzer.build_graph(nodes, edges)
        components = self.analyzer.find_connected_components()
        assert len(components) == 2  # n1-n2一个，n3一个

    def test_single_connected_component(self):
        """测试单个连通分量（所有节点连通）"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "时序1"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "时序2"),
        ]
        self.analyzer.build_graph(nodes, edges)
        components = self.analyzer.find_connected_components()
        assert len(components) == 1


class TestDetectCycles:
    """测试环检测"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_no_cycles(self):
        """测试无环情况"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "时序")
        ]
        self.analyzer.build_graph(nodes, edges)
        cycles = self.analyzer.detect_cycles()
        assert cycles == []

    def test_simple_cycle(self):
        """测试简单环：A->B->C->A"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.ORDER, "医嘱", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "2->3"),
            Edge("n3", "n1", EdgeType.TEMPORAL, 1.0, "3->1 形成环"),
        ]
        self.analyzer.build_graph(nodes, edges)
        cycles = self.analyzer.detect_cycles()
        assert len(cycles) > 0

    def test_self_loop_excluded(self):
        """测试自环被排除"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n1", EdgeType.TEMPORAL, 1.0, "自环")
        ]
        self.analyzer.build_graph(nodes, edges)
        cycles = self.analyzer.detect_cycles()
        # 自环长度=1，不符合len>=2的条件
        assert cycles == []


class TestFindBridges:
    """测试桥接边检测"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_no_bridges(self):
        """测试无桥接边情况"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "2->3"),
            Edge("n1", "n3", EdgeType.TEMPORAL, 1.0, "1->3 额外路径"),
        ]
        self.analyzer.build_graph(nodes, edges)
        bridges = self.analyzer.find_bridges()
        # 有替代路径时，没有边是桥
        assert bridges == []

    def test_has_bridge(self):
        """测试存在桥接边"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "2->3"),
        ]
        self.analyzer.build_graph(nodes, edges)
        bridges = self.analyzer.find_bridges()
        assert len(bridges) == 2  # n1->n2 和 n2->n3 都是桥


class TestFindDanglingNodes:
    """测试悬挂节点检测"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_linear_chain_has_dangling(self):
        """测试线性链必有悬挂节点（首尾是dangling）"""
        # 在信息流图中，链的首节点（只有出边）和尾节点（只有入边）本身就是悬挂节点
        # 这是信息流拓扑分析的正常结果，不代表数据有问题
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "2->3"),
        ]
        self.analyzer.build_graph(nodes, edges)
        dangling = self.analyzer.find_dangling_nodes()
        # 线性链首节点只有出边，尾节点只有入边，都是悬挂节点
        assert "n1" in dangling['only_out']
        assert "n3" in dangling['only_in']

    def test_dangling_only_in(self):
        """测试只有入边的悬挂节点（悬空结尾）"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
        ]
        self.analyzer.build_graph(nodes, edges)
        dangling = self.analyzer.find_dangling_nodes()
        assert "n1" not in dangling['only_in']  # n1有出边
        assert "n2" in dangling['only_in']  # n2只有入边没有出边

    def test_dangling_only_out(self):
        """测试只有出边的悬挂节点（悬空开头）"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
        ]
        self.analyzer.build_graph(nodes, edges)
        dangling = self.analyzer.find_dangling_nodes()
        assert "n1" in dangling['only_out']  # n1只有出边没有入边
        assert "n2" not in dangling['only_out']

    def test_dangling_both_directions(self):
        """测试既有only_in也有only_out"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            # n1只有出边，n2只有入边，n3孤立（无任何边）
        ]
        self.analyzer.build_graph(nodes, edges)
        dangling = self.analyzer.find_dangling_nodes()
        assert "n1" in dangling['only_out']  # n1只有出边
        assert "n2" in dangling['only_in']   # n2只有入边
        # n3是孤立节点，不是悬挂节点
        isolated = self.analyzer.find_isolated_nodes()
        assert "n3" in isolated


class TestFindIsolatedNodes:
    """测试孤立节点检测"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_no_isolated(self):
        """测试无孤立节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2")
        ]
        self.analyzer.build_graph(nodes, edges)
        isolated = self.analyzer.find_isolated_nodes()
        assert isolated == []

    def test_has_isolated(self):
        """测试存在孤立节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.ORDER, "医嘱", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            # n3是孤立节点
        ]
        self.analyzer.build_graph(nodes, edges)
        isolated = self.analyzer.find_isolated_nodes()
        assert "n3" in isolated
        assert len(isolated) == 1


class TestFindShortestPath:
    """测试最短路径查找"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_shortest_path_exists(self):
        """测试最短路径存在"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.ORDER, "医嘱", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "2->3"),
        ]
        self.analyzer.build_graph(nodes, edges)
        path = self.analyzer.find_shortest_path("n1", "n3")
        assert path == ["n1", "n2", "n3"]

    def test_shortest_path_not_exists(self):
        """测试最短路径不存在"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P002"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
        ]
        self.analyzer.build_graph(nodes, edges)
        path = self.analyzer.find_shortest_path("n1", "n3")
        assert path is None

    def test_shortest_path_self(self):
        """测试到自身的路径"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
        ]
        edges = []
        self.analyzer.build_graph(nodes, edges)
        path = self.analyzer.find_shortest_path("n1", "n1")
        assert path == ["n1"]


class TestGetNodeInfo:
    """测试获取节点信息"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_get_node_info_exists(self):
        """测试获取存在的节点信息"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
        ]
        edges = []
        self.analyzer.build_graph(nodes, edges)
        info = self.analyzer.get_node_info("n1")
        assert info is not None
        assert info['node_id'] == "n1"
        assert info['node_type'] == "入院"
        assert info['content'] == "入院"
        assert info['in_degree'] == 0
        assert info['out_degree'] == 0

    def test_get_node_info_not_exists(self):
        """测试获取不存在的节点信息"""
        self.analyzer.build_graph([], [])
        info = self.analyzer.get_node_info("nonexistent")
        assert info is None

    def test_get_node_info_with_edges(self):
        """测试带边节点的度数信息"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
        ]
        self.analyzer.build_graph(nodes, edges)
        info1 = self.analyzer.get_node_info("n1")
        info2 = self.analyzer.get_node_info("n2")
        assert info1['in_degree'] == 0
        assert info1['out_degree'] == 1
        assert info2['in_degree'] == 1
        assert info2['out_degree'] == 0


class TestAnalyze:
    """测试完整拓扑分析"""

    def setup_method(self):
        self.analyzer = GraphAnalyzer()

    def test_analyze_complete(self):
        """测试完整分析返回所有指标"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "2->3"),
        ]
        result = self.analyzer.analyze(nodes, edges)

        assert result['node_count'] == 3
        assert result['edge_count'] == 2
        assert result['component_count'] == 1  # 全部连通
        assert result['cycle_count'] == 0  # 无环
        assert result['bridge_count'] == 2  # 都是桥
        assert result['dangling_count'] == 2  # n1 only_out, n3 only_in
        assert result['isolated_count'] == 0

    def test_analyze_with_isolated(self):
        """测试含孤立节点的分析"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.ORDER, "医嘱", "2024-03-15", "P001"),  # 孤立
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
        ]
        result = self.analyzer.analyze(nodes, edges)

        assert result['node_count'] == 3
        assert result['isolated_count'] == 1
        assert result['isolated_nodes'] == ["n3"]

    def test_analyze_with_cycles(self):
        """测试含环的分析"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.ORDER, "医嘱", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
            Edge("n2", "n3", EdgeType.TEMPORAL, 1.0, "2->3"),
            Edge("n3", "n1", EdgeType.TEMPORAL, 1.0, "3->1"),
        ]
        result = self.analyzer.analyze(nodes, edges)

        assert result['cycle_count'] > 0
        assert len(result['cycles']) > 0


class TestAnalyzeTopologyFunction:
    """测试便捷函数"""

    def test_analyze_topology_function(self):
        """测试analyze_topology便捷函数"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL, 1.0, "1->2"),
        ]
        result = analyze_topology(nodes, edges)

        assert result['node_count'] == 2
        assert result['edge_count'] == 1
        assert result['component_count'] == 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])