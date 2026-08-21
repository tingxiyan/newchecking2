import json
import os
import re
import copy
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from tools import ToolExecutor

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class AgentMemory:
    def __init__(self):
        self.user_input: str = ""
        self.planner_decisions: List[Dict[str, Any]] = []
        self.tool_executions: List[Dict[str, Any]] = []
        self.all_evidence: List[Dict[str, Any]] = []
        self.extracted_facts: List[Dict[str, Any]] = []
        self.checked_facts: Dict[str, Dict[str, Any]] = {}
        self.agent_discussions: List[Dict[str, Any]] = []
        self.final_result: Optional[Dict[str, Any]] = None
        self.status: str = "initialized"
        self.created_at: str = datetime.now().isoformat()

    def set_user_input(self, text: str):
        self.user_input = text
        self.status = "input_received"

    def add_planner_decision(self, step: int, decision: Dict[str, Any]):
        self.planner_decisions.append({
            "step": step,
            "decision": decision,
            "timestamp": datetime.now().isoformat()
        })

    def add_tool_execution(self, step: int, tool_name: str, tool_input: Dict[str, Any],
                           tool_output: Dict[str, Any]):
        entry = {
            "step": step,
            "tool_name": tool_name,
            "tool_input": tool_input,
            "tool_output": tool_output,
            "timestamp": datetime.now().isoformat()
        }
        self.tool_executions.append(entry)

        if tool_name == "fact_check_retrieve" and tool_output.get("success"):
            result = tool_output.get("result", {})
            self.all_evidence.append({
                "step": step,
                "fact_claim": result.get("fact_claim", ""),
                "evidence": result,
                "timestamp": datetime.now().isoformat()
            })
            claim = result.get("fact_claim", "")
            if claim:
                self.checked_facts[claim] = result

        if tool_name == "text_analyze" and tool_output.get("success"):
            result = tool_output.get("result", {})
            claims = result.get("fact_claims", [])
            for claim in claims:
                if claim not in [f["claim"] for f in self.extracted_facts]:
                    self.extracted_facts.append({
                        "claim": claim,
                        "step": step,
                        "checked": False
                    })

    def add_agent_discussion(self, agent_name: str, agent_role: str,
                              content: str, discussion_type: str = "opinion"):
        self.agent_discussions.append({
            "agent_name": agent_name,
            "agent_role": agent_role,
            "content": content,
            "discussion_type": discussion_type,
            "timestamp": datetime.now().isoformat()
        })

    def set_final_result(self, result: Dict[str, Any]):
        self.final_result = result
        self.status = "completed"

    def mark_fact_checked(self, fact_claim: str):
        for f in self.extracted_facts:
            if f["claim"] == fact_claim:
                f["checked"] = True

    def get_unchecked_facts(self) -> List[str]:
        return [f["claim"] for f in self.extracted_facts if not f["checked"]]

    def get_all_evidence_for_claim(self, fact_claim: str) -> List[Dict[str, Any]]:
        return [e["evidence"] for e in self.all_evidence if e["fact_claim"] == fact_claim]

    def get_context_summary(self) -> str:
        lines = []
        lines.append(f"【用户原始输入】: {self.user_input}")
        lines.append("")

        if self.extracted_facts:
            lines.append("【已提取事实主张】:")
            for i, f in enumerate(self.extracted_facts, 1):
                status = "已核查" if f["checked"] else "待核查"
                lines.append(f"  {i}. [{status}] {f['claim']}")
            lines.append("")

        if self.all_evidence:
            lines.append("【已收集证据清单】:")
            for i, e in enumerate(self.all_evidence, 1):
                ev = e["evidence"]
                lines.append(f"  {i}. 主张: {ev.get('fact_claim', '')[:50]}...")
                lines.append(f"     来源: {ev.get('source_title', '-')}")
                lines.append(f"     判断提示: {ev.get('judgment_hint', '')}")
            lines.append("")

        lines.append("【历史决策记录】:")
        for d in self.planner_decisions:
            dec = d["decision"]
            lines.append(f"  Step {d['step']}: action={dec.get('next_action', '')}, "
                         f"need_tool={dec.get('need_tool', '')}, is_done={dec.get('is_done', '')}")
            lines.append(f"     理解: {dec.get('task_understanding', '')[:80]}...")

        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_input": self.user_input,
            "planner_decisions": self.planner_decisions,
            "tool_executions": self.tool_executions,
            "all_evidence": self.all_evidence,
            "extracted_facts": self.extracted_facts,
            "checked_facts": self.checked_facts,
            "agent_discussions": self.agent_discussions,
            "final_result": self.final_result,
            "status": self.status,
            "created_at": self.created_at
        }


