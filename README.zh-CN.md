# sync_note

遍历 Markdown 知识库，调用本地大模型为每篇笔记自动生成 `aliases`（别名）和 `tags`（标签），并将结果合并写回每篇笔记的 YAML frontmatter。

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> English version: [README.md](README.md)

## 功能简介

`sync_note.py` 递归扫描指定目录下的所有 Markdown 笔记（通常是 [Obsidian](https://obsidian.md) 仓库），将每篇笔记的标题和正文片段发送给本地大模型，让模型生成 `aliases`（别名）和 `tags`（标签），然后把这些建议合并进笔记的 YAML frontmatter —— 且不会丢弃你之前手写的历史元数据。

## 特性

- **批量处理** —— 递归扫描整个仓库中的所有 `.md` 文件。
- **本地优先** —— 对接任意 OpenAI 兼容接口（LM Studio、Ollama、vLLM、llama.cpp server 等）。
- **Dry-run 预览模式** —— 先看全部建议，不写任何文件。
- **空结果重试** —— 模型返回空答案时自动重试。
- **兜底规则** —— 模型反复失败时，用笔记标题作别名、父目录名作标签。
- **无损合并** —— 将新建议与已有 `aliases`/`tags` 取并集（排序 + 去重），保留人工/历史标签。
- **原子写入** —— 先写临时文件再 `os.replace()`，崩溃也不会损坏笔记。
- **彩色控制台输出** —— 输出重定向到文件时自动关闭颜色。

## 工作原理

```
扫描仓库 (*.md)
   │
   ├─ 读取 frontmatter 与正文
   ├─ title = frontmatter.title 或文件名
   │
   ├─ 调用大模型（标题 + 正文前 1500 字符）
   │     ├─ 成功   → 解析 JSON → { aliases, tags }
   │     └─ 为空   → 重试（最多 RETRY_TIMES 次）
   │                     └─ 仍为空 → 兜底规则
   │
   ├─ 与已有 aliases/tags 合并（并集、排序、去重）
   │
   └─ 写入（live）或预览（dry）
```

## 环境要求

- Python 3.8+
- 一个正在运行的 OpenAI 兼容大模型服务（本地或远程）

## 安装

```bash
git clone <your-repo-url>
cd <your-repo>

# 建议创建并激活虚拟环境
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install python-frontmatter openai
```

## 配置

编辑 `sync_note.py` 顶部的配置区域：

| 变量                  | 说明                                        | 默认值                         |
|-----------------------|---------------------------------------------|--------------------------------|
| `OBSIDIAN_VAULT_PATH` | Markdown 笔记根目录                         | `/Users/mac/Downloads/Sample`   |
| `API_BASE_URL`        | OpenAI 兼容接口的 base URL                  | `http://192.168.1.10:8000/v1`  |
| `API_KEY`             | 接口密钥                                    | `api_key`                     |
| `MODEL_NAME`          | 请求的模型名                                | `gemma-4-12B`                  |
| `RUN_MODE`            | `"live"` 写入；`"dry"` 仅预览               | `"dry"`                        |
| `MAX_WIDTH`           | 控制台折行宽度                              | `100`                          |
| `RETRY_TIMES`         | 模型返回空时的总尝试次数                    | `2`                            |
| `USE_COLOR`           | 彩色输出（根据 TTY 自动判断）               | `sys.stdout.isatty()`          |

## 使用

先以 **dry-run** 模式运行，预览建议而不改动任何文件：

```bash
python sync_note.py
```

确认结果无误后，把 `RUN_MODE = "live"`，再次运行即可写入元数据。

## 生成规则

提示词要求模型输出 JSON，并遵循以下约束：

- **aliases**：1–5 个人们可能搜索的别名；标题本身足够清晰时可包含标题；不能为空。
- **tags**：2–6 个小写 kebab-case 主题标签（如 `macos`、`shell`、`deployment`）；不能为空。
- 若正文主要是代码/命令，则根据标题推断标签。

标签会被规范化为小写，空格替换为连字符。

## 注意事项

- 在 `live` 模式下运行前，请先备份仓库（或用 git 管理）。
- 配置写死在文件顶部，尚未支持环境变量或命令行参数。
- 示例值（`API_BASE_URL`、`API_KEY`、`MODEL_NAME`）是本地环境的占位符，请替换为你自己的。

## 项目结构

```
.
├── sync_note.py      # 主脚本
└── README.md         # 说明文档
```

## 许可证

[MIT](LICENSE)
