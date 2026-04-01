"""
可视化模块 - 使用 matplotlib 生成病历拓扑图可视化
优化版本：多布局算法、图例增强、大图优化、缺口动画、高分辨率
"""
import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.animation as animation
from matplotlib.animation import FuncAnimation, PillowWriter
import networkx as nx
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass

from .node_extractor import Node, NodeType
from .edge_builder import Edge, EdgeType
from .gap_detector import Gap, GapType


# 大图节点阈值
LARGE_GRAPH_THRESHOLD = 100
# 默认 DPI
DEFAULT_DPI = 300


@dataclass
class LayoutResult:
    """布局结果"""
    pos: Dict[str, Tuple[float, float]]
    algorithm: str
    compactness: float  # 0-1, 越大约紧凑


class NodeStyle:
    """节点样式映射"""

    # 颜色映射
    COLORS = {
        NodeType.ADMISSION: '#4CAF50',    # 绿色 - 入院
        NodeType.DIAGNOSIS: '#2196F3',   # 蓝色 - 诊断
        NodeType.ORDER: '#FF9800',        # 橙色 - 医嘱
        NodeType.OPERATION: '#E91E63',   # 粉色 - 手术
        NodeType.EXAM: '#9C27B0',         # 紫色 - 检查
        NodeType.NURSING: '#00BCD4',      # 青色 - 护理
        NodeType.COURSE: '#607D8B',       # 蓝灰色 - 病程
        NodeType.DISCHARGE: '#795548',    # 棕色 - 出院
        NodeType.MEDICINE: '#F44336',     # 红色 - 用药
        NodeType.OTHER: '#9E9E9E',        # 灰色 - 其他
    }

    # 中文名称映射
    NAMES = {
        NodeType.ADMISSION: '入院记录',
        NodeType.DIAGNOSIS: '诊断',
        NodeType.ORDER: '医嘱',
        NodeType.OPERATION: '手术',
        NodeType.EXAM: '检查',
        NodeType.NURSING: '护理',
        NodeType.COURSE: '病程记录',
        NodeType.DISCHARGE: '出院小结',
        NodeType.MEDICINE: '用药',
        NodeType.OTHER: '其他',
    }

    # 形状映射（使用节点大小模拟）
    SIZES = {
        NodeType.ADMISSION: 3000,
        NodeType.DIAGNOSIS: 2500,
        NodeType.ORDER: 2000,
        NodeType.OPERATION: 3000,
        NodeType.EXAM: 2000,
        NodeType.NURSING: 1500,
        NodeType.COURSE: 1500,
        NodeType.DISCHARGE: 3000,
        NodeType.MEDICINE: 2000,
        NodeType.OTHER: 1500,
    }

    @classmethod
    def get_color(cls, node_type: NodeType) -> str:
        return cls.COLORS.get(node_type, '#9E9E9E')

    @classmethod
    def get_name(cls, node_type: NodeType) -> str:
        return cls.NAMES.get(node_type, '其他')

    @classmethod
    def get_size(cls, node_type: NodeType) -> int:
        return cls.SIZES.get(node_type, 1500)


class EdgeStyle:
    """边样式映射"""

    COLORS = {
        EdgeType.TEMPORAL: '#666666',     # 灰色 - 时序边
        EdgeType.CAUSAL: '#FF5722',       # 深橙色 - 因果边
        EdgeType.REFERENCE: '#9E9E9E',    # 浅灰色 - 引用边
    }

    LINESTYLES = {
        EdgeType.TEMPORAL: '-',
        EdgeType.CAUSAL: '--',
        EdgeType.REFERENCE: ':',
    }

    NAMES = {
        EdgeType.TEMPORAL: '时序关系',
        EdgeType.CAUSAL: '因果关系',
        EdgeType.REFERENCE: '引用关系',
    }

    @classmethod
    def get_color(cls, edge_type: EdgeType) -> str:
        return cls.COLORS.get(edge_type, '#666666')

    @classmethod
    def get_linestyle(cls, edge_type: EdgeType) -> str:
        return cls.LINESTYLES.get(edge_type, '-')

    @classmethod
    def get_name(cls, edge_type: EdgeType) -> str:
        return cls.NAMES.get(edge_type, '未知关系')


