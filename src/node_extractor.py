"""
节点抽取模块 - 从结构化字段和非结构化文本中抽取信息流节点
"""
from enum import Enum
from typing import Dict, List, Any, Optional
from datetime import datetime
import hashlib

from .parser import Parser, NegationType, AssumptionType


class NodeType(Enum):
    """节点类型枚举"""
    ADMISSION = "入院"           # 入院记录
    DIAGNOSIS = "诊断"           # 诊断节点
    ORDER = "医嘱"              # 医嘱节点
    OPERATION = "手术"           # 手术节点
    EXAM = "检查"               # 检查节点
    NURSING = "护理"            # 护理节点
    COURSE = "病程"             # 病程记录
    DISCHARGE = "出院"           # 出院小结
    MEDICINE = "用药"            # 用药记录
    OTHER = "其他"              # 其他


class Node:
    """信息流节点"""

    def __init__(self, node_id: str, node_type: NodeType, content: str,
                 timestamp: str, patient_id: str = "", metadata: Optional[Dict] = None):
        self.node_id = node_id
        self.node_type = node_type
        self.content = content
        self.timestamp = timestamp
        self.patient_id = patient_id
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            'node_id': self.node_id,
            'node_type': self.node_type.value,
            'content': self.content,
            'timestamp': self.timestamp,
            'patient_id': self.patient_id,
            'metadata': self.metadata
        }

    def __hash__(self):
        return hash((self.node_id, self.node_type.value, self.content, self.timestamp))

    def __eq__(self, other):
        if not isinstance(other, Node):
            return False
        return (self.node_id == other.node_id and
                self.node_type == other.node_type and
                self.content == other.content and
                self.timestamp == other.timestamp)


class StructuredNodeExtractor:
    """从结构化字段抽取节点"""

    RECORD_TYPE_TO_NODE_TYPE = {
        'admission': NodeType.ADMISSION,
        '入院记录': NodeType.ADMISSION,
        'diagnosis': NodeType.DIAGNOSIS,
        '诊断': NodeType.DIAGNOSIS,
        'order': NodeType.ORDER,
        '医嘱': NodeType.ORDER,
        'operation': NodeType.OPERATION,
        '手术': NodeType.OPERATION,
        '手术记录': NodeType.OPERATION,
        'exam': NodeType.EXAM,
        '检查': NodeType.EXAM,
        '检查报告': NodeType.EXAM,
        'nursing': NodeType.NURSING,
        '护理': NodeType.NURSING,
        '护理记录': NodeType.NURSING,
        'course': NodeType.COURSE,
        '病程': NodeType.COURSE,
        '病程记录': NodeType.COURSE,
        'discharge': NodeType.DISCHARGE,
        '出院': NodeType.DISCHARGE,
        '出院小结': NodeType.DISCHARGE,
        'medicine': NodeType.MEDICINE,
        '用药': NodeType.MEDICINE,
        '药疗': NodeType.MEDICINE,
    }

    def extract(self, record: Dict[str, Any]) -> Optional[Node]:
        """从单条记录抽取节点"""
        record_type = record.get('record_type', '').strip().lower()
        content = record.get('content', '').strip()
        timestamp = record.get('timestamp', '')
        patient_id = record.get('patient_id', '')

        if not content:
            return None

        # 映射记录类型到节点类型
        node_type = self.RECORD_TYPE_TO_NODE_TYPE.get(record_type, NodeType.OTHER)

        # 如果没找到匹配，使用内容关键词推断
        if node_type == NodeType.OTHER:
            node_type = self._infer_node_type(content)

        node_id = self._generate_node_id(patient_id, node_type, content, timestamp)

        return Node(
            node_id=node_id,
            node_type=node_type,
            content=content,
            timestamp=timestamp,
            patient_id=patient_id,
            metadata={'source': 'structured', 'record_type': record_type}
        )

    def _infer_node_type(self, content: str) -> NodeType:
        """根据内容关键词推断节点类型"""
        content_lower = content.lower()

        if any(k in content_lower for k in ['入院', '入院记录', '入住']):
            return NodeType.ADMISSION
        if any(k in content_lower for k in ['诊断', '确诊', '患有']):
            return NodeType.DIAGNOSIS
        if any(k in content_lower for k in ['手术', '切除', '吻合']):
            return NodeType.OPERATION
        if any(k in content_lower for k in ['检查', '检验', '化验', 'ct', 'mri', '超声']):
            return NodeType.EXAM
        if any(k in content_lower for k in ['护理', '护理记录', '体温', '血压']):
            return NodeType.NURSING
        if any(k in content_lower for k in ['出院', '出院小结', '离院']):
            return NodeType.DISCHARGE
        if any(k in content_lower for k in ['医嘱', '给予', '口服', '静脉']):
            return NodeType.ORDER

        return NodeType.COURSE

    def _generate_node_id(self, patient_id: str, node_type: NodeType,
                          content: str, timestamp: str) -> str:
        """生成唯一节点ID"""
        raw = f"{patient_id}:{node_type.value}:{content[:50]}:{timestamp}"
        return hashlib.md5(raw.encode('utf-8')).hexdigest()[:12]


