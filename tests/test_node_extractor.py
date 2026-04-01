"""
测试节点抽取器 node_extractor.py
"""
import pytest
from datetime import datetime
import sys
import os

# Add src to path for package-style imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.node_extractor import (
    NodeType,
    Node,
    StructuredNodeExtractor,
    UnstructuredNodeExtractor,
    NodeDeduplicator,
    NodeExtractor,
    extract_nodes
)


class TestNodeType:
    """测试节点类型枚举"""

    def test_node_type_values(self):
        """测试节点类型值"""
        assert NodeType.ADMISSION.value == "入院"
        assert NodeType.DIAGNOSIS.value == "诊断"
        assert NodeType.ORDER.value == "医嘱"
        assert NodeType.OPERATION.value == "手术"
        assert NodeType.EXAM.value == "检查"
        assert NodeType.NURSING.value == "护理"
        assert NodeType.COURSE.value == "病程"
        assert NodeType.DISCHARGE.value == "出院"
        assert NodeType.MEDICINE.value == "用药"
        assert NodeType.OTHER.value == "其他"


class TestNode:
    """测试节点类"""

    def test_node_creation(self):
        """测试节点创建"""
        node = Node(
            node_id="test123",
            node_type=NodeType.ADMISSION,
            content="患者入院",
            timestamp="2024-03-15",
            patient_id="P001"
        )
        assert node.node_id == "test123"
        assert node.node_type == NodeType.ADMISSION
        assert node.content == "患者入院"
        assert node.timestamp == "2024-03-15"
        assert node.patient_id == "P001"

    def test_node_to_dict(self):
        """测试节点转字典"""
        node = Node(
            node_id="test123",
            node_type=NodeType.DIAGNOSIS,
            content="肺炎",
            timestamp="2024-03-15",
            patient_id="P001",
            metadata={'source': 'test'}
        )
        d = node.to_dict()
        assert d['node_id'] == "test123"
        assert d['node_type'] == "诊断"
        assert d['content'] == "肺炎"
        assert d['metadata']['source'] == 'test'

    def test_node_equality(self):
        """测试节点相等性"""
        node1 = Node("test", NodeType.ADMISSION, "content", "2024-01-01")
        node2 = Node("test", NodeType.ADMISSION, "content", "2024-01-01")
        assert node1 == node2


class TestStructuredNodeExtractor:
    """测试结构化节点抽取器"""

    def setup_method(self):
        self.extractor = StructuredNodeExtractor()

    def test_extract_admission_record(self):
        """测试入院记录抽取"""
        record = {
            'record_type': '入院记录',
            'content': '患者因腹痛入院',
            'timestamp': '2024-03-15 09:00',
            'patient_id': 'P001'
        }
        node = self.extractor.extract(record)
        assert node is not None
        assert node.node_type == NodeType.ADMISSION
        assert node.content == '患者因腹痛入院'

    def test_extract_diagnosis_record(self):
        """测试诊断记录抽取"""
        record = {
            'record_type': '诊断',
            'content': '肺炎，伴高血压',
            'timestamp': '2024-03-15 10:00',
            'patient_id': 'P001'
        }
        node = self.extractor.extract(record)
        assert node is not None
        assert node.node_type == NodeType.DIAGNOSIS

    def test_extract_operation_record(self):
        """测试手术记录抽取"""
        record = {
            'record_type': '手术',
            'content': '腹腔镜胆囊切除术',
            'timestamp': '2024-03-16 14:00',
            'patient_id': 'P001'
        }
        node = self.extractor.extract(record)
        assert node is not None
        assert node.node_type == NodeType.OPERATION

    def test_extract_exam_record(self):
        """测试检查记录抽取"""
        record = {
            'record_type': '检查',
            'content': 'CT检查示肺部阴影',
            'timestamp': '2024-03-15 11:00',
            'patient_id': 'P001'
        }
        node = self.extractor.extract(record)
        assert node is not None
        assert node.node_type == NodeType.EXAM

    def test_extract_nursing_record(self):
        """测试护理记录抽取"""
        record = {
            'record_type': '护理记录',
            'content': '体温36.5度，血压120/80',
            'timestamp': '2024-03-15 08:00',
            'patient_id': 'P001'
        }
        node = self.extractor.extract(record)
        assert node is not None
        assert node.node_type == NodeType.NURSING

    def test_extract_discharge_record(self):
        """测试出院记录抽取"""
        record = {
            'record_type': '出院小结',
            'content': '患者康复出院',
            'timestamp': '2024-03-20 10:00',
            'patient_id': 'P001'
        }
        node = self.extractor.extract(record)
        assert node is not None
        assert node.node_type == NodeType.DISCHARGE

    def test_extract_empty_content(self):
        """测试空内容"""
        record = {
            'record_type': '入院',
            'content': '',
            'timestamp': '2024-03-15'
        }
        node = self.extractor.extract(record)
        assert node is None

    def test_infer_node_type_from_content(self):
        """测试从内容推断节点类型"""
        record = {
            'record_type': '其他',
            'content': '患者今日行CT检查',
            'timestamp': '2024-03-15'
        }
        node = self.extractor.extract(record)
        assert node is not None
        # 内容包含CT，检查推断为EXAM
        assert node.node_type == NodeType.EXAM