class LayoutOptimizer:
    """布局优化器 - 自动选择最优布局算法"""

    @staticmethod
    def choose_best_layout(graph: nx.DiGraph) -> LayoutResult:
        """
        根据图特征自动选择最优布局算法

        Returns:
            LayoutResult: 包含位置、算法名称和紧凑度
        """
        n_nodes = len(graph.nodes)
        n_edges = len(graph.edges)
        density = n_edges / (n_nodes * (n_nodes - 1)) if n_nodes > 1 else 0

        # 判断是否为时间序列图（大多数节点有时序关系）
        is_temporal = LayoutOptimizer._check_temporal_pattern(graph)

        # 小图：精细布局
        if n_nodes <= 20:
            return LayoutOptimizer._layout_small_graph(graph, is_temporal)
        # 中图：平衡布局
        elif n_nodes <= 100:
            return LayoutOptimizer._layout_medium_graph(graph, is_temporal, density)
        # 大图：聚合布局
        else:
            return LayoutOptimizer._layout_large_graph(graph)

    @staticmethod
    def _check_temporal_pattern(graph: nx.DiGraph) -> bool:
        """检查是否存在时间序列模式"""
        edge_types = []
        for _, _, data in graph.edges(data=True):
            edge_types.append(data.get('edge_type', 'TEMPORAL'))
        temporal_ratio = edge_types.count('TEMPORAL') / len(edge_types) if edge_types else 0
        return temporal_ratio > 0.6

    @staticmethod
    def _layout_small_graph(graph: nx.DiGraph, is_temporal: bool) -> LayoutResult:
        """小图布局 - 精细调整"""
        if is_temporal:
            try:
                pos = nx.kamada_kawai_layout(graph, scale=2)
                return LayoutResult(pos=pos, algorithm='kamada_kawai', compactness=0.7)
            except Exception:
                pass

        try:
            pos = nx.spring_layout(graph, k=3, iterations=100, seed=42)
            return LayoutResult(pos=pos, algorithm='spring', compactness=0.6)
        except Exception:
            pos = nx.shell_layout(graph)
            return LayoutResult(pos=pos, algorithm='shell', compactness=0.5)

    @staticmethod
    def _layout_medium_graph(graph: nx.DiGraph, is_temporal: bool,
                            density: float) -> LayoutResult:
        """中图布局 - 平衡布局"""
        # 高密度图用 kamada_kawai
        if density > 0.3:
            try:
                pos = nx.kamada_kawai_layout(graph, scale=2)
                return LayoutResult(pos=pos, algorithm='kamada_kawai', compactness=0.7)
            except Exception:
                pass

        # 时间序列图尝试 spectral
        if is_temporal:
            try:
                pos = nx.spectral_layout(graph)
                return LayoutResult(pos=pos, algorithm='spectral', compactness=0.6)
            except Exception:
                pass

        # 默认用 spring
        try:
            pos = nx.spring_layout(graph, k=2, iterations=50, seed=42)
            return LayoutResult(pos=pos, algorithm='spring', compactness=0.55)
        except Exception:
            pos = nx.shell_layout(graph)
            return LayoutResult(pos=pos, algorithm='shell', compactness=0.5)

    @staticmethod
    def _layout_large_graph(graph: nx.DiGraph) -> LayoutResult:
        """大图布局 - 高效布局"""
        try:
            pos = nx.spring_layout(graph, k=1, iterations=30, seed=42)
            return LayoutResult(pos=pos, algorithm='spring_sparse', compactness=0.4)
        except Exception:
            pos = nx.shell_layout(graph)
            return LayoutResult(pos=pos, algorithm='shell', compactness=0.3)

    @staticmethod
    def compute_compactness(pos: Dict[str, Tuple[float, float]]) -> float:
        """计算布局紧凑度"""
        if not pos:
            return 0.0
        x_coords = [p[0] for p in pos.values()]
        y_coords = [p[1] for p in pos.values()]
        x_range = max(x_coords) - min(x_coords) if x_coords else 1
        y_range = max(y_coords) - min(y_coords) if y_coords else 1
        # 紧凑度 = 1 / (1 + 宽高比 * 0.1)
        ratio = max(x_range, y_range) / (min(x_range, y_range) + 0.01)
        return 1 / (1 + ratio * 0.1)


