# AI Test Analyzer 🧪

智能测试数据分析助手，基于 LLM + LangChain 技术栈，自动化分析测试日志、定位问题根因、生成测试报告。

## ✨ 核心功能

- 📄 **日志分析** - 自动解析测试日志，识别错误和异常
- 🤖 **ADB日志分析** - 专项分析Android ANR、Crash、内存问题
- 📊 **CSV结果分析** - 统计测试通过率、失败模式分析
- 🖼️ **截图分析** - 检测黑屏、白屏、UI异常
- 🎥 **视频分析** - 分析测试录屏，检测卡顿、冻结帧
- 🧠 **AI智能分析** - 使用大语言模型深度分析，给出修复建议
- 📚 **知识库** - RAG检索历史问题，提供相似Bug解决方案

## 🚀 快速开始

### 安装

```bash
# 克隆项目
git clone https://github.com/zhazhaming/ai_tester.git
cd ai_tester

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 配置

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，配置LLM提供商
# 使用 Ollama（本地）
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwenllm2.5:14b

# 或使用 OpenAI（API）
LLM_PROVIDER=openai
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=gpt-4o
```

### 使用

#### 1. Python SDK（推荐）

```python
import asyncio
from src.core.agent import AnalysisAgent

async def main():
    # 创建Agent
    agent = AnalysisAgent(auto_add_new_bugs=True)
    
    # 读取日志文件
    with open("test.log", "r", encoding="utf-8") as f:
        log_content = f.read()
    
    # 执行分析
    result = await agent.analyze(log_content=log_content)
    
    # 查看结果
    print(f"发现问题: {len(result.issues)} 个")
    for issue in result.issues:
        print(f"- [{issue.severity.value}] {issue.title}")
        if issue.suggestion:
            print(f"  建议: {issue.suggestion}")
    
    # 查看相似Bug
    similar_bugs = result.raw_data.get("similar_bugs", [])
    print(f"\n历史相似Bug: {len(similar_bugs)} 个")

if __name__ == "__main__":
    asyncio.run(main())
```

#### 2. 命令行工具

```bash
# 分析单个日志文件
python -m cli cli analyze examples/test.log

# 分析多个文件
python -m cli cli analyze examples/test.log --adb examples/adb.log --csv examples/results.csv

# 查看知识库统计
python -m cli kb-stats
```

#### 3. API服务

```bash
# 启动服务
python -m api

# 或使用uvicorn
uvicorn api.main:app --reload --port 8000
```

## 📁 项目结构

```
ai_tester/
├── src/                    # 核心源码
│   ├── core/              # 核心模块
│   │   ├── agent.py       # Agent调度器
│   │   ├── llm_client.py  # LLM客户端
│   │   ├── rag_engine.py   # RAG引擎
│   │   └── result.py      # 结果模型
│   ├── parsers/           # 数据解析器
│   │   ├── log_parser.py
│   │   ├── csv_parser.py
│   │   ├── image_parser.py
│   │   └── video_parser.py
│   └── tools/             # LangChain工具
│       ├── search_tools.py
│       └── analysis_tools.py
├── api/                   # FastAPI服务
│   └── main.py
├── cli/                   # 命令行工具
│   └── main.py
├── ui/                    # Web界面
│   └── app.py
├── examples/              # 示例数据
├── config/                # 配置文件
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## 🔧 主要依赖

- `langchain` - LLM框架
- `langchain-community` - LangChain工具
- `chromadb` - 向量数据库
- `fastapi` - Web API框架
- `streamlit` - Web界面
- `ollama` (可选) - 本地LLM

## 📄 许可证

MIT License