class AgentProfile:
    def __init__(self, name: str, role: str, specialty: str,
                 personality: str, check_style: str, bias_tendency: str):
        self.name = name
        self.role = role
        self.specialty = specialty
        self.personality = personality
        self.check_style = check_style
        self.bias_tendency = bias_tendency

    def to_dict(self) -> Dict[str, str]:
        return {
            "name": self.name,
            "role": self.role,
            "specialty": self.specialty,
            "personality": self.personality,
            "check_style": self.check_style,
            "bias_tendency": self.bias_tendency
        }

    def get_system_prefix(self) -> str:
        return (f"你是{self.name}，一名{self.role}。你的专业领域是{self.specialty}。"
                f"性格特点：{self.personality}。核查风格：{self.check_style}。"
                f"注意倾向：{self.bias_tendency}。请基于以上设定参与事实核查讨论。")


DEFAULT_AGENTS = [
    AgentProfile(
        name="严谨派·老陈",
        role="资深事实核查编辑",
        specialty="官方信息核验、政策文件解读",
        personality="严谨稳重，不轻易下结论，凡事要求多源佐证",
        check_style="优先查阅官方来源、权威文件，对单一来源证据持保留态度",
        bias_tendency="偏保守，不轻信网传信息，倾向采信官方渠道"
    ),
    AgentProfile(
        name="数据派·小林",
        role="数据新闻记者",
        specialty="数据分析、统计核查、数字类事实核验",
        personality="理性客观，对数字敏感，善于发现数据矛盾",
        check_style="重点核查数据准确性，交叉比对不同来源的数据，关注统计口径",
        bias_tendency="相信数据但警惕数字陷阱，对无来源数据高度警觉"
    ),
    AgentProfile(
        name="溯源派·阿May",
        role="开源情报调查员",
        specialty="信息溯源、图片视频取证、地理定位核验",
        personality="好奇心强，追根究底，善于发现蛛丝马迹",
        check_style="追踪信息源头，核查首发平台，验证图片/视频真实性和时间线",
        bias_tendency="注重原始出处，对二手转发信息持怀疑态度"
    ),
    AgentProfile(
        name="综合派·赵博士",
        role="跨学科研究员",
        specialty="科学类事实、健康医疗、技术领域核查",
        personality="博学睿智，逻辑清晰，善于综合各方信息",
        check_style="查阅学术文献、专业机构报告，平衡各方观点，关注科学共识",
        bias_tendency="尊重科学共同体结论，警惕伪科学和夸大宣传"
    )
]