class UnstructuredNodeExtractor:
    """从非结构化文本抽取节点"""

    def __init__(self):
        self.parser = Parser()

    def extract(self, record: Dict[str, Any]) -> List[Node]:
        """从非结构化病程文本抽取多个节点"""
        content = record.get('content', '').strip()
        timestamp = record.get('timestamp', '')
        patient_id = record.get('patient_id', '')

        if not content:
            return []

        # 解析文本
        parsed = self.parser.parse(content)

        nodes = []
        medical_terms = parsed.get('medical_terms', {})

        # 从诊断术语创建节点
        for diag in medical_terms.get('diagnoses', []):
            node_id = self._generate_node_id(patient_id, 'diagnosis', diag, timestamp)
            nodes.append(Node(
                node_id=node_id,
                node_type=NodeType.DIAGNOSIS,
                content=diag,
                timestamp=timestamp,
                patient_id=patient_id,
                metadata={'source': 'unstructured_diag', 'negation': parsed['negation'].value}
            ))

        # 从手术术语创建节点
        for surgery in medical_terms.get('surgeries', []):
            node_id = self._generate_node_id(patient_id, 'surgery', surgery, timestamp)
            nodes.append(Node(
                node_id=node_id,
                node_type=NodeType.OPERATION,
                content=surgery,
                timestamp=timestamp,
                patient_id=patient_id,
                metadata={'source': 'unstructured_surgery'}
            ))

        # 从检查术语创建节点
        for exam in medical_terms.get('exams', []):
            node_id = self._generate_node_id(patient_id, 'exam', exam, timestamp)
            nodes.append(Node(
                node_id=node_id,
                node_type=NodeType.EXAM,
                content=exam,
                timestamp=timestamp,
                patient_id=patient_id,
                metadata={'source': 'unstructured_exam'}
            ))

        # 从药品术语创建节点
        for medicine in medical_terms.get('medicines', []):
            node_id = self._generate_node_id(patient_id, 'medicine', medicine, timestamp)
            nodes.append(Node(
                node_id=node_id,
                node_type=NodeType.MEDICINE,
                content=medicine,
                timestamp=timestamp,
                patient_id=patient_id,
                metadata={'source': 'unstructured_medicine'}
            ))

        # 如果没有提取到任何节点，创建病程记录节点
        if not nodes and content:
            node_id = self._generate_node_id(patient_id, 'course', content[:100], timestamp)
            nodes.append(Node(
                node_id=node_id,
                node_type=NodeType.COURSE,
                content=content[:200],
                timestamp=timestamp,
                patient_id=patient_id,
                metadata={'source': 'unstructured_course'}
            ))

        return nodes

    def _generate_node_id(self, patient_id: str, node_type: str,
                          content: str, timestamp: str) -> str:
        """生成唯一节点ID"""
        raw = f"{patient_id}:{node_type}:{content[:50]}:{timestamp}"
        return hashlib.md5(raw.encode('utf-8')).hexdigest()[:12]


class NodeDeduplicator:
    """节点去重合并"""

    def deduplicate(self, nodes: List[Node]) -> List[Node]:
        """合并重复节点"""
        seen = {}
        result = []

        for node in nodes:
            key = (node.node_type, node.content[:50], node.timestamp)
            if key not in seen:
                seen[key] = node
                result.append(node)
            else:
                # 保留更详细的metadata
                existing = seen[key]
                if len(node.content) > len(existing.content):
                    seen[key] = node
                    result[result.index(existing)] = node

        return result


class NodeExtractor:
    """节点抽取器 - 整合结构化和非结构化抽取"""

    def __init__(self):
        self.structured_extractor = StructuredNodeExtractor()
        self.unstructured_extractor = UnstructuredNodeExtractor()
        self.deduplicator = NodeDeduplicator()

    def extract_all(self, records: List[Dict[str, Any]]) -> List[Node]:
        """
        从所有记录中抽取节点

        Args:
            records: 病历记录列表

        Returns:
            节点列表 [node_id, node_type, content, timestamp]
        """
        all_nodes = []

        for record in records:
            # 优先使用结构化抽取
            node = self.structured_extractor.extract(record)
            if node:
                all_nodes.append(node)
            else:
                # 降级到非结构化抽取
                nodes = self.unstructured_extractor.extract(record)
                all_nodes.extend(nodes)

        # 去重
        all_nodes = self.deduplicator.deduplicate(all_nodes)

        # 按时间排序
        all_nodes.sort(key=lambda n: n.timestamp if n.timestamp else '')

        return all_nodes


def extract_nodes(records: List[Dict[str, Any]]) -> List[Node]:
    """便捷函数：抽取所有节点"""
    extractor = NodeExtractor()
    return extractor.extract_all(records)
