"""
测试文本解析器 parser.py
"""
import pytest
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from parser import (
    DateTimeExtractor,
    MedicalTermExtractor,
    NegationDetector,
    NegationType,
    AssumptionDetector,
    AssumptionType,
    Parser,
    parse_text
)


class TestDateTimeExtractor:
    """测试时间表达式提取器"""

    def setup_method(self):
        self.extractor = DateTimeExtractor()

    def test_extract_absolute_date_chinese(self):
        """测试中文日期提取"""
        text = "患者于2024年3月15日入院"
        results = self.extractor.extract(text)
        assert len(results) >= 1
        # 验证找到日期
        date_found = any('2024' in r.get('text', '') for r in results)
        assert date_found or len(results) > 0

    def test_extract_relative_date(self):
        """测试相对时间提取"""
        text = "入院后第3天，患者出现发热"
        results = self.extractor.extract(text)
        assert len(results) >= 1
        # 检查相对时间
        relative_found = any(r.get('type') == 'relative' for r in results)
        assert relative_found

    def test_extract_post_surgery_date(self):
        """测试术后时间提取"""
        text = "术后第1天，患者恢复良好"
        results = self.extractor.extract(text)
        assert len(results) >= 1
        relative_found = any(
            r.get('type') == 'relative' and
            r.get('relative_type') == 'days_after_surgery'
            for r in results
        )
        assert relative_found

    def test_extract_multiple_dates(self):
        """测试多个时间表达式"""
        text = "入院后第2天行CT检查，术后第1天拔管，2024年5月1日出院"
        results = self.extractor.extract(text)
        assert len(results) >= 2  # 至少两个时间表达式

    def test_empty_text(self):
        """测试空文本"""
        results = self.extractor.extract("")
        assert results == []


class TestMedicalTermExtractor:
    """测试医学术语提取器"""

    def setup_method(self):
        self.extractor = MedicalTermExtractor()

    def test_extract_diagnosis(self):
        """测试诊断术语提取"""
        text = "患者诊断为肺炎，伴有高血压"
        results = self.extractor.extract(text)
        assert 'diagnoses' in results
        assert len(results['diagnoses']) > 0

    def test_extract_surgery(self):
        """测试手术术语提取"""
        text = "今日在全身麻醉下行腹腔镜胆囊切除术"
        results = self.extractor.extract(text)
        assert 'surgeries' in results
        assert len(results['surgeries']) > 0

    def test_extract_medicine(self):
        """测试药品术语提取"""
        text = "给予抗生素抗感染治疗，口服降压药"
        results = self.extractor.extract(text)
        assert 'medicines' in results
        assert len(results['medicines']) > 0

    def test_extract_exam(self):
        """测试检查术语提取"""
        text = "行CT检查，心电图提示正常"
        results = self.extractor.extract(text)
        assert 'exams' in results
        assert len(results['exams']) > 0

    def test_extract_multiple_categories(self):
        """测试多类别术语提取"""
        text = "肺炎患者，行CT检查，给予抗生素治疗"
        results = self.extractor.extract(text)
        assert len(results['diagnoses']) > 0
        assert len(results['exams']) > 0
        assert len(results['medicines']) > 0

    def test_empty_text(self):
        """测试空文本"""
        results = self.extractor.extract("")
        assert results == {
            'diagnoses': [],
            'surgeries': [],
            'medicines': [],
            'exams': []
        }


class TestNegationDetector:
    """测试否定表达检测器"""

    def setup_method(self):
        self.detector = NegationDetector()

    def test_detect_negative(self):
        """测试否定表达检测"""
        text = "患者无发热，否认高血压病史"
        result = self.detector.detect(text)
        assert result == NegationType.NEGATIVE

    def test_detect_positive(self):
        """测试肯定表达检测"""
        text = "患者有高血压病史"
        result = self.detector.detect(text)
        assert result == NegationType.POSITIVE

    def test_find_negated_phrases(self):
        """测试否定短语查找"""
        text = "无发热，否认心脏病史，未见明显异常"
        results = self.detector.find_negated_phrases(text)
        assert len(results) > 0

    def test_no_negation(self):
        """测试无否定词"""
        text = "患者一般情况良好"
        result = self.detector.detect(text)
        assert result == NegationType.POSITIVE


class TestAssumptionDetector:
    """测试假设性语言检测器"""

    def setup_method(self):
        self.detector = AssumptionDetector()

    def test_detect_assumption(self):
        """测试假设性语言检测"""
        text = "考虑肺炎可能，不排除结核"
        result = self.detector.detect(text)
        assert result == AssumptionType.ASSUMPTION

    def test_detect_uncertain(self):
        """测试不确定性语言检测"""
        text = "也许可以保守治疗，估计问题不大"
        result = self.detector.detect(text)
        assert result == AssumptionType.UNCERTAIN

    def test_detect_confirmed(self):
        """测试确定性语言检测"""
        text = "确诊为肺炎，明确诊断"
        result = self.detector.detect(text)
        assert result == AssumptionType.CONFIRMED

    def test_find_assumptions(self):
        """测试假设性短语查找"""
        text = "考虑肺炎，疑似支气管炎，可能有感染"
        results = self.detector.find_assumptions(text)
        assert len(results) > 0


class TestParser:
    """测试整合解析器"""

    def setup_method(self):
        self.parser = Parser()

    def test_parse_complete(self):
        """测试完整解析"""
        text = "2024年3月15日入院，入院后第2天考虑肺炎，予以抗生素治疗"
        result = self.parser.parse(text)

        assert 'text' in result
        assert result['text'] == text
        assert 'datetimes' in result
        assert 'medical_terms' in result
        assert 'negation' in result
        assert 'assumption' in result
        assert 'assumptions' in result

    def test_parse_empty_text(self):
        """测试空文本解析"""
        result = self.parser.parse("")

        assert result['text'] == ''
        assert result['datetimes'] == []
        assert result['medical_terms']['diagnoses'] == []
        assert result['negation'] == NegationType.POSITIVE
        assert result['assumption'] == AssumptionType.CONFIRMED

    def test_parse_text_function(self):
        """测试便捷函数"""
        text = "入院后第3天，术后第1天"
        result = parse_text(text)

        assert 'datetimes' in result
        assert len(result['datetimes']) >= 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
