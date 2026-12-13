<div align="center">

# RepoShuffle

**重排 Python / Java 源码结构，保留逻辑身份。**

[![Version](https://img.shields.io/badge/version-0.6.0-2563eb?style=for-the-badge)](pyproject.toml)
[![Python](https://img.shields.io/badge/Python-3.10–3.13-3776ab?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![Languages](https://img.shields.io/badge/语言-Python%20%7C%20Java-0f766e?style=for-the-badge)](docs/architecture.md)
[![Interface](https://img.shields.io/badge/接口-CLI%20%2F%20API-475569?style=for-the-badge)](#python-api)
[![CI](https://img.shields.io/github/actions/workflow/status/Sw0rdddd/RepoShuffle/ci.yml?branch=main&style=for-the-badge&label=checks)](https://github.com/Sw0rdddd/RepoShuffle/actions/workflows/ci.yml)

[English](README.md) · **简体中文** · [文档](docs/README.md) · [测评](docs/evaluation.md) · [局限性](docs/limitations.md) · [审查记录](docs/review.md)

</div>

---

<div align="center">

| 模式 | 适用语言 | 效果 |
| :---: | :---: | :--- |
| **Flat** | Python | 实现文件集中到同一层，重名以数字后缀消解 |
| **Random** | Python & Java | 生成可复现的分组目录树，由 `seed`、`complexity` 和 `max-depth` 控制 |

</div>

> **Python** 在同一源码根下默认跨包混排，独立源码根分别处理（Flit 保持单包交付边界）。测试、文档、资源和配置默认保留原位，输出自包含：公开 `import` 通常无需修改，物理导入复用规范模块身份，命名空间路径可动态扩展。

## 快速开始

在本仓库根目录安装（支持 Python 3.10–3.13，建议使用虚拟环境）：

```bash
python -m pip install .

# 查看识别结果与保留原因，不写文件
reposhuffle inspect ./demo

# 预览布局与静态检查
reposhuffle shuffle ./demo --mode random --seed 42 --dry-run

# 生成随机布局，或扁平化实现代码
reposhuffle shuffle ./demo --mode random --seed 42
reposhuffle shuffle ./demo --mode flat
```

默认在输入项目同级生成配对输出，**不修改原项目、不覆盖已有目录**：

```text
demo-shuffled/
├── original/       # 原结构快照
├── shuffled/       # 重排后的完整项目
└── manifest.json   # 参数、映射、保留原因与静态检查
```

在独立虚拟环境中，按原项目流程安装依赖并运行测试：

```bash
cd ./demo-shuffled/shuffled
python -m pip install -e .
python -m pytest tests/
```

## Java（随机模式）

```bash
reposhuffle shuffle ./java-demo --language java --mode random --seed 42 --dry-run
reposhuffle shuffle ./java-demo --language java --mode random --seed 42
```

面向 Maven/Gradle 递归收集的生产源码，保留文件名、原始字节及 `package` 声明；测试、资源和描述符保留原位，不生成加载器或原路径源码副本。规划无需 JDK，**不执行 Java 编译**。

- 一次只转换一种语言；自动识别优先使用根构建标识，混合仓库需显式传 `--language`。
- 同目录同时包含 `pom.xml` 和 `build.gradle(.kts)` 时，可在根目录 `reposhuffle.toml` 中通过 `[java] build-system = "maven" | "gradle"` 消解歧义。
- 边界与细节详见 [Java 指南](docs/java.md)、[Adapter 架构](docs/architecture.md) 与 [审查记录](docs/review.md)。

## 随机布局示例

两种语言均使用 `random`、`seed=42`、默认复杂度 `0.7`、最大深度 `3`、布局版本 5（仅展示源码文件，省略 Java 保留空目录）：
- **Python**：八个模块，示例于 0.3.4 下生成（历史示意，不作为 0.6.0 验证记录）。
- **Java**：八个生产文件，示例于 0.4.1 下生成；源码根为 `src/main/java`，保留原包路径后缀，`max-depth` 仅控制随机编号树。

```text
# Python 原始         # Python 随机                   # Java 原始                 # Java 随机
sample/               sample/                         src/main/java/              src/main/java/
├── __init__.py       ├── __init__.py                 └── demo/                   └── demo/
├── api.py            ├── _internal_runtime.py            ├── Main.java               └── _internal_code/
├── cache.py          ├── _internal_routes.py             ├── api/                        ├── demo/
├── client.py         └── _internal_code/                 │   └── Client.java             │   ├── api/
├── config.py             ├── __init__.py                 ├── core/                       │   │   └── Client.java
├── errors.py             ├── _internal_aliases.py        │   ├── Cache.java              │   ├── core/
├── models.py             ├── api.py                      │   └── Engine.java             │   │   └── Engine.java
├── parser.py             ├── client.py                   ├── model/                      │   ├── model/
└── utils.py              ├── errors.py                   │   ├── Config.java             │   │   └── Config.java
                          ├── parser.py                   │   └── User.java               │   └── util/
                          └── module_1/                   └── util/                       │       └── Parser.java
                              ├── __init__.py                 ├── Parser.java             └── module_1/
                              ├── cache.py                    └── Strings.java                └── demo/
                              ├── config.py                                                       ├── Main.java
                              ├── models.py                                                       ├── core/
                              └── utils.py                                                        │   └── Cache.java
                                                                                                  ├── model/
                                                                                                  │   └── User.java
                                                                                                  └── util/
                                                                                                      └── Strings.java
```

- **Python**：公开导入如 `from sample.cache import VALUE` 无需修改；`runtime/routes/aliases` 辅助文件为运行必需。
- **Java**：只改变物理源码路径（例如 `Cache.java` 移至 `demo/_internal_code/module_1/demo/core/Cache.java`，内部保持 `package demo.core;`），`pom.xml`、`src/test/java`、`src/main/resources` 原位保留。

## CLI 参数

| 参数 | 说明 |
| :--- | :--- |
| `--language auto\|python\|java` | 选择一种语言，默认 `auto`；Java 仅支持 `random` |
| `--source-dir 相对路径` | 指定生产源码根（相对选定项目根）；可重复，不修改构建配置 |
| `--mode flat\|random` | `shuffle` 默认 `random`；`inspect` 加此参数可查看完整规划 |
| `--seed 整数` | 随机种子；省略则自动生成并记录；`inspect` 传此参数须配合 `--mode` |
| `--max-depth 1..5` | 随机编号树深度上限，默认 `3`；Java 包路径后缀另计 |
| `--complexity 0..1` | 仅限随机模式，默认 `0.7`；越大分组越细、分支与层级越丰富 |
| `--subproject 相对路径` | 从工作区中选择单个独立项目，仅快照该项目 |
| `--include 路径或通配符` | 筛选要移动的实现文件（`**` 支持零层匹配）；可重复 |
| `--exclude 路径或通配符` | 筛选保留原位的文件或目录（仍会复制）；可重复 |
| `-o, --output 路径` | 配对输出容器，父目录须存在；仅限 `shuffle` |
| `--dry-run` | 仅分析，不写输出；仅限 `shuffle` |
| `--version` / `--help` | 查看版本 / 帮助 |

```bash
# 调整树形并指定输出位置
reposhuffle shuffle ./demo --seed 42 --complexity 0.85 --max-depth 2 -o ./results/demo-pair

# 单独处理工作区中的一个项目
reposhuffle shuffle ./workspace --subproject services/api --seed 42

# 使用通配符筛选实现范围（支持零层 ** 与重复参数）
reposhuffle shuffle ./demo --include 'backend/**/*.py' --exclude 'backend/vendor/**'
```

<details>
<summary><strong><code>--subproject</code> 与 <code>--source-dir</code> 怎么选？</strong></summary>

一个选项目边界，一个说明项目内生产源码位置；标准目录（`src/`、`src/main/java`）可自动识别，通常都不用写。

```text
workspace/                         # 输入目录
└── services/api/                  # 独立项目（--subproject services/api）
    ├── pom.xml
    └── src/
        ├── main/java/             # 生产源码根（--source-dir src/main/java）
        └── test/java/             # 测试，保留原位
```

- `--subproject services/api` 只快照 `workspace/services/api`；切勿截断仍依赖外部父 POM 或兄弟模块的子模块。
- `--source-dir src/main/java` 替代默认发现范围，但仍复制完整项目文件，**不会修改 Maven/Gradle 编译目录**。
- 限制具体迁移文件请用 `--include` / `--exclude`，不要通过扩大或缩小源码根来筛选。

</details>

<details>
<summary><strong>源码选择、布局与文档引用规则</strong></summary>

- 自动识别打包配置（`pyproject.toml`、`setup.cfg`、支持同仓父 POM 继承的 `pom.xml`、Gradle 构建脚本）和实现目录；需要时可在 `pyproject.toml` 的 `[tool.reposhuffle] source-dirs` 或 `reposhuffle.toml` 的 `[java]` 下配置 `source-dirs` / `build-system`。
- 遵循根级及嵌套 `.gitignore`（含 `!` 规则）；命中项即使被 `--include` 选中仍保持原位。`venv`/`env` 按虚拟环境标记识别，不误删名为 `env` 的业务源码包。
- 测试目录与 `test_*.py` / `*_test.py` 不会被 `--include` 误迁。Git 历史、缓存及构建产物不复制。
- 实现移入 `_internal_code/`（全链路大小写不敏感避让）。当前布局版本为 `5`，清单 schema 为 `4`。
- `.md` / `.markdown` 中明确的本地文件链接及引用定义自动更新并记入 `manifest.json`；代码块、行内代码、HTML、目录链接及其他文档格式仅发 `DOCUMENTATION_PATH` 警告不改写；非 UTF-8 文档发 `DOCUMENTATION_ENCODING`。

</details>

也支持 `python -m reposhuffle`。stdout 输出 JSON 报告；退出码 `0` 表示通过，`2` 表示输入、转换或文件错误。

## Python API

```python
from reposhuffle import apply_plan, build_plan, inspect_project

inspection = inspect_project("./demo")
plan = build_plan(
    "./demo",
    mode="random",
    seed=42,
    max_depth=3,
    complexity=0.7,
    include=["backend/**/*.py", "lib/**"],
    exclude=["backend/vendor/**"],
)
if plan.ok:
    output = apply_plan(plan, output="./results/demo-pair")
else:
    report = plan.to_dict()
```

- `inspect_project`：只读源码识别与保留原因。
- `build_plan`：只读规划，改写内容在内存渲染，未改动资源磁盘后备；不执行目标代码。
- `apply_plan`：流式哈希校验并发布配对快照；拒绝过期输入或校验后被改动的计划。

## 验证边界

转换仅执行 Python 静态编译或 Java 原字节/源码边界检查及公共目标/清单检查，**不证明功能等价，也不自动安装依赖或运行目标测试**。文件路径与回溯会变化；源码扫描、自定义加载器、特殊构建和类型检查可能需要适配。符号链接不自动跟随；这不是源码加密工具。

**0.6.0** 修复了全面审查发现的目录排除、glob 匹配、编码与 BOM、Python 路径钩子与静态路径求值、现代构建后端适配、Java 多执行单元 Maven 过滤、同仓父 POM 继承、Gradle 注释/非生产块误阻断及 Java 文本块/字符字面量锚点等问题。详见 [0.6.0 验证记录](docs/evaluation-0.6.0.md)、[测评方法](docs/evaluation.md)、[局限性](docs/limitations.md) 与 [审查记录](docs/review.md)。完整真实仓库结果以相应提交的 Actions 运行记录为准。

## 开发

```bash
python -m pip install -e '.[dev]'
python -m ruff check src tests scripts
python -m ruff format --check src tests scripts
python -c "from pathlib import Path; Path('.tmp').mkdir(exist_ok=True)"
python -m pytest -q --basetemp=.tmp/pytest
python -m build --outdir .tmp/dist
```

CI 配置为 Windows / Linux × Python 3.10–3.13（`checks`），以及在 GitHub Actions 运行的固定十仓库 Python / 十仓库 Java 对照矩阵（[`evaluation/python.json`](evaluation/python.json)、[`evaluation/java.json`](evaluation/java.json)、[`scripts/evaluate.py`](scripts/evaluate.py)）。
