# 🤖 BlenderAgent — AI-Powered Autonomous 3D Modeling

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/MCP-Compatible-green.svg)](https://modelcontextprotocol.io/)
[![CI](https://github.com/blender-agent/blender-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/blender-agent/blender-agent/actions)

**The first MCP server for Blender with multi-agent orchestration and vision-in-the-loop verification.**

> "Create a low-poly Eiffel Tower with metallic materials" → The agent plans, codes, executes, verifies visually, and self-corrects — all autonomously.

---

## Why BlenderAgent?

| Feature | ahujasid/blender-mcp (17K★) | **BlenderAgent** |
|---------|---------------------------|-----------------|
| Multi-agent (planner + coder + verifier) | ❌ Single model | ✅ LangGraph orchestration |
| Vision verification (auto-correction) | ❌ | ✅ Screenshot → analyze → retry |
| Works with ANY LLM | ❌ Claude only | ✅ Claude, GPT, Gemini, Ollama |
| 100% offline mode | ❌ | ✅ Ollama (free, local) |
| Autonomous task execution | ❌ | ✅ Full pipeline |
| RAG over bpy docs | ❌ | ✅ ChromaDB |
| Open source | ✅ MIT | ✅ MIT |

## How It Works

```
User: "Create a medieval castle with towers"
         │
         ▼
┌─────────────────────────────────────────────┐
│  PERCEIVE → PLAN → GENERATE → EXECUTE → VERIFY  │
│      │         │        │         │         │    │
│   Scene    Claude    GPT-4o   Blender   Gemini   │
│   State   (Planner) (Coder)  (TCP/bpy) (Vision)  │
│                                                   │
│  If verification fails → retry with error context │
│  If passes → advance to next step                 │
│  Repeat until all steps complete                  │
└─────────────────────────────────────────────┘
         │
         ▼
    ✅ Castle built in Blender (4-8 minutes)
```

## Quick Start

### 1. Install BlenderAgent

```bash
pip install blender-agent
```

Or from source:

```bash
git clone https://github.com/blender-agent/blender-agent.git
cd blender-agent
pip install -e .
```

### 2. Install the Blender Addon

1. Open Blender
2. Go to **Edit → Preferences → Add-ons**
3. Click **Install...** and select `src/addon/__init__.py`
4. Enable **"Interface: BlenderAgent MCP"**
5. In the 3D Viewport sidebar (press `N`), find the **BlenderAgent** tab
6. Click **Start Server**

### 3. Configure your MCP Client

#### Claude Desktop

Edit `claude_desktop_config.json`:

```json
{
    "mcpServers": {
        "blender-agent": {
            "command": "blender-agent",
            "env": {
                "ANTHROPIC_API_KEY": "sk-ant-xxx",
                "OPENAI_API_KEY": "sk-xxx",
                "GOOGLE_API_KEY": "xxx"
            }
        }
    }
}
```

#### Cursor

Go to **Settings → MCP** and add:

```
Command: blender-agent
```

#### Windsurf

Add to MCP configuration:

```json
{
    "mcpServers": {
        "blender-agent": {
            "command": "blender-agent"
        }
    }
}
```

### 4. Start Creating

Ask your AI assistant:

> "Use the autonomous_task tool to create a low-poly house with a red roof and chimney"

## 100% Free with Ollama

Run entirely offline with local models — no API keys needed:

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Download models
ollama pull llama3.3:70b        # Planner
ollama pull qwen2.5-coder:32b   # Coder
ollama pull llava:34b            # Verifier (vision)

# Configure
export PLANNER_MODEL=ollama/llama3.3
export CODER_MODEL=ollama/qwen2.5-coder:32b
export VERIFIER_MODEL=ollama/llava:34b

# Run
blender-agent
```

## Available MCP Tools

| Tool | Description |
|------|-------------|
| `autonomous_task` | **Execute complex tasks autonomously** — the agent plans, codes, executes, and verifies |
| `execute_python` | Run arbitrary bpy Python code in Blender |
| `get_scene_info` | Get complete scene state (objects, materials, cameras, lights) |
| `take_screenshot` | Capture viewport as base64 PNG |
| `create_object` | Create primitive objects (cube, sphere, cylinder, etc.) |
| `modify_object` | Change object transforms (position, rotation, scale) |
| `apply_material` | Apply PBR materials (color, metallic, roughness) |
| `render_scene` | Render with Cycles or EEVEE |
| `import_asset` | Import FBX, GLTF, OBJ, STL files |
| `check_connection` | Verify Blender addon is reachable |
| `rag_stats` | View RAG knowledge base statistics |

## Architecture

```
blender-agent/
├── src/
│   ├── blender_agent/
│   │   ├── mcp/              # FastMCP server (11 tools)
│   │   │   └── server.py
│   │   ├── agent/            # LangGraph multi-agent
│   │   │   ├── graph.py      # State graph orchestrator
│   │   │   ├── state.py      # TypedDict state
│   │   │   ├── prompts.py    # System prompts
│   │   │   └── nodes/        # perceive, plan, generate, execute, verify, report
│   │   ├── blender/          # TCP client → Blender addon
│   │   │   └── tcp_client.py
│   │   ├── llm/              # LiteLLM unified provider
│   │   │   └── provider.py
│   │   ├── rag/              # ChromaDB vector store
│   │   │   └── chroma_store.py
│   │   └── config/           # Pydantic Settings
│   │       └── settings.py
│   └── addon/                # Blender addon (TCP server)
│       ├── __init__.py
│       └── addon.py          # Socket server + command handlers
├── tests/
├── pyproject.toml            # uv/pip compatible
├── ROADMAP.md                # Phase tracking
└── .github/workflows/ci.yml  # Lint + Test + Typecheck
```

## Tech Stack — 100% Open Source

| Component | Technology | License |
|-----------|-----------|---------|
| MCP Protocol | FastMCP | MIT |
| Multi-Agent | LangGraph | MIT |
| LLM Proxy | LiteLLM | MIT |
| Vector DB | ChromaDB | Apache 2.0 |
| Embeddings | sentence-transformers | Apache 2.0 |
| Config | Pydantic Settings | MIT |
| Logging | structlog | MIT |
| 3D Engine | Blender (bpy) | GPL |
| Linter | Ruff | MIT |
| Tests | pytest | MIT |

**Only paid component:** LLM API calls (or $0 with Ollama).

## Configuration

All settings via environment variables or `.env` file:

```env
# Models per role
PLANNER_MODEL=claude-sonnet-4-20250514    # or ollama/llama3.3
CODER_MODEL=gpt-4o                    # or ollama/qwen2.5-coder:32b
VERIFIER_MODEL=gemini/gemini-2.0-flash # or ollama/llava:34b

# Agent behavior
MAX_RETRIES_PER_STEP=3
MAX_STEPS_PER_TASK=30
ENABLE_VISION_VERIFICATION=true
ENABLE_RAG=true

# Blender connection
BLENDER_HOST=localhost
BLENDER_PORT=9876
```

See [`.env.example`](.env.example) for all options.

## Cost per Task

| Mode | Cost | Quality | Speed |
|------|------|---------|-------|
| Cloud (Claude+GPT+Gemini) | ~$0.30 | 9/10 | 2-5 min |
| Hybrid (Haiku+4o-mini+Flash) | ~$0.05 | 8/10 | 3-7 min |
| Local (Ollama) | **$0** | 6/10 | 10-20 min |

## Development

```bash
# Clone
git clone https://github.com/blender-agent/blender-agent.git
cd blender-agent

# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check src/ tests/
ruff format src/ tests/

# Type check
basedpyright src/blender_agent/
```

## Roadmap

See [ROADMAP.md](ROADMAP.md) for detailed phase tracking.

- [x] **Phase 1:** MCP Server + Blender Addon + Multi-Agent Graph
- [ ] **Phase 2:** RAG Knowledge Base (index full bpy docs)
- [ ] **Phase 3:** Advanced Multi-Agent (DSPy, multi-angle vision, undo)
- [ ] **Phase 4:** Operation Modes (batch, watch, interactive)
- [ ] **Phase 5:** Marketplace + Viralization (skills, gallery, PyPI)
- [ ] **Phase 6:** Monetization + Enterprise

## Contributing

Contributions welcome! Please read the [ROADMAP.md](ROADMAP.md) to see what's needed.

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT — see [LICENSE](LICENSE) for details.

---

**Built with** Python, LangGraph, FastMCP, LiteLLM, ChromaDB, and Blender.
