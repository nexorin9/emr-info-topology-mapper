"""
边构建模块 - 根据时间顺序和语义关系构建节点之间的边
"""
from enum import Enum
from typing import Dict, List, Any, Tuple, Optional
import re

from .node_extractor import Node, NodeType


class EdgeType(Enum):
    """边类型枚举"""
    TEMPORAL = "时序"       # 先后关系（时间顺序）
    CAUSAL = "因果"        # 因果关系（因为-所以）
    REFERENCE = "引用"      # 引用关系（提及关系）


class Edge:
    """信息流边"""

    def __init__(self, source_id: str, target_id: str, edge_type: EdgeType,
                 weight: float = 1.0, description: str = ""):
        self.source_id = source_id
        self.target_id = target_id
        self.edge_type = edge_type
        self.weight = weight
        self.description = description

    def to_tuple(self) -> Tuple[str, str, Dict[str, Any]]:
        """转换为 (source_id, target_id, attributes) 元组"""
        return (self.source_id, self.target_id, {
            'edge_type': self.edge_type.value,
            'weight': self.weight,
            'description': self.description
        })

    def to_dict(self) -> Dict[str, Any]:
        return {
            'source_id': self.source_id,
            'target_id': self.target_id,
            'edge_type': self.edge_type.value,
            'weight': self.weight,
            'description': self.description
        }


class TemporalEdgeBuilder:
    """时序边构建器 - 根据时间戳顺序构建边"""

    def build(self, nodes: List[Node]) -> List[Edge]:
        """
        构建时序边：node_A.timestamp < node_B.timestamp 则建立 TEMPORAL 边

        Returns:
            时序边列表
        """
        edges = []

        if len(nodes) < 2:
            return edges

        # 按时间排序
        sorted_nodes = sorted(nodes, key=lambda n: n.timestamp if n.timestamp else '')

        # 相邻节点之间建立时序边
        for i in range(len(sorted_nodes) - 1):
            node_a = sorted_nodes[i]
            node_b = sorted_nodes[i + 1]

            # 跳过同一时间戳的节点（避免自环）
            if node_a.timestamp == node_b.timestamp:
                continue

            edge = Edge(
                source_id=node_a.node_id,
                target_id=node_b.node_id,
                edge_type=EdgeType.TEMPORAL,
                weight=1.0,
                description=f"时序：{node_a.node_type.value} → {node_b.node_type.value}"
            )
            edges.append(edge)

        return edges


class CausalEdgeBuilder:
    """因果边构建器 - 根据术语语义构建因果边"""

    # 因果关系模式
    CAUSAL_PATTERNS = [
        # 诊断 -> 治疗
        (r'因.{0,20}(?:诊断|患有|确诊).{0,20}', r'(?:行|进行|给予|采用|予以).{0,20}'),
        # 症状 -> 检查
        (r'(?:伴有|出现|发生).{0,20}(?:症状|体征|异常)', r'(?:行|进行|予|做).{0,20}(?:检查|检验|化验)'),
        # 诊断 -> 手术
        (r'(?:诊断|确诊|患有).{0,30}', r'(?:行|进行|手术|切除|根治)'),
    ]

    def build(self, nodes: List[Node], records: Optional[List[Dict]] = None) -> List[Edge]:
        """
        根据语义关系构建因果边

        Args:
            nodes: 节点列表
            records: 原始记录列表（用于语义分析）

        Returns:
            因果边列表
        """
        edges = []

        # 按节点类型分组
        by_type: Dict[NodeType, List[Node]] = {}
        for node in nodes:
            if node.node_type not in by_type:
                by_type[node.node_type] = []
            by_type[node.node_type].append(node)

        # 诊断 -> 医嘱/手术/检查
        diagnoses = by_type.get(NodeType.DIAGNOSIS, [])
        orders = by_type.get(NodeType.ORDER, [])
        surgeries = by_type.get(NodeType.OPERATION, [])
        exams = by_type.get(NodeType.EXAM, [])

        # 诊断后有医嘱/手术/检查，建立因果边
        for diag in diagnoses:
            for order in orders:
                if self._is_causal_relation(diag.content, order.content):
                    edge = Edge(
                        source_id=diag.node_id,
                        target_id=order.node_id,
                        edge_type=EdgeType.CAUSAL,
                        weight=2.0,  # 因果边权重更高
                        description=f"因果：诊断 → 医嘱"
                    )
                    edges.append(edge)

            for surgery in surgeries:
                if self._is_causal_relation(diag.content, surgery.content):
                    edge = Edge(
                        source_id=diag.node_id,
                        target_id=surgery.node_id,
                        edge_type=EdgeType.CAUSAL,
                        weight=2.0,
                        description=f"因果：诊断 → 手术"
                    )
                    edges.append(edge)

            for exam in exams:
                if self._is_causal_relation(diag.content, exam.content):
                    edge = Edge(
                        source_id=diag.node_id,
                        target_id=exam.node_id,
                        edge_type=EdgeType.CAUSAL,
                        weight=1.5,
                        description=f"因果：诊断 → 检查"
                    )
                    edges.append(edge)

        return edges

    def _is_causal_relation(self, source_content: str, target_content: str) -> bool:
        """判断源内容和目标内容是否存在因果关系"""
        source_lower = source_content.lower()
        target_lower = target_content.lower()

        # 同一内容不应与自身建立因果
        if source_content[:30] == target_content[:30]:
            return False

        # 检查关键词
        source_has_diag = any(k in source_lower for k in ['诊断', '确诊', '患有', '考虑'])
        target_has_treatment = any(k in target_lower for k in ['治疗', '手术', '给予', '行', '采用'])

        return source_has_diag and target_has_treatment