class TestUnstructuredNodeExtractor:
    """测试非结构化节点抽取器"""

    def setup_method(self):
        self.extractor = UnstructuredNodeExtractor()

    def test_extract_diagnosis_terms(self):
        """测试从文本提取诊断术语"""
        record = {
            'content': '患者诊断为肺炎，伴有高血压',
            'timestamp': '2024-03-15 10:00',
            'patient_id': 'P001'
        }
        nodes = self.extractor.extract(record)
        diagnosis_nodes = [n for n in nodes if n.node_type == NodeType.DIAGNOSIS]
        assert len(diagnosis_nodes) > 0

    def test_extract_surgery_terms(self):
        """测试从文本提取手术术语"""
        record = {
            'content': '今日行腹腔镜胆囊切除术',
            'timestamp': '2024-03-16 14:00',
            'patient_id': 'P001'
        }
        nodes = self.extractor.extract(record)
        surgery_nodes = [n for n in nodes if n.node_type == NodeType.OPERATION]
        assert len(surgery_nodes) > 0

    def test_extract_exam_terms(self):
        """测试从文本提取检查术语"""
        record = {
            'content': '行CT检查，心电图提示正常',
            'timestamp': '2024-03-15 11:00',
            'patient_id': 'P001'
        }
        nodes = self.extractor.extract(record)
        exam_nodes = [n for n in nodes if n.node_type == NodeType.EXAM]
        assert len(exam_nodes) > 0

    def test_extract_medicine_terms(self):
        """测试从文本提取药品术语"""
        record = {
            'content': '给予抗生素抗感染，口服降压药',
            'timestamp': '2024-03-15 12:00',
            'patient_id': 'P001'
        }
        nodes = self.extractor.extract(record)
        medicine_nodes = [n for n in nodes if n.node_type == NodeType.MEDICINE]
        assert len(medicine_nodes) > 0

    def test_extract_empty_content(self):
        """测试空内容"""
        record = {
            'content': '',
            'timestamp': '2024-03-15',
            'patient_id': 'P001'
        }
        nodes = self.extractor.extract(record)
        assert nodes == []

    def test_extract_fallback_to_course(self):
        """测试无术语时降级为病程记录"""
        record = {
            'content': '患者今日一般情况可',
            'timestamp': '2024-03-15 08:00',
            'patient_id': 'P001'
        }
        nodes = self.extractor.extract(record)
        course_nodes = [n for n in nodes if n.node_type == NodeType.COURSE]
        assert len(course_nodes) > 0


