"""
缺口检测模块 - 基于拓扑分析结果，检测并分类信息缺口
"""
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple

from .node_extractor import Node, NodeType
from .edge_builder import Edge, EdgeType
from .graph_analyzer import GraphAnalyzer


class GapType(Enum):
    """缺口类型枚举"""
    BLACK_HOLE = "信息黑洞"        # 有病嘱无执行记录
    DANGLING_START = "悬挂开头"    # 只有出边没有入边
    DANGLING_END = "悬挂结尾"      # 只有入边没有出边
    DISCONNECT = "断连"           # 因果链中断
    ORPHAN = "孤立节点"           # 没有任何边的节点
    MISSING_REQUIRED = "必填节点缺失"  # 严格模式：必填节点类型缺失
    TEMPORAL_VIOLATION = "时序违规"    # 严格模式：时序不合理


class Gap:
    """信息缺口"""

    def __init__(self, gap_type: GapType, source_node_id: str,
                 target_node_id: Optional[str],
                 description: str,
                 severity: int = 3):
        self.gap_type = gap_type
        self.source_node_id = source_node_id
        self.target_node_id = target_node_id
        self.description = description
        self.severity = severity  # 1-5分，5分最严重

    def to_dict(self) -> Dict[str, Any]:
        return {
            'gap_type': self.gap_type.value,
            'source_node_id': self.source_node_id,
            'target_node_id': self.target_node_id,
            'description': self.description,
            'severity': self.severity
        }


class BlackHoleDetector:
    """信息黑洞检测器 - 检测「开了医嘱但没有执行记录」类型的黑洞"""

    def detect(self, nodes: List[Node], edges: List[Edge],
               graph_analyzer: GraphAnalyzer) -> List[Gap]:
        """
        检测信息黑洞

        规则：
        - 医嘱节点（ORDER）有出边指向检查/手术/用药
        - 但该检查/手术/用药节点没有后续的"执行"或"完成"记录
        """
        gaps = []

        # 建立节点ID到节点的映射
        node_map: Dict[str, Node] = {n.node_id: n for n in nodes}

        for node in nodes:
            # 找到ORDER类型节点
            if node.node_type != NodeType.ORDER:
                continue

            # 获取该节点的出边
            out_edges = [e for e in edges if e.source_id == node.node_id]

            for edge in out_edges:
                target_node = node_map.get(edge.target_id)
                if not target_node:
                    continue

                # 检查目标节点是否是一个"悬空结尾"（只有入边没有出边）
                if target_node.node_type in [NodeType.EXAM, NodeType.OPERATION, NodeType.MEDICINE]:
                    # 获取目标节点的出边
                    target_out_edges = [e for e in edges if e.source_id == target_node.node_id]

                    # 如果目标节点没有出边，且是检查/手术/用药，可能是黑洞
                    if len(target_out_edges) == 0:
                        gap = Gap(
                            gap_type=GapType.BLACK_HOLE,
                            source_node_id=node.node_id,
                            target_node_id=target_node.node_id,
                            description=f"医嘱「{node.content[:30]}...」关联的{target_node.node_type.value}「{target_node.content[:30]}...」缺少执行记录",
                            severity=4
                        )
                        gaps.append(gap)

        return gaps


class DanglingNodeDetector:
    """悬挂节点检测器"""

    def detect(self, graph_analyzer: GraphAnalyzer) -> List[Gap]:
        """检测悬挂节点"""
        gaps = []
        dangling = graph_analyzer.find_dangling_nodes()

        # 悬空结尾（只有入边没有出边）
        for node_id in dangling['only_in']:
            node_info = graph_analyzer.get_node_info(node_id)
            if node_info:
                gap = Gap(
                    gap_type=GapType.DANGLING_END,
                    source_node_id=node_id,
                    target_node_id=None,
                    description=f"{node_info['node_type']}节点「{node_info['content'][:30]}...」有信息流入但无后续处理",
                    severity=2
                )
                gaps.append(gap)

        # 悬空开头（只有出边没有入边）
        for node_id in dangling['only_out']:
            node_info = graph_analyzer.get_node_info(node_id)
            if node_info:
                gap = Gap(
                    gap_type=GapType.DANGLING_START,
                    source_node_id=node_id,
                    target_node_id=None,
                    description=f"{node_info['node_type']}节点「{node_info['content'][:30]}...」有后续处理但无信息来源",
                    severity=3
                )
                gaps.append(gap)

        return gaps


