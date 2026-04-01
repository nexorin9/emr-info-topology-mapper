"""
数据加载模块 - 从 JSON/CSV 文件加载病历数据
"""
import json
import csv
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime


class Loader:
    """病历数据加载器"""

    SUPPORTED_FORMATS = {'.json', '.csv'}

    def __init__(self):
        self.records = []

    def load_json(self, path: str) -> List[Dict[str, Any]]:
        """加载 JSON 格式病历文件"""
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, list):
                return [self._normalize_record(r) for r in data]
            elif isinstance(data, dict):
                return [self._normalize_record(data)]
            else:
                raise ValueError(f"Unsupported JSON structure in {path}")

    def load_csv(self, path: str) -> List[Dict[str, Any]]:
        """加载 CSV 格式病历文件"""
        records = []
        with open(path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                records.append(self._normalize_record(row))
        return records

    def _normalize_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """规范化记录格式"""
        normalized = {
            'patient_id': record.get('patient_id', ''),
            'record_type': record.get('record_type', ''),
            'content': record.get('content', ''),
            'timestamp': record.get('timestamp', ''),
        }
        # 保留额外字段
        for key, value in record.items():
            if key not in normalized:
                normalized[key] = value
        return normalized

    def validate_record(self, record: Dict[str, Any]) -> bool:
        """验证记录必需字段"""
        required_fields = ['patient_id', 'record_type', 'content', 'timestamp']
        for field in required_fields:
            if field not in record or not record[field]:
                return False
        return True

    def load(self, path: str) -> List[Dict[str, Any]]:
        """自动检测文件格式并加载"""
        path_obj = Path(path)
        suffix = path_obj.suffix.lower()

        if suffix == '.json':
            return self.load_json(path)
        elif suffix == '.csv':
            return self.load_csv(path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    def load_all(self, input_path: str) -> List[Dict[str, Any]]:
        """递归加载目录下所有支持格式的文件"""
        path_obj = Path(input_path)
        all_records = []

        if path_obj.is_file():
            records = self.load(str(path_obj))
            for record in records:
                if self.validate_record(record):
                    all_records.append(record)
            return all_records
        elif path_obj.is_dir():
            for file_path in path_obj.rglob('*'):
                if file_path.is_file() and file_path.suffix.lower() in self.SUPPORTED_FORMATS:
                    try:
                        records = self.load(str(file_path))
                        for record in records:
                            if self.validate_record(record):
                                all_records.append(record)
                    except Exception as e:
                        print(f"Warning: Failed to load {file_path}: {e}")
            return all_records
        else:
            raise ValueError(f"Path not found: {input_path}")


def load_json(path: str) -> List[Dict[str, Any]]:
    """便捷函数：加载 JSON 格式病历文件"""
    loader = Loader()
    return loader.load_json(path)


def load_csv(path: str) -> List[Dict[str, Any]]:
    """便捷函数：加载 CSV 格式病历文件"""
    loader = Loader()
    return loader.load_csv(path)
