"""
缺口解释生成模块 - 为每个检测到的缺口生成自然语言解释
"""
import os
import json
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional

from .gap_detector import Gap, GapType
from .node_extractor import Node, NodeType


class GapExplainer(ABC):
    """缺口解释器接口"""

    @abstractmethod
    def explain(self, gap: Gap, context: Dict[str, Any]) -> Dict[str, str]:
        """
        为缺口生成解释

        Args:
            gap: 缺口对象
            context: 上下文信息，包含 nodes, edges 等

        Returns:
            包含 'reason' (可能原因) 和 'suggestion' (改进建议) 的字典
        """
        pass

    def _get_node_content(self, node_id: str, context: Dict[str, Any]) -> Optional[str]:
        """获取节点内容"""
        nodes = context.get('nodes', [])
        for node in nodes:
            if node.node_id == node_id:
                return node.content
        return None

    def _get_node_type(self, node_id: str, context: Dict[str, Any]) -> Optional[NodeType]:
        """获取节点类型"""
        nodes = context.get('nodes', [])
        for node in nodes:
            if node.node_id == node_id:
                return node.node_type
        return None


class RuleBasedExplainer(GapExplainer):
    """基于规则的缺口解释器（默认实现）"""

    # 缺口类型 -> (可能原因模板, 改进建议模板)
    GAP_EXPLANATIONS: Dict[GapType, tuple] = {
        GapType.BLACK_HOLE: (
            "医嘱或检查项目已开具，但后续缺少执行记录或结果记录。可能是因为执行记录未及时录入，或检查/检验结果未关联到病历中。",
            "建议检查该医嘱的执行状态，如已执行请补录执行记录；如检查结果已出但未上传，请关联检查报告到病历系统。"
        ),
        GapType.DANGLING_START: (
            "该信息节点有后续处理记录，但缺少信息来源或前置记录。可能是因为入院记录、诊断依据或医嘱开立记录缺失。",
            "建议补充该节点的来源依据，如诊断需要补充主诉、现病史；手术/检查需要补充术前检查结果或医嘱记录。"
        ),
        GapType.DANGLING_END: (
            "该信息节点已有流入记录，但缺少后续处理或结果输出。可能是因为记录不完整，或该信息未传递到下一个环节。",
            "建议检查该节点的后续流程：如为检查/检验，请补充结果报告；如为手术，请补充术后病程记录；如为用药，请补充疗效评估。"
        ),
        GapType.DISCONNECT: (
            "诊断或疾病记录存在，但没有找到关联的治疗方案。可能是因为治疗方案未录入系统，或诊断与治疗之间的因果关系未建立。",
            "建议为该诊断补充相应的治疗方案，包括药物治疗、手术治疗或其他干预措施，并确保因果边正确关联。"
        ),
        GapType.ORPHAN: (
            "该节点与其他信息节点无任何关联，孤立地存在于病历中。可能是因为录入时未正确关联，或信息填写不完整。",
            "建议检查该记录的上下文关系，补充相关的入院记录、诊断依据或治疗方案，建立与其他节点的联系。"
        ),
        GapType.MISSING_REQUIRED: (
            "病历中缺少必要的结构化节点，如入院记录或出院小结。这可能是因为关键节点未录入系统。",
            "建议补充完整的入院记录和出院小结，确保病历结构完整。入院记录应包含主诉、现病史、既往史等；出院小结应包含诊疗经过和出院医嘱。"
        ),
        GapType.TEMPORAL_VIOLATION: (
            "该节点的时间顺序不符合医疗流程规范，如手术时间早于入院时间。这可能是时间录入错误导致。",
            "建议核实该节点的时间记录，如为录入错误请更正时间戳。手术必须在入院之后进行，如时间确实异常需提供合理说明。"
        ),
    }

    def explain(self, gap: Gap, context: Dict[str, Any]) -> Dict[str, str]:
        """基于规则生成缺口解释"""
        # 获取缺口类型对应的解释
        if gap.gap_type in self.GAP_EXPLANATIONS:
            base_reason, base_suggestion = self.GAP_EXPLANATIONS[gap.gap_type]
        else:
            base_reason = "该缺口类型暂无可用解释。"
            base_suggestion = "建议人工审核该缺口的具体情况。"

        # 获取节点详细信息进行个性化
        source_content = self._get_node_content(gap.source_node_id, context)
        target_content = self._get_node_content(gap.target_node_id, context) if gap.target_node_id else None

        # 构建个性化原因
        reason = base_reason
        if source_content:
            # 添加具体节点信息
            reason = f"{base_reason} 涉及的节点内容：「{source_content[:50]}{'...' if len(source_content) > 50 else ''}」"

        # 构建个性化建议
        suggestion = base_suggestion
        source_type = self._get_node_type(gap.source_node_id, context)
        if source_type:
            suggestion = f"涉及节点类型：{source_type.value}。{base_suggestion}"

        return {
            'reason': reason,
            'suggestion': suggestion,
            'gap_type': gap.gap_type.value,
            'severity': gap.severity
        }