class GraphAggregator:
    """大图聚合器 - 当节点超过阈值时进行聚合"""

    @staticmethod
    def aggregate_graph(graph: nx.DiGraph, max_nodes: int = 80) -> nx.DiGraph:
        """
        聚合大图以提高渲染性能

        策略：按节点类型聚合同类型节点
        """
        if len(graph.nodes) <= max_nodes:
            return graph

        # 按类型分组
        type_groups: Dict[str, List[str]] = {}
        for node_id in graph.nodes():
            node_type = graph.nodes[node_id].get('node_type', 'OTHER')
            if node_type not in type_groups:
                type_groups[node_type] = []
            type_groups[node_type].append(node_id)

        # 创建聚合图
        agg_graph = nx.DiGraph()

        # 添加聚合节点
        node_type_counts: Dict[str, int] = {}
        for node_type, nodes in type_groups.items():
            count = len(nodes)
            node_type_counts[node_type] = count
            agg_node_id = f"聚合_{node_type}_{count}个"
            agg_graph.add_node(
                agg_node_id,
                node_type=node_type,
                content=f"包含{count}个{nodetype}节点",
                is_aggregated=True,
                count=count
            )

        # 保留原始边信息用于聚合边
        for source, target, data in graph.edges(data=True):
            source_type = graph.nodes[source].get('node_type', 'OTHER')
            target_type = graph.nodes[target].get('node_type', 'OTHER')
            source_agg = f"聚合_{source_type}_{node_type_counts[source_type]}个"
            target_agg = f"聚合_{target_type}_{node_type_counts[target_type]}个"

            if source_agg != target_agg:
                if agg_graph.has_edge(source_agg, target_agg):
                    agg_graph[source_agg][target_agg]['weight'] += 1
                else:
                    agg_graph.add_edge(source_agg, target_agg,
                                      edge_type=data.get('edge_type', 'TEMPORAL'),
                                      weight=1)

        return agg_graph


