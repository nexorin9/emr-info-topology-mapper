"""
数据加载模块单元测试
"""
import os
import sys
import tempfile
import pytest
import json
import csv

# Setup paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.loader import Loader, load_json, load_csv


class TestLoader:
    """测试 Loader 类"""

    def setup_method(self):
        """每个测试前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()
        self.loader = Loader()

    def _create_temp_json(self, data, filename='test.json'):
        """创建临时 JSON 文件"""
        path = os.path.join(self.temp_dir, filename)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        return path

    def _create_temp_csv(self, data, filename='test.csv'):
        """创建临时 CSV 文件"""
        path = os.path.join(self.temp_dir, filename)
        with open(path, 'w', encoding='utf-8', newline='') as f:
            if data:
                writer = csv.DictWriter(f, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
        return path


class TestLoaderLoadJSON(TestLoader):
    """测试 JSON 加载功能"""

    def test_load_json_list(self):
        """测试加载 JSON 数组格式"""
        data = [
            {'patient_id': 'P001', 'record_type': '入院记录',
             'content': '患者入院', 'timestamp': '2024-03-15'},
            {'patient_id': 'P001', 'record_type': '诊断',
             'content': '肺炎', 'timestamp': '2024-03-15'},
        ]
        path = self._create_temp_json(data)
        records = self.loader.load_json(path)
        assert len(records) == 2
        assert records[0]['patient_id'] == 'P001'

    def test_load_json_dict(self):
        """测试加载 JSON 对象格式"""
        data = {
            'patient_id': 'P001', 'record_type': '入院记录',
            'content': '患者入院', 'timestamp': '2024-03-15'
        }
        path = self._create_temp_json(data)
        records = self.loader.load_json(path)
        assert len(records) == 1
        assert records[0]['patient_id'] == 'P001'

    def test_load_json_normalizes_record(self):
        """测试加载时规范化记录"""
        data = [{'patient_id': 'P001', 'record_type': '入院',
                 'content': '患者入院', 'timestamp': '2024-03-15'}]
        path = self._create_temp_json(data)
        records = self.loader.load_json(path)
        # 验证规范化后的字段
        assert 'patient_id' in records[0]
        assert 'record_type' in records[0]
        assert 'content' in records[0]
        assert 'timestamp' in records[0]


class TestLoaderLoadCSV(TestLoader):
    """测试 CSV 加载功能"""

    def test_load_csv(self):
        """测试加载 CSV 文件"""
        data = [
            {'patient_id': 'P001', 'record_type': '入院记录',
             'content': '患者入院', 'timestamp': '2024-03-15'},
            {'patient_id': 'P001', 'record_type': '诊断',
             'content': '肺炎', 'timestamp': '2024-03-15'},
        ]
        path = self._create_temp_csv(data)
        records = self.loader.load_csv(path)
        assert len(records) == 2
        assert records[0]['patient_id'] == 'P001'

    def test_load_csv_normalizes_record(self):
        """测试 CSV 加载时规范化记录"""
        data = [
            {'patient_id': 'P001', 'record_type': '入院',
             'content': '患者入院', 'timestamp': '2024-03-15'},
        ]
        path = self._create_temp_csv(data)
        records = self.loader.load_csv(path)
        assert 'patient_id' in records[0]
        assert 'record_type' in records[0]
        assert 'content' in records[0]
        assert 'timestamp' in records[0]


class TestLoaderValidateRecord(TestLoader):
    """测试记录验证功能"""

    def test_validate_record_valid(self):
        """测试有效记录"""
        record = {
            'patient_id': 'P001',
            'record_type': '入院记录',
            'content': '患者入院',
            'timestamp': '2024-03-15'
        }
        assert self.loader.validate_record(record) is True

    def test_validate_record_missing_patient_id(self):
        """测试缺少 patient_id"""
        record = {
            'record_type': '入院记录',
            'content': '患者入院',
            'timestamp': '2024-03-15'
        }
        assert self.loader.validate_record(record) is False

    def test_validate_record_missing_record_type(self):
        """测试缺少 record_type"""
        record = {
            'patient_id': 'P001',
            'content': '患者入院',
            'timestamp': '2024-03-15'
        }
        assert self.loader.validate_record(record) is False

    def test_validate_record_empty_content(self):
        """测试空 content"""
        record = {
            'patient_id': 'P001',
            'record_type': '入院记录',
            'content': '',
            'timestamp': '2024-03-15'
        }
        assert self.loader.validate_record(record) is False

    def test_validate_record_missing_timestamp(self):
        """测试缺少 timestamp"""
        record = {
            'patient_id': 'P001',
            'record_type': '入院记录',
            'content': '患者入院'
        }
        assert self.loader.validate_record(record) is False


class TestLoaderLoad(TestLoader):
    """测试自动格式检测加载"""

    def test_load_json_format(self):
        """测试加载 .json 文件"""
        data = [{'patient_id': 'P001', 'record_type': '入院',
                 'content': '入院', 'timestamp': '2024-03-15'}]
        path = self._create_temp_json(data, 'test.json')
        records = self.loader.load(path)
        assert len(records) == 1

    def test_load_csv_format(self):
        """测试加载 .csv 文件"""
        data = [{'patient_id': 'P001', 'record_type': '入院',
                 'content': '入院', 'timestamp': '2024-03-15'}]
        path = self._create_temp_csv(data, 'test.csv')
        records = self.loader.load(path)
        assert len(records) == 1

    def test_load_unsupported_format(self):
        """测试不支持的文件格式"""
        path = os.path.join(self.temp_dir, 'test.txt')
        with open(path, 'w') as f:
            f.write('some text')
        with pytest.raises(ValueError, match="Unsupported file format"):
            self.loader.load(path)


class TestLoaderLoadAll(TestLoader):
    """测试目录递归加载"""

    def test_load_all_file(self):
        """测试加载单个文件"""
        data = [
            {'patient_id': 'P001', 'record_type': '入院',
             'content': '入院', 'timestamp': '2024-03-15'},
        ]
        path = self._create_temp_json(data, 'single.json')
        records = self.loader.load_all(path)
        assert len(records) == 1

    def test_load_all_directory(self):
        """测试加载目录下所有文件"""
        self._create_temp_json(
            [{'patient_id': 'P001', 'record_type': '入院',
              'content': '入院', 'timestamp': '2024-03-15'}],
            'file1.json'
        )
        self._create_temp_csv(
            [{'patient_id': 'P001', 'record_type': '诊断',
              'content': '肺炎', 'timestamp': '2024-03-15'}],
            'file2.csv'
        )
        records = self.loader.load_all(self.temp_dir)
        assert len(records) == 2

    def test_load_all_skips_invalid(self):
        """测试跳过无效记录"""
        valid_path = self._create_temp_json(
            [{'patient_id': 'P001', 'record_type': '入院',
              'content': '入院', 'timestamp': '2024-03-15'}],
            'valid.json'
        )
        invalid_path = self._create_temp_json(
            [{'record_type': '入院', 'content': '入院', 'timestamp': '2024-03-15'}],
            'invalid.json'  # 缺少 patient_id
        )
        records = self.loader.load_all(self.temp_dir)
        # 只有有效的被加载
        assert len(records) == 1

    def test_load_all_nonexistent_path(self):
        """测试不存在的路径"""
        with pytest.raises(ValueError, match="Path not found"):
            self.loader.load_all(os.path.join(self.temp_dir, 'nonexistent'))


class TestConvenienceFunctions(TestLoader):
    """测试便捷函数"""

    def test_load_json_function(self):
        """测试 load_json 便捷函数"""
        data = [{'patient_id': 'P001', 'record_type': '入院',
                 'content': '入院', 'timestamp': '2024-03-15'}]
        path = self._create_temp_json(data)
        records = load_json(path)
        assert len(records) == 1
        assert records[0]['patient_id'] == 'P001'

    def test_load_csv_function(self):
        """测试 load_csv 便捷函数"""
        data = [{'patient_id': 'P001', 'record_type': '入院',
                 'content': '入院', 'timestamp': '2024-03-15'}]
        path = self._create_temp_csv(data)
        records = load_csv(path)
        assert len(records) == 1
        assert records[0]['patient_id'] == 'P001'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])