class DisconnectDetector:
    """断连检测器 - 检测因果链中断"""

    def detect(self, nodes: List[Node], edges: List[Edge],
               graph_analyzer: GraphAnalyzer) -> List[Gap]:
        """
        检测因果链中断

        规则：
        - 诊断了疾病但没有任何治疗节点
        - 有手术但没有诊断依据
        """
        gaps = []
        node_map: Dict[str, Node] = {n.node_id: n for n in nodes}

        # 按类型分组节点
        by_type: Dict[NodeType, List[Node]] = {}
        for node in nodes:
            if node.node_type not in by_type:
                by_type[node.node_type] = []
            by_type[node.node_type].append(node)

        diagnoses = by_type.get(NodeType.DIAGNOSIS, [])
        treatments = by_type.get(NodeType.ORDER, []) + \
                     by_type.get(NodeType.OPERATION, []) + \
                     by_type.get(NodeType.MEDICINE, [])

        # 诊断了但没有任何治疗
        for diag in diagnoses:
            # 查找是否有任何因果边指向治疗节点
            has_treatment = False
            for edge in edges:
                if edge.source_id == diag.node_id and edge.edge_type == EdgeType.CAUSAL.value:
                    has_treatment = True
                    break

            if not has_treatment:
                # 再检查是否有任何边（不一定是因果边）
                has_any_edge = any(e.source_id == diag.node_id or e.target_id == diag.node_id
                                   for e in edges)
                if not has_any_edge:
                    gap = Gap(
                        gap_type=GapType.DISCONNECT,
                        source_node_id=diag.node_id,
                        target_node_id=None,
                        description=f"诊断「{diag.content[:30]}...」没有任何关联的治疗记录",
                        severity=5
                    )
                    gaps.append(gap)

        return gaps


class OrphanDetector:
    """孤立节点检测器"""

    def detect(self, graph_analyzer: GraphAnalyzer) -> List[Gap]:
        """检测孤立节点"""
        gaps = []
        isolated = graph_analyzer.find_isolated_nodes()

        for node_id in isolated:
            node_info = graph_analyzer.get_node_info(node_id)
            if node_info:
                gap = Gap(
                    gap_type=GapType.ORPHAN,
                    source_node_id=node_id,
                    target_node_id=None,
                    description=f"{node_info['node_type']}节点「{node_info['content'][:30]}...」与其他节点无任何关联",
                    severity=1
                )
                gaps.append(gap)

        return gaps


class RequiredFieldChecker:
    """必填字段检查器（严格模式）"""

    REQUIRED_NODE_TYPES = [
        NodeType.ADMISSION,  # 必须有入院记录
        NodeType.DISCHARGE,  # 必须有出院小结
    ]

    def check(self, nodes: List[Node]) -> List[Gap]:
        """检查必填节点类型是否齐全"""
        gaps = []

        # 按类型分组
        by_type: Dict[NodeType, List[Node]] = {}
        for node in nodes:
            if node.node_type not in by_type:
                by_type[node.node_type] = []
            by_type[node.node_type].append(node)

        # 检查每种必填类型
        for required_type in self.REQUIRED_NODE_TYPES:
            if required_type not in by_type or len(by_type[required_type]) == 0:
                gap = Gap(
                    gap_type=GapType.MISSING_REQUIRED,
                    source_node_id='',
                    target_node_id=None,
                    description=f"缺少必填节点类型：{required_type.value}",
                    severity=5
                )
                gaps.append(gap)

        return gaps


