"""
图分析模块 - 使用 NetworkX 构建有向图，实现拓扑分析
"""
import networkx as nx
from typing import Dict, List, Any, Set, Optional, Tuple

from .node_extractor import Node, NodeType
from .edge_builder import Edge, EdgeType


class GraphAnalyzer:
    """拓扑分析器"""

    def __init__(self):
        self.graph: Optional[nx.DiGraph] = None
        self.nodes: List[Node] = []
        self.edges: List[Edge] = []

    def build_graph(self, nodes: List[Node], edges: List[Edge]) -> nx.DiGraph:
        """
        使用 networkx.DiGraph() 构建有向图

        Args:
            nodes: 节点列表
            edges: 边列表

        Returns:
            NetworkX 有向图
        """
        self.nodes = nodes
        self.edges = edges
        self.graph = nx.DiGraph()

        # 添加节点
        for node in nodes:
            self.graph.add_node(
                node.node_id,
                node_type=node.node_type.value,
                content=node.content,
                timestamp=node.timestamp,
                patient_id=node.patient_id
            )

        # 添加边
        for edge in edges:
            self.graph.add_edge(
                edge.source_id,
                edge.target_id,
                edge_type=edge.edge_type.value,
                weight=edge.weight,
                description=edge.description
            )

        return self.graph

    def find_connected_components(self) -> List[List[str]]:
        """
        找出所有连通分量（使用无向图视角）

        Returns:
            连通分量列表，每个分量是节点ID列表
        """
        if self.graph is None:
            return []

        # 使用无向图检测连通分量
        undirected = self.graph.to_undirected()
        components = list(nx.connected_components(undirected))
        return [list(component) for component in components]

    def detect_cycles(self) -> List[List[str]]:
        """
        检测环（同一节点被重复访问的路径）

        Returns:
            环列表，每个环是节点ID列表
        """
        if self.graph is None:
            return []

        cycles = []
        try:
            # 找出所有基本环
            for cycle in nx.simple_cycles(self.graph):
                if len(cycle) >= 2:  # 排除自环
                    cycles.append(cycle)
        except Exception:
            pass

        return cycles

    def find_bridges(self) -> List[Tuple[str, str]]:
        """
        找出桥接边（删除后图不连通的边）

        Returns:
            桥接边列表 [(source_id, target_id)]
        """
        if self.graph is None:
            return []

        bridges = []
        try:
            # 使用无向图找桥
            undirected = self.graph.to_undirected()
            for edge in nx.bridges(undirected):
                # 转换回有向边
                if self.graph.has_edge(edge[0], edge[1]):
                    bridges.append((edge[0], edge[1]))
                elif self.graph.has_edge(edge[1], edge[0]):
                    bridges.append((edge[1], edge[0]))
        except Exception:
            pass

        return bridges

    def find_dangling_nodes(self) -> Dict[str, List[str]]:
        """
        找出悬挂节点

        Returns:
            {
                'only_in': 只有入边的节点（悬空结尾）,
                'only_out': 只有出边的节点（悬空开头）
            }
        """
        if self.graph is None:
            return {'only_in': [], 'only_out': []}

        only_in = []  # 只有入边，没有出边
        only_out = []  # 只有出边，没有入边

        for node_id in self.graph.nodes():
            out_degree = self.graph.out_degree(node_id)
            in_degree = self.graph.in_degree(node_id)

            if out_degree == 0 and in_degree > 0:
                only_in.append(node_id)
            elif in_degree == 0 and out_degree > 0:
                only_out.append(node_id)

        return {'only_in': only_in, 'only_out': only_out}

    def find_isolated_nodes(self) -> List[str]:
        """
        找出孤立节点（没有任何边的节点）

        Returns:
            孤立节点ID列表
        """
        if self.graph is None:
            return []

        isolated = []
        for node_id in self.graph.nodes():
            if self.graph.degree(node_id) == 0:
                isolated.append(node_id)

        return isolated

    def find_shortest_path(self, source_id: str, target_id: str) -> Optional[List[str]]:
        """
        找两个节点之间的最短路径

        Args:
            source_id: 源节点ID
            target_id: 目标节点ID

        Returns:
            路径节点ID列表，如果不存在路径则返回None
        """
        if self.graph is None:
            return None

        try:
            path = nx.shortest_path(self.graph, source_id, target_id)
            return path
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None

    def get_node_info(self, node_id: str) -> Optional[Dict[str, Any]]:
        """获取节点信息"""
        if self.graph is None or node_id not in self.graph:
            return None

        node_data = self.graph.nodes[node_id]
        return {
            'node_id': node_id,
            'node_type': node_data.get('node_type'),
            'content': node_data.get('content'),
            'timestamp': node_data.get('timestamp'),
            'in_degree': self.graph.in_degree(node_id),
            'out_degree': self.graph.out_degree(node_id)
        }

    def analyze(self, nodes: List[Node], edges: List[Edge]) -> Dict[str, Any]:
        """
        执行完整拓扑分析

        Args:
            nodes: 节点列表
            edges: 边列表

        Returns:
            拓扑分析结果字典
        """
        # 构建图
        self.build_graph(nodes, edges)

        # 执行各项分析
        components = self.find_connected_components()
        cycles = self.detect_cycles()
        bridges = self.find_bridges()
        dangling = self.find_dangling_nodes()
        isolated = self.find_isolated_nodes()

        return {
            'node_count': len(nodes),
            'edge_count': len(edges),
            'connected_components': components,
            'component_count': len(components),
            'cycles': cycles,
            'cycle_count': len(cycles),
            'bridges': bridges,
            'bridge_count': len(bridges),
            'dangling_nodes': dangling,
            'dangling_count': len(dangling['only_in']) + len(dangling['only_out']),
            'isolated_nodes': isolated,
            'isolated_count': len(isolated),
        }


def analyze_topology(nodes: List[Node], edges: List[Edge]) -> Dict[str, Any]:
    """便捷函数：执行拓扑分析"""
    analyzer = GraphAnalyzer()
    return analyzer.analyze(nodes, edges)
