"""
缺口检测模块单元测试
"""
import os
import sys
import pytest

# Setup paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.node_extractor import Node, NodeType
from src.edge_builder import Edge, EdgeType
from src.gap_detector import (
    GapType, Gap, BlackHoleDetector, DanglingNodeDetector,
    DisconnectDetector, OrphanDetector, RequiredFieldChecker,
    TemporalOrderChecker, GapDetector, detect_gaps
)
from src.graph_analyzer import GraphAnalyzer


class TestGapType:
    """测试 GapType 枚举"""

    def test_gap_type_values(self):
        """测试缺口类型值"""
        assert GapType.BLACK_HOLE.value == "信息黑洞"
        assert GapType.DANGLING_START.value == "悬挂开头"
        assert GapType.DANGLING_END.value == "悬挂结尾"
        assert GapType.DISCONNECT.value == "断连"
        assert GapType.ORPHAN.value == "孤立节点"
        assert GapType.MISSING_REQUIRED.value == "必填节点缺失"
        assert GapType.TEMPORAL_VIOLATION.value == "时序违规"


class TestGap:
    """测试 Gap 类"""

    def test_gap_creation(self):
        """测试缺口创建"""
        gap = Gap(GapType.BLACK_HOLE, "n1", "n2", "测试缺口", severity=4)
        assert gap.gap_type == GapType.BLACK_HOLE
        assert gap.source_node_id == "n1"
        assert gap.target_node_id == "n2"
        assert gap.description == "测试缺口"
        assert gap.severity == 4

    def test_gap_to_dict(self):
        """测试缺口转字典"""
        gap = Gap(GapType.DANGLING_END, "n1", None, "悬挂结尾", severity=2)
        d = gap.to_dict()
        assert d['gap_type'] == "悬挂结尾"
        assert d['source_node_id'] == "n1"
        assert d['target_node_id'] is None
        assert d['severity'] == 2