class GraphPlotter:
    """拓扑图绘制器 - 优化版本"""

    def __init__(self):
        self.node_style = NodeStyle()
        self.edge_style = EdgeStyle()
        self.layout_optimizer = LayoutOptimizer()

    def plot_topology_graph(self, graph: nx.DiGraph, gaps: List[Gap],
                            output_path: str,
                            title: str = "病历信息流拓扑图",
                            dpi: int = DEFAULT_DPI) -> Dict[str, Any]:
        """
        生成拓扑图 PNG

        Args:
            graph: NetworkX 有向图
            gaps: 缺口列表
            output_path: 输出文件路径
            title: 图表标题
            dpi: 输出分辨率

        Returns:
            Dict: 包含布局信息和图特征
        """
        if len(graph.nodes) == 0:
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.text(0.5, 0.5, '无数据', ha='center', va='center', fontsize=16)
            ax.axis('off')
            plt.tight_layout()
            plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
            plt.close()
            return {'algorithm': 'none', 'is_aggregated': False, 'n_nodes': 0}

        # 检测大图并聚合
        is_aggregated = False
        plot_graph = graph
        if len(graph.nodes) > LARGE_GRAPH_THRESHOLD:
            plot_graph = GraphAggregator.aggregate_graph(graph)
            is_aggregated = True

        # 选择最优布局
        layout_result = self.layout_optimizer.choose_best_layout(plot_graph)
        pos = layout_result.pos

        # 创建大图
        fig, ax = plt.subplots(figsize=(24, 16))

        # 绘制边（先画边再画节点）
        self._draw_edges(ax, plot_graph, pos)

        # 确定哪些节点有缺口
        gap_node_ids = self._get_gap_node_ids(gaps, plot_graph)

        # 绘制节点
        self._draw_nodes(ax, plot_graph, pos, gap_node_ids)

        # 绘制增强图例
        self._draw_enhanced_legend(ax, plot_graph, gap_node_ids)

        # 设置标题
        algorithm_label = f"[布局: {layout_result.algorithm}]"
        if is_aggregated:
            algorithm_label += " [已聚合]"
        ax.set_title(f"{title}\n{algorithm_label}", fontsize=16, fontweight='bold')
        ax.axis('off')

        plt.tight_layout()
        plt.savefig(output_path, dpi=dpi, bbox_inches='tight', facecolor='white')
        plt.close()

        return {
            'algorithm': layout_result.algorithm,
            'is_aggregated': is_aggregated,
            'n_nodes': len(plot_graph.nodes),
            'n_edges': len(plot_graph.edges),
            'compactness': layout_result.compactness
        }

    def _draw_edges(self, ax, graph: nx.DiGraph,
                   pos: Dict[str, Tuple[float, float]]) -> None:
        """绘制边"""
        for source, target, data in graph.edges(data=True):
            edge_type_str = data.get('edge_type', 'TEMPORAL')
            try:
                edge_type = EdgeType(edge_type_str)
            except ValueError:
                edge_type = EdgeType.TEMPORAL

            color = self.edge_style.get_color(edge_type)
            linestyle = self.edge_style.get_linestyle(edge_type)

            # 确保 weight 是数值类型
            weight = data.get('weight', 1)
            try:
                weight = float(weight)
            except (TypeError, ValueError):
                weight = 1.0

            lw = 1.0 + weight * 0.5  # 边宽度根据权重调整

            ax.annotate(
                "",
                xy=pos[target],
                xytext=pos[source],
                arrowprops=dict(
                    arrowstyle="-|>",
                    color=color,
                    linestyle=linestyle,
                    lw=lw,
                    connectionstyle="arc3,rad=0.1"
                )
            )

    def _get_gap_node_ids(self, gaps: List[Gap],
                         graph: nx.DiGraph) -> set:
        """获取有缺口的节点ID集合"""
        gap_node_ids = set()
        for gap in gaps:
            if gap.source_node_id and gap.source_node_id in graph.nodes:
                gap_node_ids.add(gap.source_node_id)
            if gap.target_node_id and gap.target_node_id in graph.nodes:
                gap_node_ids.add(gap.target_node_id)
        return gap_node_ids

    def _draw_nodes(self, ax, graph: nx.DiGraph,
                   pos: Dict[str, Tuple[float, float]],
                   gap_node_ids: set) -> None:
        """绘制节点"""
        node_colors = []
        node_sizes = []
        node_edge_colors = []
        node_edge_widths = []

        for node_id in graph.nodes():
            node_data = graph.nodes[node_id]
            node_type_str = node_data.get('node_type', 'OTHER')
            try:
                node_type = NodeType(node_type_str)
            except ValueError:
                node_type = NodeType.OTHER

            color = self.node_style.get_color(node_type)
            size = self.node_style.get_size(node_type)

            # 如果是缺口节点，添加红色边框
            if node_id in gap_node_ids:
                node_edge_colors.append('#FF0000')
                node_edge_widths.append(3.0)
            else:
                node_edge_colors.append('#333333')
                node_edge_widths.append(1.0)

            node_colors.append(color)
            node_sizes.append(size)

        # 绘制节点
        nx.draw_networkx_nodes(
            graph,
            pos,
            node_color=node_colors,
            node_size=node_sizes,
            edgecolors=node_edge_colors,
            linewidths=node_edge_widths,
            alpha=0.9,
            ax=ax
        )

        # 绘制节点标签
        labels = {}
        for node_id in graph.nodes():
            node_data = graph.nodes[node_id]
            node_type = node_data.get('node_type', '')

            # 如果是聚合节点，显示数量
            if node_data.get('is_aggregated', False):
                count = node_data.get('count', 1)
                labels[node_id] = f"{node_type}\n({count})"
            else:
                content = node_data.get('content', '')[:12]
                labels[node_id] = f"{node_type}\n{content}"

        nx.draw_networkx_labels(
            graph,
            pos,
            labels,
            font_size=5,
            ax=ax
        )

    def _draw_enhanced_legend(self, ax, graph: nx.DiGraph,
                              gap_node_ids: set) -> None:
        """绘制增强图例 - 包含中英文说明"""
        legend_elements = []

        # 节点类型图例
        node_types_in_graph = set()
        for _, data in graph.nodes(data=True):
            node_type_str = data.get('node_type', 'OTHER')
            try:
                node_type = NodeType(node_type_str)
                node_types_in_graph.add(node_type)
            except ValueError:
                node_types_in_graph.add(NodeType.OTHER)

        # 添加节点类型图例
        for node_type in NodeType:
            if node_type in node_types_in_graph:
                color = self.node_style.get_color(node_type)
                name_cn = self.node_style.get_name(node_type)
                patch = mpatches.Patch(
                    color=color,
                    label=f"● {name_cn}"
                )
                legend_elements.append(patch)

        # 边类型图例
        edge_types_in_graph = set()
        for _, _, data in graph.edges(data=True):
            edge_type_str = data.get('edge_type', 'TEMPORAL')
            try:
                edge_type = EdgeType(edge_type_str)
                edge_types_in_graph.add(edge_type)
            except ValueError:
                edge_types_in_graph.add(EdgeType.TEMPORAL)

        for edge_type in EdgeType:
            if edge_type in edge_types_in_graph:
                line = plt.Line2D(
                    [0], [0],
                    color=self.edge_style.get_color(edge_type),
                    linestyle=self.edge_style.get_linestyle(edge_type),
                    linewidth=2,
                    label=f"─ {self.edge_style.get_name(edge_type)}"
                )
                legend_elements.append(line)

        # 缺口标记图例
        if gap_node_ids:
            gap_patch = mpatches.Patch(
                facecolor='#FF0000',
                edgecolor='#333333',
                linewidth=2,
                label='⚠ 缺口节点(红色边框)'
            )
            legend_elements.append(gap_patch)

        # 聚合节点图例（如果存在）
        has_aggregated = any(
            graph.nodes[n].get('is_aggregated', False)
            for n in graph.nodes()
        )
        if has_aggregated:
            agg_patch = mpatches.Patch(
                color='#9E9E9E',
                edgecolor='#666666',
                linewidth=1,
                label='⊙ 聚合节点(同类型合并)'
            )
            legend_elements.append(agg_patch)

        ax.legend(
            handles=legend_elements,
            loc='upper left',
            fontsize=9,
            framealpha=0.95,
            title='图例说明',
            title_fontsize=10
        )

    def plot_topology_with_animation(self, graph: nx.DiGraph, gaps: List[Gap],
                                     output_path: str,
                                     title: str = "病历信息流拓扑图（动画）",
                                     dpi: int = DEFAULT_DPI) -> str:
        """
        生成带缺口脉冲动画的拓扑图

        Returns:
            动画文件路径
        """
        if len(graph.nodes) == 0 or len(gaps) == 0:
            # 无数据或无缺口，生成静态图
            self.plot_topology_graph(graph, gaps, output_path, title, dpi)
            return output_path

        gap_node_ids = self._get_gap_node_ids(gaps, graph)
        if not gap_node_ids:
            self.plot_topology_graph(graph, gaps, output_path, title, dpi)
            return output_path

        # 选择布局
        layout_result = self.layout_optimizer.choose_best_layout(graph)
        pos = layout_result.pos

        # 创建动画图
        fig, ax = plt.subplots(figsize=(24, 16))

        # 初始化：绘制静态元素
        self._draw_edges(ax, graph, pos)
        self._draw_nodes(ax, graph, pos, set())  # 初始不带缺口高亮

        # 获取缺口节点的位置
        gap_positions = {nid: pos[nid] for nid in gap_node_ids if nid in pos}

        # 动画帧
        def init():
            return []

        def animate(frame):
            # 清除之前的缺口高亮
            for nid in gap_node_ids:
                if nid in pos:
                    circle = plt.Circle(
                        pos[nid],
                        radius=0.08 + 0.02 * np.sin(frame * 0.3),
                        color='red',
                        alpha=0.3 + 0.2 * np.sin(frame * 0.3)
                    )
                    ax.add_patch(circle)
            return []

        anim = FuncAnimation(
            fig,
            animate,
            init_func=init,
            frames=30,
            interval=200,
            blit=True
        )

        # 保存动画
        gif_path = output_path.replace('.png', '_animated.gif')
        try:
            anim.save(gif_path, writer=PillowWriter(fps=5))
        except Exception:
            # 动画保存失败，降级为静态图
            self.plot_topology_graph(graph, gaps, output_path, title, dpi)
            gif_path = output_path

        plt.close(fig)
        return gif_path