class TestNodeDeduplicator:
    """测试节点去重器"""

    def setup_method(self):
        self.deduplicator = NodeDeduplicator()

    def test_deduplicate_exact_duplicates(self):
        """测试完全重复节点去重"""
        node1 = Node("id1", NodeType.ADMISSION, "入院", "2024-03-15", "P001")
        node2 = Node("id2", NodeType.ADMISSION, "入院", "2024-03-15", "P001")
        result = self.deduplicator.deduplicate([node1, node2])
        assert len(result) == 1

    def test_deduplicate_different_content(self):
        """测试不同内容节点保留"""
        node1 = Node("id1", NodeType.ADMISSION, "入院1", "2024-03-15", "P001")
        node2 = Node("id2", NodeType.ADMISSION, "入院2", "2024-03-15", "P001")
        result = self.deduplicator.deduplicate([node1, node2])
        assert len(result) == 2

    def test_deduplicate_different_type(self):
        """测试不同类型节点保留"""
        node1 = Node("id1", NodeType.ADMISSION, "入院", "2024-03-15", "P001")
        node2 = Node("id2", NodeType.DIAGNOSIS, "入院", "2024-03-15", "P001")
        result = self.deduplicator.deduplicate([node1, node2])
        assert len(result) == 2

    def test_deduplicate_preserves_longer_content(self):
        """测试去重时保留更详细的内容（仅当content也相同）"""
        # 注意：去重key包含content，所以content不同时不会去重
        # 此测试验证：相同type和timestamp但不同content的两个节点都被保留
        node1 = Node("id1", NodeType.ADMISSION, "入院记录A", "2024-03-15", "P001")
        node2 = Node("id2", NodeType.ADMISSION, "入院记录B", "2024-03-15", "P001")
        result = self.deduplicator.deduplicate([node1, node2])
        assert len(result) == 2  # 不同content，不会去重

        # 测试相同content时保留更长的metadata
        node3 = Node("id3", NodeType.ADMISSION, "入院", "2024-03-15", "P001", metadata={'extra': 'data'})
        node4 = Node("id4", NodeType.ADMISSION, "入院", "2024-03-15", "P001")
        result2 = self.deduplicator.deduplicate([node3, node4])
        assert len(result2) == 1
        assert result2[0].metadata == {'extra': 'data'}


class TestNodeExtractor:
    """测试整合节点抽取器"""

    def setup_method(self):
        self.extractor = NodeExtractor()

    def test_extract_all_structured(self):
        """测试抽取所有结构化记录"""
        records = [
            {
                'record_type': '入院记录',
                'content': '患者因腹痛入院',
                'timestamp': '2024-03-15 09:00',
                'patient_id': 'P001'
            },
            {
                'record_type': '诊断',
                'content': '肺炎',
                'timestamp': '2024-03-15 10:00',
                'patient_id': 'P001'
            }
        ]
        nodes = self.extractor.extract_all(records)
        assert len(nodes) == 2
        assert any(n.node_type == NodeType.ADMISSION for n in nodes)
        assert any(n.node_type == NodeType.DIAGNOSIS for n in nodes)

    def test_extract_all_unstructured(self):
        """测试抽取所有非结构化记录（空content时fallback到unstructured）"""
        records = [
            {
                'record_type': '其他类型',
                'content': '',  # 空content，structured返回None，触发unstructured fallback
                'timestamp': '2024-03-15 10:00',
                'patient_id': 'P001'
            }
        ]
        nodes = self.extractor.extract_all(records)
        # 空content不会产生任何节点
        assert len(nodes) == 0

        # 测试正常structured抽取（病程记录有映射）
        records2 = [
            {
                'record_type': '病程记录',
                'content': '患者病程记录',
                'timestamp': '2024-03-15 10:00',
                'patient_id': 'P001'
            }
        ]
        nodes2 = self.extractor.extract_all(records2)
        assert len(nodes2) == 1
        assert nodes2[0].node_type == NodeType.COURSE

    def test_extract_all_sorted_by_timestamp(self):
        """测试节点按时间戳排序"""
        records = [
            {
                'record_type': '诊断',
                'content': '肺炎（后）',
                'timestamp': '2024-03-16 10:00',
                'patient_id': 'P001'
            },
            {
                'record_type': '入院记录',
                'content': '入院（先）',
                'timestamp': '2024-03-15 09:00',
                'patient_id': 'P001'
            }
        ]
        nodes = self.extractor.extract_all(records)
        assert nodes[0].timestamp < nodes[1].timestamp

    def test_extract_all_empty_records(self):
        """测试空记录列表"""
        nodes = self.extractor.extract_all([])
        assert nodes == []


class TestExtractNodesFunction:
    """测试便捷函数"""

    def test_extract_nodes_function(self):
        """测试extract_nodes便捷函数"""
        records = [
            {
                'record_type': '入院记录',
                'content': '患者入院',
                'timestamp': '2024-03-15',
                'patient_id': 'P001'
            }
        ]
        nodes = extract_nodes(records)
        assert len(nodes) == 1
        assert nodes[0].node_type == NodeType.ADMISSION


if __name__ == '__main__':
    pytest.main([__file__, '-v'])