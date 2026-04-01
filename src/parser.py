"""
文本解析模块 - 解析非结构化病程文本，提取关键NLP特征
"""
import re
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from enum import Enum


class NegationType(Enum):
    """否定类型"""
    NEGATIVE = "否定"
    POSITIVE = "肯定"
    UNCERTAIN = "不确定"


class AssumptionType(Enum):
    """假设性语言类型"""
    ASSUMPTION = "假设"  # 考虑、疑似
    UNCERTAIN = "不确定"  # 可能、不排除
    CONFIRMED = "确认"  # 确诊、明确


class DateTimeExtractor:
    """时间表达式提取器"""

    # 中文日期模式
    DATE_PATTERNS = [
        r'(\d{4})年(\d{1,2})月(\d{1,2})日',
        r'(\d{4})-(\d{1,2})-(\d{1,2})',
        r'(\d{1,2})月(\d{1,2})日',
        r'(\d{1,2})/(\d{1,2})',
    ]

    # 相对时间模式
    RELATIVE_PATTERNS = [
        (r'入院后第(\d+)天', 'days_after_admission'),
        (r'术后第(\d+)天', 'days_after_surgery'),
        (r'出院前第(\d+)天', 'days_before_discharge'),
        (r'入院第(\d+)天', 'days_after_admission'),
        (r'第(\d+)天', 'days_relative'),
    ]

    def extract(self, text: str, base_date: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """从文本中提取时间表达式"""
        results = []

        # 提取绝对日期
        for pattern in self.DATE_PATTERNS:
            for match in re.finditer(pattern, text):
                try:
                    if len(match.groups()) == 3:
                        year, month, day = match.groups()
                        if len(year) == 4:
                            dt = datetime(int(year), int(month), int(day))
                        else:
                            year = base_date.year if base_date else 2024
                            dt = datetime(year, int(match.groups()[0]), int(match.groups()[1]))
                        results.append({
                            'text': match.group(),
                            'datetime': dt,
                            'type': 'absolute'
                        })
                except (ValueError, IndexError):
                    continue

        # 提取相对时间
        for pattern, rel_type in self.RELATIVE_PATTERNS:
            for match in re.finditer(pattern, text):
                days = int(match.group(1))
                results.append({
                    'text': match.group(),
                    'days': days,
                    'type': 'relative',
                    'relative_type': rel_type
                })

        return results


class MedicalTermExtractor:
    """医学术语提取器"""

    # 常见诊断词
    DIAGNOSIS_KEYWORDS = [
        '诊断', '确诊', '患有', '伴有', '合并', '并发',
        '肺炎', '肝炎', '胃炎', '肠炎', '脑炎', '心肌炎',
        '高血压', '糖尿病', '冠心病', '心律失常',
        '骨折', '挫伤', '出血', '感染',
        '肿瘤', '癌症', '恶性', '良性',
    ]

    # 手术名称常用词
    SURGERY_KEYWORDS = [
        '手术', '切除', '吻合', '移植', '修补', '引流',
        '剖腹探查', '腹腔镜', '开颅', '介入',
        '穿刺', '活检', '电除颤', '心肺复苏',
    ]

    # 药品名称常用词
    MEDICINE_KEYWORDS = [
        '给予', '口服', '静脉', '肌肉', '皮下', '泵入',
        '抗生素', '止痛药', '降压药', '降糖药', '抗凝药',
        '胰岛素', '肾上腺素', '多巴胺',
    ]

    # 检查名称常用词
    EXAM_KEYWORDS = [
        '检查', '检验', '化验', '影像', '超声', 'CT', 'MRI', 'X线',
        '心电图', '脑电图', '胃镜', '肠镜', '支气管镜',
        '血常规', '尿常规', '生化', '凝血', '免疫',
    ]

    def extract(self, text: str) -> Dict[str, List[str]]:
        """提取医学术语"""
        results = {
            'diagnoses': [],
            'surgeries': [],
            'medicines': [],
            'exams': []
        }

        for keyword in self.DIAGNOSIS_KEYWORDS:
            if keyword in text:
                # 提取包含关键词的短语
                pattern = rf'.{{0,10}}{keyword}.{{0,10}}'
                matches = re.findall(pattern, text)
                results['diagnoses'].extend(matches)

        for keyword in self.SURGERY_KEYWORDS:
            if keyword in text:
                pattern = rf'.{{0,10}}{keyword}.{{0,10}}'
                matches = re.findall(pattern, text)
                results['surgeries'].extend(matches)

        for keyword in self.MEDICINE_KEYWORDS:
            if keyword in text:
                pattern = rf'.{{0,10}}{keyword}.{{0,10}}'
                matches = re.findall(pattern, text)
                results['medicines'].extend(matches)

        for keyword in self.EXAM_KEYWORDS:
            if keyword in text:
                pattern = rf'.{{0,10}}{keyword}.{{0,10}}'
                matches = re.findall(pattern, text)
                results['exams'].extend(matches)

        # 去重
        for key in results:
            results[key] = list(set(results[key]))[:10]

        return results


class NegationDetector:
    """否定表达检测器"""

    NEGATIVE_WORDS = [
        '无', '否认', '未见', '未及', '未发现', '不存在',
        '不是', '没有', '未', '非', '不', '未查见',
        '排除', '剔除', '否定',
    ]

    def detect(self, text: str) -> NegationType:
        """检测否定表达"""
        for word in self.NEGATIVE_WORDS:
            if word in text:
                return NegationType.NEGATIVE
        return NegationType.POSITIVE

    def find_negated_phrases(self, text: str) -> List[str]:
        """找出被否定的短语"""
        negated = []
        for word in self.NEGATIVE_WORDS:
            if word in text:
                # 提取否定词前后的上下文
                pattern = rf'{word}[^，。,.!?！]{{0,20}}'
                matches = re.findall(pattern, text)
                negated.extend([f"{word}{m}" for m in matches])
        return negated[:20]


class AssumptionDetector:
    """假设性语言检测器"""

    ASSUMPTION_WORDS = {
        'assumption': ['考虑', '疑似', '可能', '不排除', '需排除', '高度怀疑', '拟诊'],
        'uncertain': ['也许', '或许', '大概', '估计', '推测'],
        'confirmed': ['确诊', '明确', '确定', '证实'],
    }

    def detect(self, text: str) -> AssumptionType:
        """检测假设性语言"""
        for word in self.ASSUMPTION_WORDS.get('assumption', []):
            if word in text:
                return AssumptionType.ASSUMPTION
        for word in self.ASSUMPTION_WORDS.get('uncertain', []):
            if word in text:
                return AssumptionType.UNCERTAIN
        for word in self.ASSUMPTION_WORDS.get('confirmed', []):
            if word in text:
                return AssumptionType.CONFIRMED
        return AssumptionType.CONFIRMED  # 默认认为是确认的表达

    def find_assumptions(self, text: str) -> List[str]:
        """找出假设性短语"""
        assumptions = []
        for category, words in self.ASSUMPTION_WORDS.items():
            for word in words:
                if word in text:
                    pattern = rf'.{{0,10}}{word}.{{0,15}}'
                    matches = re.findall(pattern, text)
                    assumptions.extend(matches)
        return list(set(assumptions))[:15]


class Parser:
    """文本解析器 - 整合以上组件"""

    def __init__(self):
        self.datetime_extractor = DateTimeExtractor()
        self.medical_term_extractor = MedicalTermExtractor()
        self.negation_detector = NegationDetector()
        self.assumption_detector = AssumptionDetector()

    def parse(self, text: str, base_date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        解析文本，返回结构化结果

        Returns:
            {
                'text': str,  # 原文本
                'datetimes': List[Dict],  # 时间表达式
                'medical_terms': Dict[str, List[str]],  # 医学术语
                'negation': NegationType,  # 否定类型
                'negated_phrases': List[str],  # 被否定的短语
                'assumption': AssumptionType,  # 假设性语言类型
                'assumptions': List[str],  # 假设性短语
            }
        """
        if not text:
            return {
                'text': '',
                'datetimes': [],
                'medical_terms': {'diagnoses': [], 'surgeries': [], 'medicines': [], 'exams': []},
                'negation': NegationType.POSITIVE,
                'negated_phrases': [],
                'assumption': AssumptionType.CONFIRMED,
                'assumptions': []
            }

        datetimes = self.datetime_extractor.extract(text, base_date)
        medical_terms = self.medical_term_extractor.extract(text)
        negation = self.negation_detector.detect(text)
        negated_phrases = self.negation_detector.find_negated_phrases(text)
        assumption = self.assumption_detector.detect(text)
        assumptions = self.assumption_detector.find_assumptions(text)

        return {
            'text': text,
            'datetimes': datetimes,
            'medical_terms': medical_terms,
            'negation': negation,
            'negated_phrases': negated_phrases,
            'assumption': assumption,
            'assumptions': assumptions
        }


def parse_text(text: str, base_date: Optional[datetime] = None) -> Dict[str, Any]:
    """便捷函数：解析文本"""
    parser = Parser()
    return parser.parse(text, base_date)