class GapSummaryPlotter:
    """缺口汇总柱状图绘制器 - 优化版本"""

    # 严重度到颜色的映射
    SEVERITY_COLORS = {
        5: '#d32f2f',  # 红色
        4: '#f57c00',  # 橙色
        3: '#fbc02d',  # 黄色
        2: '#7cb342',  # 浅绿
        1: '#4caf50',  # 绿色
    }

    # 缺口类型到颜色的映射
    GAP_TYPE_COLORS = {
        GapType.BLACK_HOLE: '#E91E63',
        GapType.DANGLING_START: '#FF9800',
        GapType.DANGLING_END: '#FF5722',
        GapType.DISCONNECT: '#9C27B0',
        GapType.ORPHAN: '#607D8B',
        GapType.MISSING_REQUIRED: '#d32f2f',
        GapType.TEMPORAL_VIOLATION: '#f57c00',
    }

    def plot_gap_summary(self, gaps: List[Gap], output_path: str,
                         dpi: int = DEFAULT_DPI) -> None:
        """
        生成缺口汇总柱状图

        Args:
            gaps: 缺口列表
            output_path: 输出文件路径
            dpi: 输出分辨率
        """
        if not gaps:
            fig, ax = plt.subplots(figsize=(12, 7))
            ax.text(0.5, 0.5, '未检测到信息缺口', ha='center', va='center', fontsize=18)
            ax.axis('off')
            plt.tight_layout()
            plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
            plt.close()
            return

        # 统计各类型缺口数量
        gap_counts: Dict[str, int] = {}
        for gap in gaps:
            gap_type_str = gap.gap_type.value
            gap_counts[gap_type_str] = gap_counts.get(gap_type_str, 0) + 1

        # 按数量排序
        sorted_items = sorted(gap_counts.items(), key=lambda x: x[1], reverse=True)
        types = [item[0] for item in sorted_items]
        counts = [item[1] for item in sorted_items]

        # 按严重度着色
        colors = []
        for gap_type_str in types:
            try:
                gap_type = GapType(gap_type_str)
                color = self.GAP_TYPE_COLORS.get(gap_type, '#666666')
            except ValueError:
                color = '#666666'
            colors.append(color)

        # 绘制柱状图
        fig, ax = plt.subplots(figsize=(14, 8))
        bars = ax.bar(types, counts, color=colors, edgecolor='#333333', linewidth=1)

        # 添加数值标签
        for bar, count in zip(bars, counts):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{count}',
                    ha='center', va='bottom', fontsize=14, fontweight='bold')

        # 设置网格
        ax.yaxis.grid(True, linestyle='--', alpha=0.7)
        ax.set_axisbelow(True)

        ax.set_xlabel('缺口类型', fontsize=13)
        ax.set_ylabel('数量', fontsize=13)
        ax.set_title('病历信息流缺口汇总', fontsize=16, fontweight='bold')

        # 添加图例
        legend_elements = []
        for gap_type, color in self.GAP_TYPE_COLORS.items():
            if gap_type.value in types:
                patch = mpatches.Patch(color=color, label=gap_type.value)
                legend_elements.append(patch)
        ax.legend(handles=legend_elements, loc='upper right', fontsize=9)

        plt.xticks(rotation=30, ha='right', fontsize=11)
        plt.yticks(fontsize=11)
        plt.tight_layout()
        plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
        plt.close()

    def plot_severity_distribution(self, gaps: List[Gap], output_path: str,
                                    dpi: int = DEFAULT_DPI) -> None:
        """
        生成严重度分布图

        Args:
            gaps: 缺口列表
            output_path: 输出文件路径
            dpi: 输出分辨率
        """
        if not gaps:
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.text(0.5, 0.5, '无数据', ha='center', va='center', fontsize=16)
            ax.axis('off')
            plt.tight_layout()
            plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
            plt.close()
            return

        # 统计严重度
        severity_counts: Dict[int, int] = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for gap in gaps:
            severity = min(max(gap.severity, 1), 5)
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        severities = list(range(1, 6))
        counts = [severity_counts[s] for s in severities]
        labels = [f'等级{s}' for s in severities]
        colors = [self.SEVERITY_COLORS[s] for s in severities]

        fig, ax = plt.subplots(figsize=(12, 7))

        bars = ax.bar(labels, counts, color=colors, edgecolor='#333333', linewidth=1)

        for bar, count in zip(bars, counts):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{count}',
                    ha='center', va='bottom', fontsize=14, fontweight='bold')

        ax.yaxis.grid(True, linestyle='--', alpha=0.7)
        ax.set_axisbelow(True)

        ax.set_xlabel('严重度等级', fontsize=13)
        ax.set_ylabel('数量', fontsize=13)
        ax.set_title('缺口严重度分布', fontsize=16, fontweight='bold')

        plt.tight_layout()
        plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
        plt.close()