class Planner:
    def __init__(self, tool_executor: ToolExecutor,
                 use_llm: bool = False,
                 agents: Optional[List[AgentProfile]] = None):
        self.tool_executor = tool_executor
        self.use_llm = use_llm
        self.agents = agents or DEFAULT_AGENTS
        self.tools_json_str = tool_executor.get_tools_json_string()
        self._init_llm_client()

    def _init_llm_client(self):
        if self.use_llm:
            try:
                from openai import OpenAI
                api_key = os.getenv("OPENAI_API_KEY", "")
                base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
                model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                if api_key and api_key != "your_openai_api_key_here":
                    self.llm_client = OpenAI(api_key=api_key, base_url=base_url)
                    self.llm_model = model
                    self.llm_available = True
                else:
                    self.llm_available = False
                    self.llm_client = None
            except Exception:
                self.llm_available = False
                self.llm_client = None
        else:
            self.llm_available = False
            self.llm_client = None

    def _build_system_prompt(self, memory: AgentMemory) -> str:
        prompt = f"""你是新闻事实核查Agent的规划器，具备规划、记忆、工具调用三大能力。
依靠memory系统持久保存用户原始输入、每一步决策、工具输入、工具输出、全部证据，维护完整会话上下文，避免重复调用工具，不丢失已获取证据。

# 可用工具
{self.tools_json_str}

# 输出规范
每一步**只输出纯JSON**，不要任何前置、后置文字、解释。
JSON固定结构：
{{
"task_understanding":"对本次新闻核查任务的理解，写明待核查事件要点",
"need_tool":true/false,
"next_action":"只能从工具name中选择：text_analyze / fact_check_retrieve / final_answer / ask_clarification",
"tool_input":{{}},
"reason":"决策理由，任务拆解思路，为什么选择该动作，现有证据是否充足",
"is_done":true/false
}}

字段释义：
need_tool：true=需要调用工具；false=走向结束动作
is_done：true代表Agent循环终止；false继续下一轮规划‑工具循环
next_action必须严格与tools.json中的name完全一致，禁止自定义名称。

# Agent执行循环
1.读取memory上下文：用户原始文本、历史全部决策记录、所有工具返回证据。
2.【规划能力】拆解核查任务：提取客观事实主张，区分主观评价；评估已有证据是否足够核验事实。
3.输出标准JSON决策。
4.若next_action是工具，则执行工具；将工具输入、返回结果完整写入memory，更新任务状态。
5.允许多轮连续调用工具：优先text_analyze提取事实主张，再fact_check_retrieve检索佐证证据。
6.循环终止条件
①final_answer：is_done=true；输出固定表头Markdown表格
表头一字不差：|事实主张|来源链接|来源标题|证据摘要|来源类型|判断|理由|
判断只能三选一：真实 / 虚假 / 无法核实；
无法拿到网页资源时source_link、source_title填"-"，严禁虚构链接、标题、证据。
证据不足时，判断必须为"无法核实"，禁止主观臆断真假，只依靠工具返回客观证据。
②ask_clarification：is_done=true；停止循环，向用户说明缺少哪些关键信息，请用户补充。
③达到最大运行步数强制终止。

#硬性约束
只做客观事实核查，不输出立场评价、抒情议论；表格表头字段顺序、文字必须严格遵循，不允许改动。

===== 当前 Memory 上下文 =====
{memory.get_context_summary()}
"""
        return prompt

    def _call_llm_for_decision(self, system_prompt: str) -> Optional[Dict[str, Any]]:
        if not self.llm_available:
            return None
        try:
            response = self.llm_client.chat.completions.create(
                model=self.llm_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": "请根据当前memory上下文，输出下一步决策JSON。"}
                ],
                temperature=0
            )
            content = response.choices[0].message.content.strip()
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                return json.loads(json_match.group())
        except Exception:
            pass
        return None

    def _rule_based_decision(self, step: int, memory: AgentMemory) -> Dict[str, Any]:
        user_input = memory.user_input

        if not user_input or len(user_input.strip()) < 5:
            return {
                "task_understanding": "用户输入为空或过短，无法识别有效核查内容。",
                "need_tool": True,
                "next_action": "ask_clarification",
                "tool_input": {
                    "missing_info": [
                        "新闻原文文本内容",
                        "待核查事件的基本描述",
                        "事件发生的大致时间或背景"
                    ],
                    "clarification_prompt": "您好！当前输入内容不足以开展新闻事实核查。请您补充提供：①完整的新闻原文或事件描述；②相关的关键信息（如涉及的时间、地点、人物等）。收到补充信息后，我将为您进行全面的事实核查。"
                },
                "reason": "用户输入过短或为空，缺少核查对象。需要请用户补充待核查的新闻文本或事件描述。",
                "is_done": True
            }

        if step == 1 or not memory.extracted_facts:
            return {
                "task_understanding": f"用户需要核查以下新闻内容：{user_input[:100]}{'...' if len(user_input) > 100 else ''}。首先需要对文本进行结构化分析，提取客观事实主张，区分事实与观点。",
                "need_tool": True,
                "next_action": "text_analyze",
                "tool_input": {"news_text": user_input},
                "reason": "核查流程第一步：必须先调用text_analyze工具，从新闻原文中提取所有客观事实主张，才能逐项开展后续核验工作。当前尚未提取任何事实主张。",
                "is_done": False
            }

        unchecked = memory.get_unchecked_facts()
        if unchecked:
            current_claim = unchecked[0]
            context_hint = memory.user_input
            return {
                "task_understanding": f"已提取出 {len(memory.extracted_facts)} 条事实主张，其中 {len(unchecked)} 条待核查。当前重点核查：{current_claim[:80]}。需要调用fact_check_retrieve检索该主张的佐证证据。",
                "need_tool": True,
                "next_action": "fact_check_retrieve",
                "tool_input": {
                    "fact_claim": current_claim,
                    "claim_context": context_hint
                },
                "reason": f"存在未核查的事实主张（剩余{len(unchecked)}条）。按照顺序优先检索第一条主张「{current_claim[:40]}...」的公开证据，暂不具备生成最终结论的条件。",
                "is_done": False
            }

        if memory.extracted_facts and memory.all_evidence:
            conclusions = []
            for fact_entry in memory.extracted_facts:
                claim = fact_entry["claim"]
                evidences = memory.get_all_evidence_for_claim(claim)
                if evidences:
                    ev = evidences[-1]
                    hint = ev.get("judgment_hint", "unverifiable")
                    if hint == "broad_true" or hint == "data_match":
                        judgment = "真实"
                        reason_text = f"根据{ev.get('source_type', '公开来源')}发布的证据：{ev.get('evidence_summary', '')[:60]}，该事实主张有可靠依据支持。"
                    elif hint == "probably_false":
                        judgment = "虚假"
                        reason_text = f"根据{ev.get('source_type', '公开来源')}的证据分析，该主张与权威信息不一致或缺乏科学依据。"
                    else:
                        judgment = "无法核实"
                        reason_text = f"现有检索结果：{ev.get('evidence_summary', '')[:60]}，未能找到足够权威的直接证据确认或否认该主张。"
                    conclusions.append({
                        "fact_claim": claim,
                        "source_link": ev.get("source_link", "-"),
                        "source_title": ev.get("source_title", "-"),
                        "evidence_summary": ev.get("evidence_summary", ""),
                        "source_type": ev.get("source_type", "其他"),
                        "judgment": judgment,
                        "reason": reason_text
                    })
                else:
                    conclusions.append({
                        "fact_claim": claim,
                        "source_link": "-",
                        "source_title": "-",
                        "evidence_summary": "未检索到直接匹配的证据记录。",
                        "source_type": "其他",
                        "judgment": "无法核实",
                        "reason": "针对该事实主张未获取到有效佐证证据，依据规则标记为无法核实。"
                    })

            return {
                "task_understanding": f"共提取 {len(memory.extracted_facts)} 条事实主张，且全部主张均已完成证据检索。现有证据已覆盖全部主张，可以生成最终核查结论表格。",
                "need_tool": True,
                "next_action": "final_answer",
                "tool_input": {"conclusions": conclusions},
                "reason": f"所有事实主张（{len(memory.extracted_facts)}条）均已执行fact_check_retrieve，收集到 {len(memory.all_evidence)} 条证据记录。证据已覆盖全部主张，满足生成最终结论的终止条件，调用final_answer输出Markdown表格。",
                "is_done": True
            }

        if memory.extracted_facts and not memory.all_evidence:
            claim = memory.extracted_facts[0]["claim"]
            return {
                "task_understanding": f"已提取 {len(memory.extracted_facts)} 条事实主张，但尚未检索任何证据。开始对第一条主张进行检索。",
                "need_tool": True,
                "next_action": "fact_check_retrieve",
                "tool_input": {"fact_claim": claim, "claim_context": memory.user_input},
                "reason": "事实主张已提取，但证据为空。至少需要完成一轮证据检索才能生成结论，否则判断只能全部为无法核实。",
                "is_done": False
            }

        return {
            "task_understanding": f"新闻核查任务处理中。当前已提取主张数：{len(memory.extracted_facts)}，已收集证据数：{len(memory.all_evidence)}。",
            "need_tool": True,
            "next_action": "final_answer",
            "tool_input": {
                "conclusions": [{
                    "fact_claim": memory.user_input[:100],
                    "source_link": "-",
                    "source_title": "-",
                    "evidence_summary": "经过完整核查流程，未获取到可验证该事件的权威公开证据。",
                    "source_type": "其他",
                    "judgment": "无法核实",
                    "reason": "核查流程已穷尽，无有效证据支持或否定该事件，依法则判定为无法核实。"
                }]
            },
            "reason": "已达到最大流程分支，虽证据有限但必须终止，输出无法核实结论。",
            "is_done": True
        }

    def plan_next_step(self, step: int, memory: AgentMemory) -> Dict[str, Any]:
        if self.llm_available:
            system_prompt = self._build_system_prompt(memory)
            llm_decision = self._call_llm_for_decision(system_prompt)
            if llm_decision:
                required_keys = ["task_understanding", "need_tool", "next_action",
                                 "tool_input", "reason", "is_done"]
                if all(k in llm_decision for k in required_keys):
                    valid_actions = self.tool_executor.get_tool_names()
                    if llm_decision["next_action"] in valid_actions:
                        return llm_decision
        return self._rule_based_decision(step, memory)

    def run_agent_discussion(self, memory: AgentMemory) -> List[Dict[str, Any]]:
        discussions = []
        if not memory.extracted_facts:
            return discussions

        facts_text = "；".join([f"{i+1}.{f['claim']}" for i, f in enumerate(memory.extracted_facts)])

        for agent in self.agents:
            role_opinion = self._generate_agent_opinion(agent, memory, facts_text)
            memory.add_agent_discussion(
                agent_name=agent.name,
                agent_role=agent.role,
                content=role_opinion,
                discussion_type="opinion"
            )
            discussions.append({
                "agent": agent.to_dict(),
                "opinion": role_opinion
            })

        final_judges = []
        if memory.extracted_facts:
            for fact_entry in memory.extracted_facts:
                claim = fact_entry["claim"]
                evidences = memory.get_all_evidence_for_claim(claim)
                votes = []
                for agent in self.agents:
                    vote = self._vote_judgment(agent, claim, evidences)
                    votes.append({"agent": agent.name, "vote": vote})
                final_judges.append({
                    "claim": claim,
                    "votes": votes
                })
            memory.add_agent_discussion(
                agent_name="系统汇总",
                agent_role="讨论主持人",
                content=json.dumps(final_judges, ensure_ascii=False),
                discussion_type="vote_summary"
            )

        return discussions

    def _generate_agent_opinion(self, agent: AgentProfile, memory: AgentMemory,
                                 facts_text: str) -> str:
        if agent.name.startswith("严谨派"):
            if memory.all_evidence:
                src_types = set()
                for e in memory.all_evidence:
                    src = e["evidence"].get("source_type", "未知")
                    if src != "-":
                        src_types.add(src)
                return (f"【多源核查提醒】我已审阅所有证据，当前共收集到{len(memory.all_evidence)}条证据，"
                        f"涵盖{list(src_types)}等{len(src_types)}类来源。请注意：对于关键事实主张，"
                        f"建议至少2-3个独立权威来源交叉验证后方可判定为真实。"
                        f"本次待核查主张共{len(memory.extracted_facts)}条：{facts_text}")
            return "【警示】目前证据链尚未建立，任何判断都为时尚早。我强烈建议先完成全面的证据检索，特别是官方渠道的一手信息。"

        if agent.name.startswith("数据派"):
            numbers_in_input = re.findall(r'\d+(?:\.\d+)?(?:亿|万|%|元|吨)?', memory.user_input)
            if numbers_in_input:
                return (f"【数据敏感提示】检测到原文中的关键数字：{', '.join(numbers_in_input[:10])}。"
                        f"数字类事实最容易出错，请重点核查每个数据的发布机构、统计时间、统计口径。"
                        f"注意区分「同比」与「环比」、「累计」与「单月」。")
            return "【数据分析】原文未检测到显著数字主张，可重点关注定性类事实的逻辑一致性。"

        if agent.name.startswith("溯源派"):
            if memory.user_input:
                return (f"【溯源建议】该事件信息来源尚不明确。建议核查：①该信息的首发平台及时间；"
                        f"②是否有权威媒体的跟进报道；③配图/配视频的EXIF信息与地理定位是否吻合。"
                        f"对无明确出处的二手信息需打低分。")
            return "【溯源提醒】待核查内容需要追溯其原始发布来源。"

        if agent.name.startswith("综合派"):
            ev_count = len(memory.all_evidence)
            fact_count = len(memory.extracted_facts)
            status = "证据充分" if ev_count >= fact_count else "证据不足"
            return (f"【综合评估】当前核查进度：事实主张{fact_count}条，检索证据{ev_count}条，"
                    f"评估结论：{status}。建议综合各方证据权重，对每条主张独立判断，"
                    f"避免单一证据影响整体结论。对于科学类主张，应优先参考学术共识。")

        return f"我已阅读核查材料，将基于{agent.specialty}的专业视角参与讨论。"

    def _vote_judgment(self, agent: AgentProfile, claim: str,
                        evidences: List[Dict[str, Any]]) -> str:
        if not evidences:
            if "严谨" in agent.name or "溯源" in agent.name:
                return "无法核实"
            return "无法核实"

        latest = evidences[-1]
        hint = latest.get("judgment_hint", "unverifiable")
        src_type = latest.get("source_type", "")
        has_link = latest.get("source_link", "-") != "-"

        if hint == "broad_true" or hint == "data_match":
            if "严谨" in agent.name and not has_link:
                return "无法核实"
            if "数据" in agent.name and hint == "data_match":
                return "真实"
            if "综合" in agent.name and src_type in ["学术研究", "官方声明"]:
                return "真实"
            return "真实"
        elif hint == "probably_false":
            if "严谨" in agent.name and len(evidences) < 2:
                return "无法核实"
            return "虚假"
        else:
            if "溯源" in agent.name:
                return "无法核实"
            return "无法核实"

    def execute_full_cycle(self, user_input: str, max_steps: int = 10
                           ) -> Tuple[AgentMemory, List[Dict[str, Any]]]:
        memory = AgentMemory()
        memory.set_user_input(user_input)

        step_trace = []
        step = 1

        while step <= max_steps:
            decision = self.plan_next_step(step, memory)
            memory.add_planner_decision(step, decision)

            trace_entry = {
                "step": step,
                "task_understanding": decision.get("task_understanding", ""),
                "need_tool": decision.get("need_tool", False),
                "next_action": decision.get("next_action", ""),
                "tool_input": decision.get("tool_input", {}),
                "reason": decision.get("reason", ""),
                "is_done": decision.get("is_done", False),
                "tool_output": None
            }

            if decision.get("need_tool"):
                tool_name = decision.get("next_action", "")
                tool_input = decision.get("tool_input", {})
                tool_output = self.tool_executor.execute_tool(tool_name, tool_input)
                memory.add_tool_execution(step, tool_name, tool_input, tool_output)
                trace_entry["tool_output"] = tool_output

                if tool_name == "fact_check_retrieve" and tool_output.get("success"):
                    result = tool_output.get("result", {})
                    memory.mark_fact_checked(result.get("fact_claim", ""))

                if tool_name == "final_answer" and tool_output.get("success"):
                    memory.set_final_result(tool_output.get("result", {}))

            step_trace.append(trace_entry)

            if decision.get("is_done", False):
                break

            step += 1

        if step > max_steps and memory.status != "completed":
            force_decision = {
                "task_understanding": f"已达到最大步数{max_steps}，强制终止核查流程。",
                "need_tool": True,
                "next_action": "final_answer",
                "tool_input": {
                    "conclusions": [{
                        "fact_claim": (memory.user_input[:100] + "...") if len(memory.user_input) > 100 else memory.user_input,
                        "source_link": "-",
                        "source_title": "-",
                        "evidence_summary": f"核查流程在{max_steps}步内未完成完整证据收集，已强制终止。",
                        "source_type": "其他",
                        "judgment": "无法核实",
                        "reason": f"达到最大运行步数限制({max_steps}步)，未能收集到足够证据，判定为无法核实。"
                    }]
                },
                "reason": f"超过最大步数限制({max_steps})，强制终止并输出结论。",
                "is_done": True
            }
            memory.add_planner_decision(step, force_decision)
            tool_output = self.tool_executor.execute_tool("final_answer", force_decision["tool_input"])
            memory.add_tool_execution(step, "final_answer", force_decision["tool_input"], tool_output)
            memory.set_final_result(tool_output.get("result", {}))
            step_trace.append({
                "step": step,
                "task_understanding": force_decision["task_understanding"],
                "need_tool": True,
                "next_action": "final_answer",
                "tool_input": force_decision["tool_input"],
                "reason": force_decision["reason"],
                "is_done": True,
                "tool_output": tool_output
            })

        discussions = self.run_agent_discussion(memory)
        return memory, step_trace
