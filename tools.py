import json
import os
import re
import random
from typing import Dict, Any, List, Optional
from datetime import datetime


class ToolExecutor:
    def __init__(self, tools_json_path: str = "tools.json"):
        self.tools_schema = self._load_tools_schema(tools_json_path)
        self.tool_names = [t["name"] for t in self.tools_schema["tools"]]
        self._mock_knowledge_base = self._init_mock_knowledge_base()

    def _load_tools_schema(self, path: str) -> Dict[str, Any]:
        if not os.path.exists(path):
            raise FileNotFoundError(f"tools.json not found at {path}")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _init_mock_knowledge_base(self) -> Dict[str, Any]:
        return {
            "keywords": {
                "新冠": {
                    "2023年死亡人数": {
                        "source_link": "https://www.nhc.gov.cn/example/covid2023",
                        "source_title": "国家卫健委2023年新冠疫情数据通报",
                        "evidence_summary": "国家卫健委官方通报显示，2023年全国因新冠感染导致的死亡病例约5.2万例，主要集中在1-2月疫情高峰期间。",
                        "source_type": "官方声明",
                        "judgment_hint": "data_match"
                    },
                    "疫苗有效性": {
                        "source_link": "https://www.who.int/example/covid-vaccine",
                        "source_title": "WHO关于新冠疫苗有效性的科学声明",
                        "evidence_summary": "世界卫生组织研究数据表明，完成全程接种的新冠疫苗防重症率约85%-90%，防感染率随病毒变异有所波动。",
                        "source_type": "权威媒体",
                        "judgment_hint": "broad_true"
                    }
                },
                "人工智能": {
                    "GPT模型": {
                        "source_link": "https://openai.com/research",
                        "source_title": "OpenAI官方研究发布页面",
                        "evidence_summary": "OpenAI官方确认GPT系列模型由其开发，GPT-4于2023年3月正式发布，采用多模态架构。",
                        "source_type": "权威媒体",
                        "judgment_hint": "broad_true"
                    },
                    "AI取代人类": {
                        "source_link": "-",
                        "source_title": "-",
                        "evidence_summary": "目前学术界和工业界普遍共识是AI将辅助而非完全取代人类工作，特定领域的岗位替代存在争议但无全面取代的科学证据。",
                        "source_type": "学术研究",
                        "judgment_hint": "probably_false"
                    }
                },
                "气候变化": {
                    "全球变暖": {
                        "source_link": "https://www.ipcc.ch/report/ar6/",
                        "source_title": "IPCC第六次评估报告(AR6)",
                        "evidence_summary": "联合国政府间气候变化专门委员会(IPCC)第六次评估报告明确指出，全球平均气温较工业化前水平已上升约1.1°C，人类活动是主要驱动因素。",
                        "source_type": "学术研究",
                        "judgment_hint": "broad_true"
                    },
                    "南极冰川融化": {
                        "source_link": "https://www.nasa.gov/climate",
                        "source_title": "NASA气候变化研究中心数据",
                        "evidence_summary": "NASA卫星观测数据显示，1993-2023年间南极冰盖年均损失约1500亿吨冰，对海平面上升贡献显著。",
                        "source_type": "学术研究",
                        "judgment_hint": "broad_true"
                    }
                },
                "经济": {
                    "GDP增长": {
                        "source_link": "http://www.stats.gov.cn/example/gdp2024",
                        "source_title": "国家统计局2024年国民经济运行情况",
                        "evidence_summary": "国家统计局发布数据显示，2024年中国GDP同比增长约5.2%，经济运行总体回升向好。",
                        "source_type": "官方声明",
                        "judgment_hint": "data_match"
                    },
                    "失业率": {
                        "source_link": "-",
                        "source_title": "-",
                        "evidence_summary": "不同统计口径下失业率数据存在差异，官方公布的城镇调查失业率与民间研究数据有出入，暂无权威单一数据可验证具体数值。",
                        "source_type": "其他",
                        "judgment_hint": "unverifiable"
                    }
                }
            },
            "default_responses": [
                {
                    "source_link": "-",
                    "source_title": "-",
                    "evidence_summary": "模拟检索中未找到与该事实主张直接匹配的权威公开证据，建议进一步核查具体来源。",
                    "source_type": "第三方核查",
                    "judgment_hint": "unverifiable"
                }
            ]
        }

    def get_tool_names(self) -> List[str]:
        return self.tool_names

    def get_tools_json_string(self) -> str:
        return json.dumps(self.tools_schema, ensure_ascii=False, indent=2)

    def execute_tool(self, tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name not in self.tool_names:
            return {
                "success": False,
                "error": f"未知工具: {tool_name}，可用工具: {self.tool_names}",
                "result": None,
                "timestamp": datetime.now().isoformat()
            }

        try:
            if tool_name == "text_analyze":
                result = self._text_analyze(tool_input)
            elif tool_name == "fact_check_retrieve":
                result = self._fact_check_retrieve(tool_input)
            elif tool_name == "final_answer":
                result = self._final_answer(tool_input)
            elif tool_name == "ask_clarification":
                result = self._ask_clarification(tool_input)
            else:
                result = {"error": f"工具 {tool_name} 未实现"}

            return {
                "success": "error" not in result,
                "result": result,
                "error": result.get("error"),
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"工具执行异常: {str(e)}",
                "result": None,
                "timestamp": datetime.now().isoformat()
            }

    def _text_analyze(self, params: Dict[str, Any]) -> Dict[str, Any]:
        news_text = params.get("news_text", "")
        if not news_text.strip():
            return {"error": "news_text 参数不能为空"}

        sentences = re.split(r'[。！？!?\n]+', news_text)
        sentences = [s.strip() for s in sentences if s.strip()]

        fact_claims = []
        subjective_opinions = []
        key_elements_list = []

        for sentence in sentences:
            is_subjective = any(keyword in sentence for keyword in [
                "认为", "觉得", "应该", "可能", "也许", "或许", "据称", "据传",
                "笔者", "我认为", "有人说", "据说", "恐", "料将", "预计称"
            ])

            has_objective_markers = any(keyword in sentence for keyword in [
                "年", "月", "日", "亿", "万", "%", "元", "吨", "人", "同比",
                "环比", "增长", "下降", "达到", "超过", "发布", "宣布", "通报",
                "官方", "统计", "数据", "报告", "研究", "调查"
            ])

            if is_subjective and not has_objective_markers:
                subjective_opinions.append(sentence)
            else:
                if len(sentence) > 5:
                    fact_claims.append(sentence)

            people = re.findall(r'[\u4e00-\u9fa5]{2,4}(?:先生|女士|教授|博士|总理|主席|总统|部长|局长|主任)?说|表示|指出|认为|宣布|称|发布|通报', sentence)
            dates = re.findall(r'\d{4}年\d{1,2}月\d{1,2}日|\d{4}年\d{1,2}月|\d{1,2}月\d{1,2}日|近日|日前|当天', sentence)
            locations = re.findall(r'[\u4e00-\u9fa5]{2,}(?:省|市|县|区|镇|村|州|府|国|地区|区域)', sentence)
            numbers = re.findall(r'\d+(?:\.\d+)?(?:亿|万|%|元|吨|人|例|起|件)?', sentence)

            key_elements_list.append({
                "sentence": sentence,
                "people": [p[:-1] for p in people] if people else [],
                "dates": dates,
                "locations": locations,
                "numbers": numbers
            })

        return {
            "original_text": news_text,
            "total_sentences": len(sentences),
            "fact_claims": fact_claims,
            "fact_claim_count": len(fact_claims),
            "subjective_opinions": subjective_opinions,
            "subjective_opinion_count": len(subjective_opinions),
            "key_elements_analysis": key_elements_list
        }

    def _fact_check_retrieve(self, params: Dict[str, Any]) -> Dict[str, Any]:
        fact_claim = params.get("fact_claim", "")
        claim_context = params.get("claim_context", "")

        if not fact_claim.strip():
            return {"error": "fact_claim 参数不能为空"}

        combined_text = (fact_claim + " " + claim_context).lower()

        matched_entry = None
        matched_category = None
        match_score = 0

        for category, entries in self._mock_knowledge_base["keywords"].items():
            if category in combined_text or category in fact_claim:
                for entry_key, entry_data in entries.items():
                    score = 0
                    if entry_key in combined_text:
                        score += 5
                    words = entry_key.split()
                    for word in words:
                        if word in combined_text:
                            score += 1
                    for num in re.findall(r'\d+', fact_claim):
                        if num in entry_data["evidence_summary"]:
                            score += 2
                    if score > match_score:
                        match_score = score
                        matched_entry = entry_data
                        matched_category = category + " / " + entry_key

        if matched_entry and match_score >= 2:
            result = {
                "fact_claim": fact_claim,
                "retrieval_status": "matched",
                "matched_category": matched_category,
                "match_confidence": min(match_score / 10.0, 1.0),
                "source_link": matched_entry["source_link"],
                "source_title": matched_entry["source_title"],
                "evidence_summary": matched_entry["evidence_summary"],
                "source_type": matched_entry["source_type"],
                "judgment_hint": matched_entry["judgment_hint"]
            }
        else:
            default = random.choice(self._mock_knowledge_base["default_responses"])
            result = {
                "fact_claim": fact_claim,
                "retrieval_status": "no_direct_match",
                "matched_category": None,
                "match_confidence": 0.0,
                "source_link": default["source_link"],
                "source_title": default["source_title"],
                "evidence_summary": default["evidence_summary"],
                "source_type": default["source_type"],
                "judgment_hint": default["judgment_hint"]
            }

        return result

    def _final_answer(self, params: Dict[str, Any]) -> Dict[str, Any]:
        conclusions = params.get("conclusions", [])
        if not conclusions:
            return {"error": "conclusions 不能为空"}

        for i, item in enumerate(conclusions):
            required_fields = ["fact_claim", "source_link", "source_title",
                               "evidence_summary", "source_type", "judgment", "reason"]
            for field in required_fields:
                if field not in item:
                    return {"error": f"第 {i+1} 条结论缺少必填字段: {field}"}
            if item["judgment"] not in ["真实", "虚假", "无法核实"]:
                return {"error": f"第 {i+1} 条结论的 judgment 必须是: 真实 / 虚假 / 无法核实"}

        return {
            "conclusions": conclusions,
            "total_claims": len(conclusions),
            "true_count": sum(1 for c in conclusions if c["judgment"] == "真实"),
            "false_count": sum(1 for c in conclusions if c["judgment"] == "虚假"),
            "unverifiable_count": sum(1 for c in conclusions if c["judgment"] == "无法核实"),
            "markdown_table": self._generate_markdown_table(conclusions)
        }

    def _generate_markdown_table(self, conclusions: List[Dict[str, Any]]) -> str:
        header = "|事实主张|来源链接|来源标题|证据摘要|来源类型|判断|理由|"
        separator = "|------|------|------|------|------|------|------|"
        rows = []
        for item in conclusions:
            row = "|{fc}|{sl}|{st}|{es}|{stp}|{j}|{r}|".format(
                fc=item["fact_claim"].replace("|", "/"),
                sl=item["source_link"].replace("|", "/"),
                st=item["source_title"].replace("|", "/"),
                es=item["evidence_summary"].replace("|", "/"),
                stp=item["source_type"].replace("|", "/"),
                j=item["judgment"],
                r=item["reason"].replace("|", "/")
            )
            rows.append(row)
        return "\n".join([header, separator] + rows)

    def _ask_clarification(self, params: Dict[str, Any]) -> Dict[str, Any]:
        missing_info = params.get("missing_info", [])
        clarification_prompt = params.get("clarification_prompt", "")

        if not missing_info:
            return {"error": "missing_info 不能为空"}
        if not clarification_prompt.strip():
            return {"error": "clarification_prompt 不能为空"}

        return {
            "missing_info": missing_info,
            "clarification_prompt": clarification_prompt,
            "user_action_required": True
        }

import requests

def baidu_search(query: str, api_key: str):
    """调用SerpAPI执行百度搜索，返回最多5条搜索结果"""
    params = {
        "q": query,
        "engine": "baidu",
        "api_key": api_key
    }
    resp = requests.get("https://serpapi.com/search", params=params)
    data = resp.json()

    results = []
    if "organic_results" in data:
        for item in data["organic_results"][:5]:
            results.append({
                "title": item.get("title", ""),
                "snippet": item.get("snippet", ""),
                "link": item.get("link", "")
            })
    return results