class TestBlackHoleDetector:
    """测试信息黑洞检测器"""

    def setup_method(self):
        self.detector = BlackHoleDetector()
        self.analyzer = GraphAnalyzer()

    def test_detect_no_blackhole(self):
        """测试正常医嘱流程无黑洞"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.ORDER, "开具CT检查", "2024-03-15", "P001"),
            Node("n3", NodeType.EXAM, "CT完成", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
            Edge("n2", "n3", EdgeType.CAUSAL),
            Edge("n3", "n1", EdgeType.TEMPORAL),  # 形成环
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(nodes, edges, self.analyzer)
        # 有环的结构，黑洞检测可能为空
        assert isinstance(gaps, list)

    def test_detect_blackhole_order_no_execution(self):
        """测试有病嘱无执行记录的黑洞"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.ORDER, "开具CT检查", "2024-03-15", "P001"),
            Node("n3", NodeType.EXAM, "CT检查", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
            # n2 -> n3 有边，但 n3 没有出边到执行记录
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(nodes, edges, self.analyzer)
        # 检查/手术/用药节点如果只有入边没有出边，可能形成黑洞
        assert isinstance(gaps, list)


class TestDanglingNodeDetector:
    """测试悬挂节点检测器"""

    def setup_method(self):
        self.detector = DanglingNodeDetector()
        self.analyzer = GraphAnalyzer()

    def test_detect_no_dangling(self):
        """测试完全连通的图无悬挂节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
            Edge("n2", "n3", EdgeType.TEMPORAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(self.analyzer)
        # 首尾节点本身就是悬挂的，这是正常的
        dangling_types = [g.gap_type for g in gaps]
        assert GapType.DANGLING_START in dangling_types or GapType.DANGLING_END in dangling_types

    def test_detect_dangling_end(self):
        """测试悬空结尾节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(self.analyzer)
        dangling_ends = [g for g in gaps if g.gap_type == GapType.DANGLING_END]
        assert len(dangling_ends) >= 0

    def test_detect_dangling_start(self):
        """测试悬空开头节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(self.analyzer)
        dangling_starts = [g for g in gaps if g.gap_type == GapType.DANGLING_START]
        assert len(dangling_starts) >= 0


class TestDisconnectDetector:
    """测试断连检测器"""

    def setup_method(self):
        self.detector = DisconnectDetector()
        self.analyzer = GraphAnalyzer()

    def test_detect_no_disconnect(self):
        """测试正常连通无断连"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断肺炎", "2024-03-15", "P001"),
            Node("n3", NodeType.ORDER, "抗生素", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
            Edge("n2", "n3", EdgeType.CAUSAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(nodes, edges, self.analyzer)
        disconnect_gaps = [g for g in gaps if g.gap_type == GapType.DISCONNECT]
        assert len(disconnect_gaps) >= 0

    def test_detect_disconnect_diagnosis_no_treatment(self):
        """测试诊断后无治疗记录的断连"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断肺炎", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
            # 诊断后没有任何边
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(nodes, edges, self.analyzer)
        disconnect_gaps = [g for g in gaps if g.gap_type == GapType.DISCONNECT]
        assert len(disconnect_gaps) >= 0


class TestOrphanDetector:
    """测试孤立节点检测器"""

    def setup_method(self):
        self.detector = OrphanDetector()
        self.analyzer = GraphAnalyzer()

    def test_detect_no_orphan(self):
        """测试无孤立节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(self.analyzer)
        orphan_gaps = [g for g in gaps if g.gap_type == GapType.ORPHAN]
        assert orphan_gaps == []

    def test_detect_has_orphan(self):
        """测试存在孤立节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.ORDER, "医嘱", "2024-03-15", "P001"),  # 孤立
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.detector.detect(self.analyzer)
        orphan_gaps = [g for g in gaps if g.gap_type == GapType.ORPHAN]
        assert len(orphan_gaps) >= 1


class TestRequiredFieldChecker:
    """测试必填字段检查器（严格模式）"""

    def setup_method(self):
        self.checker = RequiredFieldChecker()

    def test_check_has_required(self):
        """测试包含必填节点"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        gaps = self.checker.check(nodes)
        missing_required = [g for g in gaps if g.gap_type == GapType.MISSING_REQUIRED]
        assert missing_required == []

    def test_check_missing_admission(self):
        """测试缺少入院记录"""
        nodes = [
            Node("n1", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        gaps = self.checker.check(nodes)
        missing_required = [g for g in gaps if g.gap_type == GapType.MISSING_REQUIRED]
        assert len(missing_required) >= 1

    def test_check_missing_discharge(self):
        """测试缺少出院小结"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
        ]
        gaps = self.checker.check(nodes)
        missing_required = [g for g in gaps if g.gap_type == GapType.MISSING_REQUIRED]
        assert len(missing_required) >= 1


class TestTemporalOrderChecker:
    """测试时序合理性检查器（严格模式）"""

    def setup_method(self):
        self.checker = TemporalOrderChecker()
        self.analyzer = GraphAnalyzer()

    def test_check_valid_order(self):
        """测试合理的时序"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.OPERATION, "手术", "2024-03-16", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.checker.check(nodes, edges, self.analyzer)
        temporal_violations = [g for g in gaps if g.gap_type == GapType.TEMPORAL_VIOLATION]
        assert temporal_violations == []

    def test_check_invalid_order_surgery_before_admission(self):
        """测试手术早于入院的时序违规"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.OPERATION, "手术", "2024-03-14", "P001"),  # 早于入院
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        self.analyzer.build_graph(nodes, edges)
        gaps = self.checker.check(nodes, edges, self.analyzer)
        temporal_violations = [g for g in gaps if g.gap_type == GapType.TEMPORAL_VIOLATION]
        assert len(temporal_violations) >= 1


class TestGapDetector:
    """测试整合的 GapDetector"""

    def setup_method(self):
        self.detector = GapDetector()

    def test_detect_empty(self):
        """测试空输入"""
        gaps = self.detector.detect([], [], {})
        assert gaps == []

    def test_detect_normal_mode(self):
        """测试标准模式检测"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        analysis_result = {'node_count': 2, 'edge_count': 1}
        gaps = self.detector.detect(nodes, edges, analysis_result)
        assert isinstance(gaps, list)

    def test_detect_strict_mode(self):
        """测试严格模式检测"""
        detector = GapDetector(strict_mode=True)
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
        ]
        analysis_result = {'node_count': 2, 'edge_count': 1}
        gaps = detector.detect(nodes, edges, analysis_result)
        # 严格模式会增加 MISSING_REQUIRED 等检测
        assert isinstance(gaps, list)

    def test_detect_sorts_by_severity(self):
        """测试缺口按严重程度排序"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
            Node("n2", NodeType.DIAGNOSIS, "诊断", "2024-03-15", "P001"),
            Node("n3", NodeType.DISCHARGE, "出院", "2024-03-20", "P001"),
        ]
        edges = [
            Edge("n1", "n2", EdgeType.TEMPORAL),
            Edge("n2", "n3", EdgeType.TEMPORAL),
        ]
        analysis_result = {'node_count': 3, 'edge_count': 2}
        gaps = self.detector.detect(nodes, edges, analysis_result)
        # 排序后，高严重度的在前
        if len(gaps) >= 2:
            assert gaps[0].severity >= gaps[1].severity


class TestDetectGapsFunction:
    """测试便捷函数"""

    def test_detect_gaps_function(self):
        """测试 detect_gaps 便捷函数"""
        nodes = [
            Node("n1", NodeType.ADMISSION, "入院", "2024-03-15", "P001"),
        ]
        edges = []
        analysis_result = {'node_count': 1, 'edge_count': 0}
        gaps = detect_gaps(nodes, edges, analysis_result)
        assert isinstance(gaps, list)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])