# 🔍 新闻事实核查 · 多智能体讨论系统

一个基于 **Planner + Memory + Tools** 三大能力架构的新闻事实核查智能体系统，
支持 **4 位具有独立个体属性的智能体** 对同一事件进行多角度讨论、观点碰撞与投票表决，
并提供完整的 **Streamlit 网页可视化界面**。

---

## 📁 项目结构

```
news_factcheck_agent/
├── app.py               # Streamlit 网页可视化（主入口）
├── planner.py           # Planner 核心：system 提示词、LLM 决策循环、多智能体讨论
├── tools.py             # 工具业务实现：4 个工具的模拟执行
├── tools.json           # 工具 Schema 定义文件
├── requirements.txt     # 项目依赖
├── .env                 # 本地密钥（不上传 git）
└── README.md            # 本说明文件
```

---

## 🧩 核心架构：Agent 三大能力

### 1. 规划能力（planner.py）
- **System Prompt**：严格定义输出格式（纯 JSON）、工具选择范围、循环终止条件
- **LLM 决策循环**：读取 Memory → 规划决策 → 执行工具 → 更新 Memory → 循环
- **规则引擎兜底**：无 API Key 时自动切换到规则决策，保证可运行
- **决策 JSON 固定结构**：
```json
{
  "task_understanding": "...",
  "need_tool": true/false,
  "next_action": "text_analyze / fact_check_retrieve / final_answer / ask_clarification",
  "tool_input": {},
  "reason": "...",
  "is_done": true/false
}
```

### 2. 记忆能力（AgentMemory 类）
完整持久保存以下内容，避免重复调用、不丢失证据：
- 用户原始输入
- 每一步 Planner 决策记录
- 每次工具调用的输入与输出
- 所有已收集证据清单
- 已提取事实主张（含核查状态标记）
- 多智能体讨论发言记录
- 最终核查结论

### 3. 工具调用能力（tools.py + tools.json）
| 工具名 | 功能 |
|--------|------|
| `text_analyze` | 对新闻文本结构化分析，提取客观事实主张、区分主观观点、标注关键要素 |
| `fact_check_retrieve` | 针对单一事实主张在模拟知识库中检索证据（含模拟匹配算法） |
| `final_answer` | 生成**固定表头** Markdown 核查结论表格 |
| `ask_clarification` | 信息不足时请求用户补充关键信息 |

**最终结论表格表头（严格固定，一字不差）**：
```
|事实主张|来源链接|来源标题|证据摘要|来源类型|判断|理由|
```
- 判断只能三选一：`真实` / `虚假` / `无法核实`
- 证据不足时必须为"无法核实"，严禁主观臆断

---

## 🎭 多智能体团队（4 位独立属性）

| 智能体 | 角色 | 专业领域 | 性格 | 核查风格 |
|--------|------|----------|------|----------|
| **严谨派·老陈** | 资深事实核查编辑 | 官方信息、政策文件 | 严谨稳重，不轻易下结论 | 多源佐证，优先官方来源 |
| **数据派·小林** | 数据新闻记者 | 数据分析、数字核验 | 理性客观，数字敏感 | 交叉比对，警惕统计口径陷阱 |
| **溯源派·阿May** | 开源情报调查员 | 信息溯源、图片取证 | 追根究底，好奇敏锐 | 追踪首发，核实原始出处 |
| **综合派·赵博士** | 跨学科研究员 | 科学、医疗、技术 | 博学睿智，逻辑清晰 | 查阅学术文献，尊重科学共识 |

每位智能体拥有独立的：
- 观点生成逻辑（`_generate_agent_opinion`）
- 投票判断倾向（`_vote_judgment`）

---

## 🚀 安装与运行

### 步骤 1：安装依赖
```powershell
pip install -r requirements.txt
```

### 步骤 2：配置 .env（可选，启用 LLM 模式需要）
编辑 `.env` 文件：
```
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```
> 不配置 API Key 也可以正常使用**规则引擎模式**运行。

### 步骤 3：启动网页
```powershell
streamlit run app.py
```
浏览器将自动打开 `http://localhost:8501`。

---

## 🖥️ 网页界面模块

### 左侧侧边栏
- 🤖 **模型配置**：API Key、Base URL、模型名、是否启用 LLM
- 🛠️ **工具箱展示**：4 个工具的描述与参数说明（可折叠）
- 👥 **核查智能体团队**：4 位智能体的独立属性卡片（可折叠）

### 主页面
- 📚 **示例下拉**：4 个预置示例新闻（疫情、气候、AI、经济）
- 📝 **任务输入框**：输入待核查新闻文本
- 🔢 **最大步数滑块**：3~20 步可调，防止无限循环
- 🚀 **启动按钮**：触发完整 Planner 循环 + 智能体讨论

### 结果区（4 个 Tab）
1. **📈 步骤可视化**：按时间线展示每一步 `task_understanding / need_tool / next_action / tool_input / tool_output / reason`，不同阶段用彩色卡片区分
2. **🧠 智能体讨论区**：4 位智能体观点 + 对每条主张的投票结果
3. **📋 最终核查结论**：统计指标（真实/虚假/无法核实计数）+ **标准 Markdown 结论表格**
4. **📊 运行统计**：当前会话任务完成方式统计 + 完整 Memory / Trace JSON 查看

---

## 🔁 Agent 执行循环（伪代码）

```
输入: user_input, max_steps
初始化: memory = AgentMemory()
step = 1
while step <= max_steps:
    1. 读取 memory 全部上下文
    2. plan_next_step() → 输出标准 JSON 决策
    3. memory.add_planner_decision(step, decision)
    4. if need_tool:
          tool_output = execute_tool(next_action, tool_input)
          memory.add_tool_execution(step, ...)
    5. if is_done: break
    6. step += 1
if step > max_steps:
    强制生成 final_answer（判断=无法核实）
run_agent_discussion(memory) → 4位智能体观点 + 投票
return memory, step_trace
```

---

## ⚠️ 硬性约束（作业评分点）

1. ✅ Planner **每一步只输出纯 JSON**，无额外文字
2. ✅ `next_action` 必须严格等于 tools.json 中的 name（禁止自定义）
3. ✅ 最终表格**表头一字不差**：`|事实主张|来源链接|来源标题|证据摘要|来源类型|判断|理由|`
4. ✅ `判断` 字段三选一：**真实 / 虚假 / 无法核实**
5. ✅ 拿不到资源时链接和标题填 `-`，**严禁虚构**
6. ✅ 证据不足时判断必须为「无法核实」，不主观臆断
7. ✅ 循环 3 种终止条件：final_answer / ask_clarification / 达到最大步数

---

## 🛡️ 安全说明

- `.env` 文件加入 `.gitignore`，密钥**永不入库**
- 代码中无任何明文密钥硬编码
- 所有用户输入通过 Memory 闭环，不执行外部命令
- 模拟 fact_check_retrieve **无真实联网**，所有证据来自本地模拟知识库