class NodeTimelinePlotter:
    """节点时序图绘制器 - 优化版本"""

    def plot_node_timeline(self, nodes: List[Node], output_path: str,
                           dpi: int = DEFAULT_DPI) -> None:
        """
        生成节点时序图

        Args:
            nodes: 节点列表
            output_path: 输出文件路径
            dpi: 输出分辨率
        """
        if not nodes:
            fig, ax = plt.subplots(figsize=(16, 9))
            ax.text(0.5, 0.5, '无数据', ha='center', va='center', fontsize=18)
            ax.axis('off')
            plt.tight_layout()
            plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
            plt.close()
            return

        # 按时间排序
        sorted_nodes = sorted(nodes, key=lambda n: n.timestamp if n.timestamp else '')

        # 去重（同一时间戳同类型只显示一个）
        seen = set()
        unique_nodes = []
        for node in sorted_nodes:
            key = (node.node_type, node.content[:30], node.timestamp)
            if key not in seen:
                seen.add(key)
                unique_nodes.append(node)

        # 绘制时序图
        fig, ax = plt.subplots(figsize=(18, max(10, len(unique_nodes) * 0.4)))

        y_positions = list(range(len(unique_nodes)))

        # 绘制时间线（垂直布局更清晰）
        ax.vlines(0, 0, len(unique_nodes) - 1, colors='#607D8B', linewidth=3, alpha=0.5)

        # 绘制节点和标签
        for i, node in enumerate(unique_nodes):
            color = NodeStyle.get_color(node.node_type)
            node_name = NodeStyle.get_name(node.node_type)
            content = node.content[:35] + ('...' if len(node.content) > 35 else '')
            timestamp = node.timestamp if node.timestamp else '未知时间'

            # 绘制节点圆点
            ax.scatter([0], [i], color=color, s=300, zorder=5, edgecolors='#333', linewidths=1)

            # 绘制标签（左侧时间戳，右侧内容）
            ax.text(-0.5, i, timestamp, fontsize=8, va='center', ha='right', color='#666')
            ax.text(0.5, i, f'{node_name}: {content}', fontsize=9, va='center', ha='left')

        ax.set_xlim(-3, max(20, len(unique_nodes) * 0.4))
        ax.set_ylim(-1, len(unique_nodes))
        ax.set_yticks([])
        ax.set_xticks([0])
        ax.set_xticklabels(['时间线 →'])
        ax.set_title('病历节点时序图', fontsize=16, fontweight='bold')

        # 添加图例
        legend_elements = []
        for node_type in NodeType:
            color = NodeStyle.get_color(node_type)
            name = NodeStyle.get_name(node_type)
            patch = mpatches.Patch(color=color, label=name)
            legend_elements.append(patch)
        ax.legend(handles=legend_elements, loc='upper right', fontsize=8, ncol=2)

        ax.axis('off')
        plt.tight_layout()
        plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
        plt.close()