class ReferenceEdgeBuilder:
    """引用边构建器 - 根据文本引用关系构建引用边"""

    def build(self, nodes: List[Node], records: Optional[List[Dict]] = None) -> List[Edge]:
        """
        根据文本引用关系构建引用边

        例如：病程记录提到「今日行XX检查」则与对应检查节点建立引用边

        Returns:
            引用边列表
        """
        edges = []

        if not records:
            return edges

        # 建立节点ID到节点的映射
        node_map: Dict[str, Node] = {n.node_id: n for n in nodes}

        for record in records:
            content = record.get('content', '').lower()
            timestamp = record.get('timestamp', '')

            # 找到同一时间的节点
            time_nodes = [n for n in nodes if n.timestamp == timestamp]

            # 检查是否提及其他节点的内容
            for node in time_nodes:
                if node.node_type == NodeType.COURSE:
                    # 病程记录可能引用其他节点
                    mentioned_content = node.content

                    for other_node in nodes:
                        if other_node.node_id == node.node_id:
                            continue

                        # 检查是否提及
                        if self._is_referenced(mentioned_content, other_node.content):
                            edge = Edge(
                                source_id=node.node_id,
                                target_id=other_node.node_id,
                                edge_type=EdgeType.REFERENCE,
                                weight=0.5,
                                description=f"引用：提及 {other_node.node_type.value}"
                            )
                            edges.append(edge)

        return edges

    def _is_referenced(self, course_content: str, other_content: str) -> bool:
        """判断病程记录是否提及了其他节点的内容"""
        # 提取关键词进行匹配
        other_keywords = other_content[:20]

        if len(other_keywords) < 3:
            return False

        return other_keywords in course_content


class EdgeBuilder:
    """边构建器 - 整合所有边构建器"""

    def __init__(self):
        self.temporal_builder = TemporalEdgeBuilder()
        self.causal_builder = CausalEdgeBuilder()
        self.reference_builder = ReferenceEdgeBuilder()

    def build(self, nodes: List[Node], records: Optional[List[Dict]] = None) -> List[Edge]:
        """
        构建所有类型的边

        Args:
            nodes: 节点列表
            records: 原始记录列表（用于语义分析）

        Returns:
            边列表 [(source_id, target_id, edge_type)]
        """
        all_edges = []

        # 时序边
        temporal_edges = self.temporal_builder.build(nodes)
        all_edges.extend(temporal_edges)

        # 因果边
        causal_edges = self.causal_builder.build(nodes, records)
        all_edges.extend(causal_edges)

        # 引用边
        reference_edges = self.reference_builder.build(nodes, records)
        all_edges.extend(reference_edges)

        # 去重（同一source-target对只保留权重最大的边）
        all_edges = self._deduplicate_edges(all_edges)

        return all_edges

    def _deduplicate_edges(self, edges: List[Edge]) -> List[Edge]:
        """边去重"""
        seen = {}
        for edge in edges:
            key = (edge.source_id, edge.target_id)
            if key not in seen or edge.weight > seen[key].weight:
                seen[key] = edge
        return list(seen.values())


def build_edges(nodes: List[Node], records: Optional[List[Dict]] = None) -> List[Edge]:
    """便捷函数：构建边"""
    builder = EdgeBuilder()
    return builder.build(nodes, records)
