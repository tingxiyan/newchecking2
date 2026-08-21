import streamlit as st
import os
import json
from datetime import datetime
from tools import ToolExecutor,baidu_search
from planner import Planner, DEFAULT_AGENTS

st.set_page_config(
    page_title="新闻事实核查 · 多智能体讨论系统",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main .block-container {padding-top: 2rem;}
    .step-card {
        border-left: 4px solid #4F8BF9;
        padding: 12px 16px;
        margin: 10px 0;
        background: #F8FAFF;
        border-radius: 6px;
    }
    .step-card-step1 {border-left-color: #FF6B6B; background: #FFF8F8;}
    .step-card-tool {border-left-color: #4ECDC4; background: #F2FFFE;}
    .step-card-final {border-left-color: #95E16E; background: #F4FFF0;}
    .agent-card {
        padding: 12px;
        border-radius: 8px;
        margin: 6px 0;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white !important;
    }
    .agent-card p, .agent-card span, .agent-card div {color: white !important;}
    .agent-opinion {
        padding: 10px 14px;
        border-radius: 6px;
        margin: 8px 0;
        background: #F0F4FF;
        border-left: 3px solid #667eea;
    }
    .tool-card {
        padding: 10px 12px;
        border-radius: 6px;
        margin: 6px 0;
        background: #F5F5F5;
        border: 1px solid #E0E0E0;
    }
    table {font-size: 0.875rem !important;}
    .stMetric {background: white; padding: 10px; border-radius: 8px;}
</style>
""", unsafe_allow_html=True)

EXAMPLES = {
    "示例1: 新冠疫情数据": "据报道，2023年全国因新冠疫情死亡人数超过200万人，同时新冠疫苗防感染率不足10%，完全失效。",
    "示例2: 气候变化议题": "IPCC最新报告指出全球气温已经上升2摄氏度，南极冰川每年融化5000亿吨冰，沿海城市将在2030年前全部被淹没。",
    "示例3: 人工智能发展": "OpenAI官方宣布GPT-5已完全通过图灵测试，人工智能将在2025年前全面取代80%的人类工作岗位，包括医生和律师等专业领域。",
    "示例4: 中国经济数据": "国家统计局数据显示，2024年中国GDP同比增长10%，创造历史新高。同时全国城镇失业率仅为2%，达到全球最低水平。"
}


def init_session():
    if "tool_executor" not in st.session_state:
        st.session_state.tool_executor = ToolExecutor(
            tools_json_path=os.path.join(os.path.dirname(__file__), "tools.json")
        )
    if "planner" not in st.session_state:
        st.session_state.planner = Planner(
            tool_executor=st.session_state.tool_executor,
            use_llm=False,
            agents=DEFAULT_AGENTS
        )
    if "last_result" not in st.session_state:
        st.session_state.last_result = None
    if "completion_stats" not in st.session_state:
        st.session_state.completion_stats = {
            "total_runs": 0,
            "final_answer": 0,
            "ask_clarification": 0,
            "force_terminate": 0
        }


def render_sidebar():
    with st.sidebar:
        st.title("⚙️ 系统设置")

        st.subheader("🤖 模型配置")
        api_key = st.text_input("OpenAI API Key",
                                value=os.getenv("OPENAI_API_KEY", ""),
                                type="password",
                                help="填入真实API Key可启用LLM驱动规划")
        base_url = st.text_input("API Base URL",
                                 value=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"))
        model_name = st.text_input("Model Name",
                                   value=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
        use_llm = st.checkbox("启用 LLM 规划 (默认规则引擎)", value=False)
        serp_api_key = st.text_input("SerpAPI搜索密钥", type="password",help="用于联网事实搜索")

        if st.button("💾 应用模型配置"):
            if api_key and api_key != "your_openai_api_key_here":
                os.environ["OPENAI_API_KEY"] = api_key
                os.environ["OPENAI_BASE_URL"] = base_url
                os.environ["OPENAI_MODEL"] = model_name
                st.session_state["serp_api_key"] = serp_api_key
                st.session_state.planner = Planner(
                    tool_executor=st.session_state.tool_executor,
                    use_llm=use_llm,
                    agents=DEFAULT_AGENTS
                )
                st.success("配置已应用！")
            else:
                st.warning("未填入有效API Key，继续使用规则引擎模式。")
                st.session_state.planner = Planner(
                    tool_executor=st.session_state.tool_executor,
                    use_llm=False,
                    agents=DEFAULT_AGENTS
                )

        st.divider()

        st.subheader("🛠️ 工具箱")
        tools_schema = st.session_state.tool_executor.tools_schema
        for tool in tools_schema["tools"]:
            with st.expander(f"🔧 {tool['name']}", expanded=False):
                st.markdown(f"**描述**: {tool['description']}")
                st.markdown("**参数**:")
                params = tool.get("parameters", {}).get("properties", {})
                for p_name, p_info in params.items():
                    st.markdown(f"- `{p_name}` ({'必填' if p_name in tool['parameters'].get('required', []) else '可选'}): {p_info.get('description', '')}")

        st.divider()

        st.subheader("👥 核查智能体团队")
        st.caption("共4位具有独立属性的智能体")
        agent_colors = ["#FF6B6B", "#4ECDC4", "#FFD93D", "#95E16E"]
        for i, agent in enumerate(DEFAULT_AGENTS):
            color = agent_colors[i % len(agent_colors)]
            with st.expander(f"🎭 {agent.name}", expanded=(i == 0)):
                st.markdown(f"""
<div class="agent-card" style="background: linear-gradient(135deg, {color} 0%, {color}aa 100%);">
<div><b>角色:</b> {agent.role}</div>
<div><b>专业:</b> {agent.specialty}</div>
<div><b>性格:</b> {agent.personality}</div>
<div><b>风格:</b> {agent.check_style}</div>
<div><b>倾向:</b> {agent.bias_tendency}</div>
</div>
""", unsafe_allow_html=True)


def render_main():
    st.title("🔍 新闻事实核查 · 多智能体讨论系统")
    st.markdown("**多智能体协同核查 | 工具链驱动 | 完整证据追溯**")

    col_input, col_ctrl = st.columns([2, 1])
    with col_input:
        example_key = st.selectbox(
            "📚 载入示例新闻",
            options=["(请选择，或直接在下方输入)"] + list(EXAMPLES.keys())
        )

    with col_ctrl:
        max_steps = st.slider("🔢 最大运行步数", min_value=3, max_value=20, value=10, step=1,
                              help="防止无限循环，达到步数将强制终止")

    news_text = ""
    if example_key in EXAMPLES:
        news_text = EXAMPLES[example_key]

    user_input = st.text_area(
        "📝 输入待核查的新闻原文 / 事件描述",
        value=news_text,
        height=140,
        placeholder="请粘贴或输入需要核查事实的新闻内容、网传消息或事件描述..."
    )

    col_run, col_clear = st.columns([1, 1])
    with col_run:
        run_clicked = st.button("🚀 启动事实核查", type="primary", use_container_width=True)
    with col_clear:
        if st.button("🗑️ 清空结果", use_container_width=True):
            st.session_state.last_result = None
            st.rerun()

    if run_clicked:
        if not user_input.strip():
            st.error("❌ 请先输入待核查内容！")
        else:
            with st.spinner("🔄 智能体团队正在协作核查中，请稍候..."):
                memory, trace = st.session_state.planner.execute_full_cycle(
                    user_input=user_input,
                    max_steps=max_steps
                )
                st.session_state.last_result = {
                    "memory": memory,
                    "trace": trace,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }

                last_action = trace[-1]["next_action"] if trace else "unknown"
                step_count = len(trace)
                if last_action == "final_answer" and step_count < max_steps:
                    st.session_state.completion_stats["final_answer"] += 1
                elif last_action == "ask_clarification":
                    st.session_state.completion_stats["ask_clarification"] += 1
                else:
                    if step_count >= max_steps:
                        st.session_state.completion_stats["force_terminate"] += 1
                    else:
                        st.session_state.completion_stats["final_answer"] += 1
                st.session_state.completion_stats["total_runs"] += 1

    if st.session_state.last_result:
        render_results(st.session_state.last_result)


def render_results(result):
    memory = result["memory"]
    trace = result["trace"]
    ts = result["timestamp"]

    st.divider()
    st.subheader(f"✅ 核查完成 | 运行时间: {ts}")

    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    col_m1.metric("📝 提取主张数", len(memory.extracted_facts))
    col_m2.metric("🔍 收集证据数", len(memory.all_evidence))
    col_m3.metric("🗣️ 讨论发言数", len(memory.agent_discussions))
    col_m4.metric("📊 总决策步数", len(trace))

    st.divider()

    tab1, tab2, tab3, tab4 = st.tabs([
        "📈 步骤可视化",
        "🧠 智能体讨论区",
        "📋 最终核查结论",
        "📊 运行统计"
    ])

    with tab1:
        st.markdown("### 🔄 规划-工具执行链路")
        for entry in trace:
            step = entry["step"]
            action = entry["next_action"]
            card_cls = "step-card"
            if step == 1:
                card_cls += " step-card-step1"
            elif action == "final_answer":
                card_cls += " step-card-final"
            else:
                card_cls += " step-card-tool"

            need_icon = "🛠️" if entry["need_tool"] else "⏹️"
            done_icon = "🏁" if entry["is_done"] else "🔄"

            with st.container():
                st.markdown(f"""
<div class="{card_cls}">
<div style="font-weight:bold; font-size:1.05rem; margin-bottom:6px;">
Step {step} · 动作: <code>{action}</code> · {need_icon} need_tool={entry['need_tool']} · {done_icon} is_done={entry['is_done']}
</div>
<div style="background:white; padding:8px; border-radius:4px; margin:6px 0;"><b>💡 任务理解:</b> {entry['task_understanding']}</div>
<div style="background:white; padding:8px; border-radius:4px; margin:6px 0;"><b>🧭 决策理由:</b> {entry['reason']}</div>
</div>
""", unsafe_allow_html=True)

                if entry["need_tool"]:
                    with st.expander("🔧 工具调用详情", expanded=False):
                        col_in, col_out = st.columns(2)
                        with col_in:
                            st.markdown("**📥 tool_input:**")
                            st.json(entry["tool_input"])
                        with col_out:
                            st.markdown("**📤 tool_output:**")
                            if entry["tool_output"]:
                                st.json(entry["tool_output"])
                            else:
                                st.info("(无输出)")

    with tab2:
        st.markdown("### 🧠 多智能体观点与投票")

        discussions = memory.agent_discussions
        if not discussions:
            st.info("暂未生成智能体讨论内容")
        else:
            agent_discs = [d for d in discussions if d["discussion_type"] == "opinion"]
            vote_discs = [d for d in discussions if d["discussion_type"] == "vote_summary"]

            for i, disc in enumerate(agent_discs):
                agent_name = disc["agent_name"]
                agent_role = disc["agent_role"]
                content = disc["content"]
                emoji_list = ["🎭", "📊", "🔍", "🔬"]
                emoji = emoji_list[i % len(emoji_list)]
                st.markdown(f"""
<div class="agent-opinion">
<div style="font-weight:bold; margin-bottom:4px;">{emoji} <b>{agent_name}</b> <span style="color:#888; font-size:0.85rem;">({agent_role})</span></div>
<div>{content}</div>
</div>
""", unsafe_allow_html=True)

            if vote_discs:
                st.divider()
                st.markdown("#### 🗳️ 智能体投票结果")
                try:
                    vote_summary = json.loads(vote_discs[-1]["content"])
                    for item in vote_summary:
                        claim = item["claim"]
                        votes = item["votes"]
                        st.markdown(f"**📌 主张**: {claim}")
                        vote_cols = st.columns(len(votes))
                        for j, v in enumerate(votes):
                            with vote_cols[j]:
                                vote_val = v["vote"]
                                color = "#FF6B6B" if vote_val == "虚假" else (
                                    "#95E16E" if vote_val == "真实" else "#FFD93D")
                                st.markdown(f"""
<div style="text-align:center; padding:8px; border-radius:6px; background:{color}22; border:2px solid {color};">
<div style="font-size:0.8rem;">{v['agent']}</div>
<div style="font-weight:bold; font-size:1.1rem; color:{color};">{vote_val}</div>
</div>
""", unsafe_allow_html=True)
                        st.markdown("---")
                except Exception:
                    st.write(vote_discs[-1]["content"])

    with tab3:
        st.markdown("### 📋 最终核查结论")

        last_trace = trace[-1] if trace else None
        if last_trace and last_trace["next_action"] == "ask_clarification":
            tool_out = last_trace.get("tool_output", {})
            if tool_out and tool_out.get("success"):
                result_data = tool_out["result"]
                st.warning("⚠️ **需要补充信息**")
                st.markdown(result_data.get("clarification_prompt", ""))
                st.markdown("**缺失的关键信息:**")
                for i, info in enumerate(result_data.get("missing_info", []), 1):
                    st.markdown(f"  {i}. {info}")
        elif memory.final_result:
            final = memory.final_result
            col_t, col_f, col_u = st.columns(3)
            col_t.metric("✅ 真实", final.get("true_count", 0))
            col_f.metric("❌ 虚假", final.get("false_count", 0))
            col_u.metric("❓ 无法核实", final.get("unverifiable_count", 0))

            st.divider()
            md_table = final.get("markdown_table", "")
            if md_table:
                st.markdown(md_table)

            st.divider()
            with st.expander("🔎 查看结构化 conclusions 数据", expanded=False):
                st.json(final.get("conclusions", []))
        else:
            st.info("尚未生成最终结论。")

    with tab4:
        st.markdown("### 📊 任务完成方式统计 (当前会话)")
        stats = st.session_state.completion_stats
        sc1, sc2, sc3, sc4 = st.columns(4)
        sc1.metric("总运行次数", stats["total_runs"])
        sc2.metric("正常终结 (final_answer)", stats["final_answer"])
        sc3.metric("请求补充 (ask_clarification)", stats["ask_clarification"])
        sc4.metric("步数强制终止", stats["force_terminate"])

        st.divider()
        st.markdown("### 📦 Memory 完整数据")
        with st.expander("查看完整 Memory 对象 (JSON)", expanded=False):
            st.json(memory.to_dict())

        with st.expander("查看完整 Step Trace 对象 (JSON)", expanded=False):
            st.json(trace)


def main():
    init_session()
    render_sidebar()
    render_main()


if __name__ == "__main__":
    main()