def visualize_topology(graph: nx.DiGraph, nodes: List[Node], edges: List[Edge],
                       gaps: List[Gap], output_dir: str,
                       dpi: int = DEFAULT_DPI) -> Dict[str, str]:
    """
    便捷函数：生成所有可视化图表

    Args:
        graph: NetworkX 有向图
        nodes: 节点列表
        edges: 边列表
        gaps: 缺口列表
        output_dir: 输出目录
        dpi: 输出分辨率

    Returns:
        包含文件路径的字典（返回路径字符串，与旧版本兼容）
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 拓扑图
    plotter = GraphPlotter()
    topology_path = str(output_path / 'topology.png')
    plotter.plot_topology_graph(graph, gaps, topology_path, dpi=dpi)

    # 缺口汇总
    gap_plotter = GapSummaryPlotter()
    gap_summary_path = str(output_path / 'gap_summary.png')
    gap_plotter.plot_gap_summary(gaps, gap_summary_path, dpi=dpi)

    # 严重度分布
    severity_path = str(output_path / 'severity_distribution.png')
    gap_plotter.plot_severity_distribution(gaps, severity_path, dpi=dpi)

    # 时序图
    timeline_plotter = NodeTimelinePlotter()
    timeline_path = str(output_path / 'timeline.png')
    timeline_plotter.plot_node_timeline(nodes, timeline_path, dpi=dpi)

    return {
        'topology': topology_path,
        'gap_summary': gap_summary_path,
        'severity_distribution': severity_path,
        'timeline': timeline_path
    }