class LLMExplainer(GapExplainer):
    """基于 LLM 的缺口解释器（可选实现）"""

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-3-sonnet-20240229"):
        """
        初始化 LLM 解释器

        Args:
            api_key: API密钥，如不提供则尝试从环境变量 ANTHROPIC_API_KEY 获取
            model: 使用的模型名称
        """
        self.api_key = api_key or os.environ.get('ANTHROPIC_API_KEY')
        self.model = model
        self._rule_explainer = RuleBasedExplainer()

    def _build_prompt(self, gap: Gap, context: Dict[str, Any]) -> str:
        """构建用于 LLM 的提示词"""
        nodes = context.get('nodes', [])
        edges = context.get('edges', [])

        # 获取节点内容摘要
        node_summaries = []
        for node in nodes[:20]:  # 限制节点数量
            node_summaries.append(f"- {node.node_type.value}: {node.content[:100]}")

        # 获取相关边
        related_edges = []
        for edge in edges:
            if edge.source_id == gap.source_node_id or edge.target_id == gap.source_node_id:
                related_edges.append(f"- {edge.edge_type}: {edge.source_id} -> {edge.target_id}")

        gap_info = f"""缺口类型: {gap.gap_type.value}
缺口描述: {gap.description}
严重程度: {gap.severity}/5
源节点ID: {gap.source_node_id}
目标节点ID: {gap.target_node_id or '无'}"""

        nodes_info = "\n".join(node_summaries) if node_summaries else "无"
        edges_info = "\n".join(related_edges) if related_edges else "无"

        prompt = f"""你是一位医院信息科和病案管理专家，擅长分析病历信息流中的缺口并给出改进建议。

请分析以下病历缺口：

【缺口信息】
{gap_info}

【相关节点（部分）】
{nodes_info}

【相关边（部分）】
{edges_info}

请生成：
1. 可能原因：分析为什么会出现这个缺口
2. 改进建议：具体应该如何改进这个缺口

请用专业但易懂的语言回答，适合医院工作人员理解。回答格式：
原因：[你的分析]
建议：[你的建议]"""

        return prompt

    def _call_llm(self, prompt: str) -> Optional[str]:
        """调用 LLM API"""
        if not self.api_key:
            return None

        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self.api_key)

            response = client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )
            return response.content[0].text
        except ImportError:
            # anthropic SDK 未安装
            return None
        except Exception as e:
            # 其他错误
            print(f"LLM API 调用失败: {e}")
            return None

    def _parse_llm_response(self, response: str) -> tuple:
        """解析 LLM 响应，提取原因和建议"""
        lines = response.split('\n')
        reason = ""
        suggestion = ""
        current_section = None

        for line in lines:
            line = line.strip()
            if line.startswith('原因：') or line.startswith('原因:'):
                current_section = 'reason'
                reason = line.split('：', 1)[-1] if '：' in line else line.split(':')[-1]
            elif line.startswith('建议：') or line.startswith('建议:'):
                current_section = 'suggestion'
                suggestion = line.split('：', 1)[-1] if '：' in line else line.split(':')[-1]
            elif current_section == 'reason' and line:
                reason += " " + line
            elif current_section == 'suggestion' and line:
                suggestion += " " + line

        # 如果解析失败，返回完整响应
        if not reason and not suggestion:
            reason = response
            suggestion = "请参考上述分析进行处理"

        return reason.strip(), suggestion.strip()

    def explain(self, gap: Gap, context: Dict[str, Any]) -> Dict[str, str]:
        """使用 LLM 生成缺口解释"""
        # 如果没有 API key，降级到规则解释
        if not self.api_key:
            result = self._rule_explainer.explain(gap, context)
            result['llm_used'] = False
            result['source'] = 'rule_based'
            return result

        prompt = self._build_prompt(gap, context)
        response = self._call_llm(prompt)

        if response:
            reason, suggestion = self._parse_llm_response(response)
            return {
                'reason': reason,
                'suggestion': suggestion,
                'gap_type': gap.gap_type.value,
                'severity': gap.severity,
                'llm_used': True,
                'source': 'llm'
            }
        else:
            # LLM 调用失败，降级到规则解释
            result = self._rule_explainer.explain(gap, context)
            result['llm_used'] = False
            result['source'] = 'rule_based_fallback'
            return result


def create_explainer(explainer_type: str = 'rule') -> GapExplainer:
    """
    工厂函数：创建缺口解释器

    Args:
        explainer_type: 解释器类型 ('rule' 或 'llm')

    Returns:
        GapExplainer 实例
    """
    if explainer_type == 'llm':
        return LLMExplainer()
    else:
        return RuleBasedExplainer()


def explain_gaps(gaps: List[Gap], context: Dict[str, Any],
                 explainer_type: str = 'rule') -> List[Dict[str, Any]]:
    """
    为所有缺口生成解释

    Args:
        gaps: 缺口列表
        context: 上下文信息
        explainer_type: 解释器类型

    Returns:
        带解释的缺口列表
    """
    explainer = create_explainer(explainer_type)

    explained_gaps = []
    for gap in gaps:
        explanation = explainer.explain(gap, context)
        explained_gap = gap.to_dict()
        explained_gap.update(explanation)
        explained_gaps.append(explained_gap)

    return explained_gaps
