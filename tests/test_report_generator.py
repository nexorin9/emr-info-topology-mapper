"""
报告生成模块单元测试
"""
import os
import sys
import tempfile
import pytest

# Setup paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.node_extractor import Node, NodeType
from src.edge_builder import Edge, EdgeType
from src.gap_detector import Gap, GapType
from src.graph_analyzer import GraphAnalyzer
from src.report_generator import (
    ReportConfig, HTMLReportGenerator, generate_html_report
)


class TestReportConfig:
    """测试 ReportConfig 类"""

    def test_default_config(self):
        """测试默认配置"""
        config = ReportConfig()
        assert config.title == "病历信息流拓扑分析报告"
        assert config.author == "EMR-Info-Topology-Mapper"
        assert config.timestamp is not None

    def test_custom_config(self):
        """测试自定义配置"""
        config = ReportConfig(
            title="自定义报告",
            author="测试作者"
        )
        assert config.title == "自定义报告"
        assert config.author == "测试作者"


class TestHTMLReportGenerator:
    """测试 HTMLReportGenerator 类"""

    def setup_method(self):
        """每个测试前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()
        self.generator = HTMLReportGenerator()

    def teardown_method(self):
        """每个测试后清理"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def _create_sample_nodes(self):
        """创建示例节点"""
        return [
            Node('n1', NodeType.ADMISSION, '患者入院', '2024-01-01 08:00', 'P001'),
            Node('n2', NodeType.DIAGNOSIS, '诊断：肺炎', '2024-01-01 09:00', 'P001'),
            Node('n3', NodeType.ORDER, '开具CT检查', '2024-01-01 09:30', 'P001'),
            Node('n4', NodeType.EXAM, 'CT检查完成', '2024-01-01 11:00', 'P001'),
            Node('n5', NodeType.DISCHARGE, '患者出院', '2024-01-03 10:00', 'P001'),
        ]

    def _create_sample_edges(self, nodes):
        """创建示例边"""
        return [
            Edge('n1', 'n2', EdgeType.CAUSAL, '入院后诊断'),
            Edge('n2', 'n3', EdgeType.CAUSAL, '根据诊断开医嘱'),
            Edge('n3', 'n4', EdgeType.TEMPORAL, '按时序执行'),
            Edge('n4', 'n5', EdgeType.TEMPORAL, '检查后出院'),
        ]

    def _create_sample_gaps(self):
        """创建示例缺口"""
        return [
            Gap(GapType.BLACK_HOLE, 'n3', 'n4', '医嘱CT检查缺少执行记录', severity=4),
            Gap(GapType.DANGLING_END, 'n5', None, '出院节点悬挂', severity=2),
        ]

    def _create_sample_analysis_result(self):
        """创建示例分析结果"""
        return {
            'node_count': 5,
            'edge_count': 4,
            'component_count': 1,
            'cycle_count': 0,
            'bridge_count': 0,
            'dangling_nodes': {'only_in': ['n5'], 'only_out': []},
            'isolated_nodes': [],
        }

    def test_generate_summary(self):
        """测试摘要生成"""
        gaps = self._create_sample_gaps()
        analysis_result = self._create_sample_analysis_result()

        html = self.generator.generate_summary(analysis_result, gaps)

        assert '分析摘要' in html
        assert '节点总数' in html
        assert '5' in html  # node_count
        assert '4' in html  # edge_count

    def test_generate_gap_table_with_gaps(self):
        """测试缺口表格生成（有缺口）"""
        gaps = self._create_sample_gaps()

        html = self.generator.generate_gap_table(gaps)

        assert '缺口检测结果' in html
        assert '信息黑洞' in html
        assert '悬挂结尾' in html
        assert 'CT检查缺少执行记录' in html

    def test_generate_gap_table_no_gaps(self):
        """测试缺口表格生成（无缺口）"""
        html = self.generator.generate_gap_table([])

        assert '未检测到信息缺口' in html
        assert '病历信息流完整' in html

    def test_generate_topology_section(self):
        """测试拓扑图部分生成"""
        image_paths = {
            'topology': '/path/to/topology.png',
            'gap_summary': '/path/to/gap_summary.png',
            'timeline': '/path/to/timeline.png'
        }

        html = self.generator.generate_topology_section(image_paths)

        assert '信息流拓扑图' in html
        assert 'topology.png' in html
        assert '缺口汇总' in html
        assert '节点时序' in html

    def test_generate_creates_html_file(self):
        """测试完整 HTML 报告生成"""
        nodes = self._create_sample_nodes()
        edges = self._create_sample_edges(nodes)
        gaps = self._create_sample_gaps()
        analysis_result = self._create_sample_analysis_result()
        image_paths = {
            'topology': os.path.join(self.temp_dir, 'topology.png'),
            'gap_summary': os.path.join(self.temp_dir, 'gap_summary.png'),
            'timeline': os.path.join(self.temp_dir, 'timeline.png')
        }

        # 创建模拟图片文件
        for path in image_paths.values():
            with open(path, 'w') as f:
                f.write('fake image data')

        output_path = os.path.join(self.temp_dir, 'report.html')
        self.generator.generate(
            nodes, edges, analysis_result, gaps, image_paths, output_path
        )

        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 0

        # 验证 HTML 内容
        with open(output_path, 'r', encoding='utf-8') as f:
            content = f.read()
            assert '病历信息流拓扑分析报告' in content
            assert '分析摘要' in content
            assert '缺口检测结果' in content

    def test_generate_creates_output_directory(self):
        """测试自动创建输出目录"""
        nodes = self._create_sample_nodes()
        edges = self._create_sample_edges(nodes)
        gaps = []
        analysis_result = self._create_sample_analysis_result()
        image_paths = {}

        output_path = os.path.join(self.temp_dir, 'subdir', 'report.html')
        self.generator.generate(
            nodes, edges, analysis_result, gaps, image_paths, output_path
        )

        assert os.path.exists(output_path)

    def test_template_fallback_without_template_file(self):
        """测试当模板文件不存在时使用默认模板"""
        nodes = self._create_sample_nodes()
        edges = self._create_sample_edges(nodes)
        gaps = self._create_sample_gaps()
        analysis_result = self._create_sample_analysis_result()
        image_paths = {}

        output_path = os.path.join(self.temp_dir, 'report.html')
        self.generator.generate(
            nodes, edges, analysis_result, gaps, image_paths, output_path
        )

        assert os.path.exists(output_path)

        with open(output_path, 'r', encoding='utf-8') as f:
            content = f.read()
            # 默认模板也包含基本结构
            assert len(content) > 0

    def test_report_with_all_gap_types(self):
        """测试包含所有缺口类型的报告生成"""
        gaps = [
            Gap(GapType.BLACK_HOLE, 'n1', 'n2', '黑洞缺口', severity=4),
            Gap(GapType.DANGLING_START, 'n3', None, '悬挂开头', severity=3),
            Gap(GapType.DANGLING_END, 'n4', None, '悬挂结尾', severity=2),
            Gap(GapType.DISCONNECT, 'n5', None, '断连', severity=5),
            Gap(GapType.ORPHAN, 'n6', None, '孤立', severity=1),
            Gap(GapType.MISSING_REQUIRED, '', None, '缺少必填节点', severity=5),
            Gap(GapType.TEMPORAL_VIOLATION, 'n7', None, '时序违规', severity=5),
        ]
        analysis_result = self._create_sample_analysis_result()
        analysis_result['node_count'] = 10
        image_paths = {}

        output_path = os.path.join(self.temp_dir, 'all_gaps_report.html')
        self.generator.generate(
            [], [], analysis_result, gaps, image_paths, output_path
        )

        assert os.path.exists(output_path)

        with open(output_path, 'r', encoding='utf-8') as f:
            content = f.read()
            assert '信息黑洞' in content
            assert '悬挂开头' in content
            assert '悬挂结尾' in content
            assert '断连' in content
            assert '孤立节点' in content


class TestGenerateHTMLReportFunction:
    """测试 generate_html_report 便捷函数"""

    def setup_method(self):
        """每个测试前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """每个测试后清理"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_convenience_function_works(self):
        """测试便捷函数正常工作"""
        nodes = [
            Node('n1', NodeType.ADMISSION, '入院', '2024-01-01', 'P001'),
        ]
        edges = []
        analysis_result = {'node_count': 1, 'edge_count': 0, 'component_count': 1}
        gaps = []
        image_paths = {}

        output_path = os.path.join(self.temp_dir, 'report.html')
        generate_html_report(
            nodes, edges, analysis_result, gaps, image_paths, output_path
        )

        assert os.path.exists(output_path)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