class TemporalOrderChecker:
    """时序合理性检查器（严格模式）"""

    def check(self, nodes: List[Node], edges: List[Edge],
              graph_analyzer: GraphAnalyzer) -> List[Gap]:
        """检查时序合理性"""
        gaps = []

        node_map: Dict[str, Node] = {n.node_id: n for n in nodes}

        # 找入院节点和手术节点
        admission_nodes = [n for n in nodes if n.node_type == NodeType.ADMISSION]
        surgery_nodes = [n for n in nodes if n.node_type == NodeType.OPERATION]

        if not admission_nodes:
            return gaps

        admission_time = admission_nodes[0].timestamp

        for surgery in surgery_nodes:
            # 手术不应该先于入院
            if admission_time and surgery.timestamp:
                if surgery.timestamp < admission_time:
                    gap = Gap(
                        gap_type=GapType.TEMPORAL_VIOLATION,
                        source_node_id=surgery.node_id,
                        target_node_id=None,
                        description=f"手术「{surgery.content[:30]}...」时间早于入院时间（时序违规）",
                        severity=5
                    )
                    gaps.append(gap)

        return gaps


class GapDetector:
    """缺口检测器 - 整合所有检测器"""

    def __init__(self, strict_mode: bool = False):
        self.strict_mode = strict_mode
        self.blackhole_detector = BlackHoleDetector()
        self.dangling_detector = DanglingNodeDetector()
        self.disconnect_detector = DisconnectDetector()
        self.orphan_detector = OrphanDetector()
        self.required_field_checker = RequiredFieldChecker()
        self.temporal_checker = TemporalOrderChecker()

    def detect(self, nodes: List[Node], edges: List[Edge],
               analysis_result: Dict[str, Any]) -> List[Gap]:
        """
        检测所有类型的缺口

        Args:
            nodes: 节点列表
            edges: 边列表
            analysis_result: 拓扑分析结果

        Returns:
            缺口列表
        """
        # 构建图分析器
        graph_analyzer = GraphAnalyzer()
        graph_analyzer.build_graph(nodes, edges)

        all_gaps = []

        # 黑洞检测
        blackhole_gaps = self.blackhole_detector.detect(nodes, edges, graph_analyzer)
        all_gaps.extend(blackhole_gaps)

        # 悬挂节点检测
        dangling_gaps = self.dangling_detector.detect(graph_analyzer)
        all_gaps.extend(dangling_gaps)

        # 断连检测
        disconnect_gaps = self.disconnect_detector.detect(nodes, edges, graph_analyzer)
        all_gaps.extend(disconnect_gaps)

        # 孤立节点检测
        orphan_gaps = self.orphan_detector.detect(graph_analyzer)
        all_gaps.extend(orphan_gaps)

        # 严格模式额外检测
        if self.strict_mode:
            required_gaps = self.required_field_checker.check(nodes)
            all_gaps.extend(required_gaps)

            temporal_gaps = self.temporal_checker.check(nodes, edges, graph_analyzer)
            all_gaps.extend(temporal_gaps)

        # 按严重程度排序
        all_gaps.sort(key=lambda g: g.severity, reverse=True)

        return all_gaps

    def calculate_severity(self, gap: Gap, nodes: List[Node]) -> int:
        """计算缺口严重程度"""
        base_severity = gap.severity

        # 根据节点类型调整
        node_map = {n.node_id: n for n in nodes}
        source_node = node_map.get(gap.source_node_id)

        if source_node:
            # 诊断节点相关的缺口更严重
            if source_node.node_type == NodeType.DIAGNOSIS:
                base_severity += 1
            # 出院/入院记录相关缺口影响较大
            elif source_node.node_type in [NodeType.ADMISSION, NodeType.DISCHARGE]:
                base_severity += 1

        return min(base_severity, 5)


def detect_gaps(nodes: List[Node], edges: List[Edge],
                analysis_result: Dict[str, Any],
                strict_mode: bool = False) -> List[Gap]:
    """便捷函数：检测缺口"""
    detector = GapDetector(strict_mode)
    return detector.detect(nodes, edges, analysis_result)
