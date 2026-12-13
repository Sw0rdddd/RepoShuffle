# 0.6.0 验证记录

本记录区分本地工具验证与推送 `main` 后的 GitHub Actions 复验；布局版本 5、清单 schema 4 保持不变。[0.5.0 记录](evaluation-0.5.0.md)及更早历史记录原样保留，不改写为 0.6.0 复测。

## 范围与变更

- **公共核心**：`env`/`venv` 改为按虚拟环境特征识别，避免误排业务包；`matches()` 支持零层 `**`、单层 `*` 及 Windows 反斜杠规范化；统一 TOML（支持 UTF-8 BOM）、安全路径校验和大小写碰撞检测；`.gitignore` 非 UTF-8 编码转为受控 `ShuffleError`；发布阶段对未变更磁盘后备文件采用单次读盘双写镜像校验；适配 Python 3.12+ `shutil.rmtree(..., onexc=...)`；`inspect` 无 `--mode` 时一并拒绝未使用的 `--seed`/`--max-depth`；清理冗余分支与工作区残留产物。
- **Python Adapter 与运行时**：修复 `--include` 绕过 `test_*.py`/`*_test.py` 保护；修复 `references.py` 中 f-string（`FormattedValue`）、多参数 `Path(a, b, c)`、相对路径 `resolve()`/`abspath()` 错用工具 CWD 的问题，并补齐 `parents[n]`、`with_name`/`with_suffix`、`open(file=...)` 及 `list[Path]`；修复 `bootstrap` 单行 `from __future__ import ...; stmt` 偏移；`runtime.py` 改用 `sys.path_hooks` 防止 `sys.path_importer_cache.clear()` 破坏 `pkgutil.iter_modules`，并为 `install_aliases` 增加去重与 `.` 边界检查；兼容 Poetry 2.0+ 纯 PEP 621、`setup.py` 元组 `packages` 与 PEP 263 编码、`pyproject.toml` + `setup.cfg` 混用、Hatch `[tool.hatch.version] path` 锚点及生成名大小写不敏感避让。
- **Java Adapter**：`maven-compiler-plugin` 按生产 `compile` 执行单元聚合过滤校验（兼容 Java 8 + `module-info.java` 双 execution），`_ant_match` 支持尾随 `/` 与前导 `/`；支持同仓 `<parent>` POM 继承与本地 `<properties>` 解析，外部父 POM 放宽非重叠显式 `--source-dir`；Gradle 扫描剥离注释与 `test`/`javadoc`/`checkstyle`/`spotbugs` 非生产块并优雅处理非 UTF-8 编码；`java_paths.py` 修复字符字面量 `'"'` 与 Java 15+ 文本块 `"""..."""` 解析并扩展扫描 `.kt`/`.groovy`；`java_build.py` 避免 execution 覆盖插件级 `sourceFileIncludes`；支持在 `reposhuffle.toml` 中通过 `java.build-system` 消解双 Maven/Gradle 仓库歧义。
- **文档引用与 README**：修复 `_prose()` 将单行三反引号行内代码误判为未闭合围栏及跨行未闭合 HTML 标签过度屏蔽的问题；美化中英文 README（居中头部与徽章）。

## 本地验证

环境：Windows / Python 3.13.13（本地 PATH 未安装 Maven/Gradle，不本地重跑完整真实仓库矩阵）。

- `ruff check src tests scripts`：通过（0 错误）。
- `ruff format --check src tests scripts`：通过（46 文件全部合规）。
- `pytest -q --basetemp=.tmp/pytest`：**332 通过、9 跳过**（8 项本地缺少 Maven/Gradle 的受控构建用例 + 1 项 Windows 符号链接权限用例；含新增 16 项回归测试）。
- `python -m build --outdir .tmp/dist`：通过（成功构建 `reposhuffle-0.6.0.tar.gz` 与 `reposhuffle-0.6.0-py3-none-any.whl`）。

## 远端 Actions 复验

对应提交 `a494f57e83ba7ae0cc60559d736e783969d274a3`（工具版本 `0.6.0`）：

- **[checks #49094073466](https://github.com/Sw0rdddd/RepoShuffle/actions/runs/49094073466)**：**8/8 全部通过**（`ubuntu-latest` / `windows-latest` × Python `3.10`–`3.13`，含 Java 17 + Maven + Gradle 9.1.0 受控构建用例、Ruff 检查与格式校验、sdist/wheel 打包构建）。
- **[real-repository compatibility #49094073574](https://github.com/Sw0rdddd/RepoShuffle/actions/runs/49094073574)**：对照矩阵 **37/40 通过**（另含 1 个成功的 `profiles` 配置生成任务，合计 38/41 任务成功）：
  - **Python 矩阵：20/20 全部通过**（10 仓库 × Windows/Linux，flat/random × seed=42/123，含 wheel 构建、隔离安装与导入检查）。
  - **Java 矩阵：17/20 通过**（Commons CSV、Codec、CLI、Text，Gson、jsoup、Jackson Core、SpotBugs 双平台通过；Mockito Windows 通过；全部通过项均满足完整测试节点/结果对照、JAR 类清单一致及逐文件生产编译输入覆盖）。
  - **3 项未通过的真实记录**（严格保留，不豁免节点或修改上游断言）：
    1. `commons-lang`（Linux 与 Windows，2 项）：未转换原版在 `org.apache.commons.lang3.time.FastDatePrinterTimeZonesTest.testCalendarTimezoneRespected` 出现 9 处上游时区/冬令时（MDT/MST、CDT/CST、PDT/PST）断言失败（`original exit=1`，`baseline_failed=True`），未进入转换版测试，不属于 RepoShuffle 转换引入的问题。
    2. `mockito`（Linux，1 项）：Windows 双种子与 Linux `random-123`（2212 通过、72 跳过，430 个迁移源码编译输入覆盖与 JAR 类清单一致）均通过；仅 Linux `random-42` 在并发测试 `StrictStubbingEndToEndTest::concurrent_sessions_in_different_threads` 产生 1 次 JUnit 失败记录（Gradle 退出码为 `0`，430 个迁移源码编译输入覆盖与 JAR 类清单仍一致），按严格节点对照规则判为未通过。

## 完整复验通过（CI 与测评环境修正）

针对上一轮暴露的三类非转换语义失败（Maven Central 并发下载 `HTTP 429`、`commons-lang 3.17.0` 上游时区时钟用例非确定性基线失败、Mockito 上游 `retryTest` 任务的 JUnit 结果未归并），在提交 `53ffe838e984ad1631d8ba9e9faedd974f424de7` 中做通用修正（不跳过测试、不修改上游断言、不放宽节点对照）：

- `.github/workflows/compatibility.yml`：为固定 Maven `3.9.9` 安装增加指数退避重试、Apache Archive 备用镜像及严格 SHA-512 校验，避免并发触发 `HTTP 429`。
- `evaluation/java.json`：将 `commons-lang` 固定版本更新至上游已修复 `FastDatePrinterTimeZonesTest` 季节时间点确定性问题（PR #1854）的 `rel/commons-lang-3.22.0`（`562de6e40e0742f471adefcf05bd4b273d995028`），仍保持十仓库及完整 `clean verify` 范围；为 `mockito` 声明上游重试报告路径 `retry_reports`。
- `scripts/evaluate.py` 与 `tests/test_evaluation.py`：仅在构建退出码为 `0` 且重试 XML 中对应节点全部通过、无失败/错误时，将上游重试任务通过的节点最终状态归并并审计记录 `retried_passed`；若重试仍失败或构建退出非 `0` 则严格保持失败。本地 `ruff` 与 `tests/test_evaluation.py`（32 通过）复验通过。

对应提交 `53ffe838e984ad1631d8ba9e9faedd974f424de7`（工具版本 `0.6.0`）的远端全量结果：

- **[checks #49097668506](https://github.com/Sw0rdddd/RepoShuffle/actions/runs/49097668506)**：**8/8 全部通过**（Windows/Linux × Python 3.10–3.13，含 Java 17 + Maven + Gradle 9.1.0 受控构建用例、Ruff 检查与格式校验及 sdist/wheel 构建）。
- **[real-repository compatibility #49097668519](https://github.com/Sw0rdddd/RepoShuffle/actions/runs/49097668519)**：**40/40 对照任务全部通过**（另含 1 个成功的 `profiles` 配置生成任务，合计 **41/41 任务全部成功**）：
  - **Python 矩阵：20/20 全部通过**（10 仓库 × Windows/Linux，flat/random × seed=42/123，含 wheel 构建、隔离安装与导入检查）。
  - **Java 矩阵：20/20 全部通过**（10 仓库 × Windows/Linux，random × seed=42/123，全部满足完整测试节点/结果对照、JAR 类清单一致及逐文件生产编译输入覆盖）。

随后因文档提交 `ca36f4a` 自动重跑矩阵（`#49101644151`）时，`ubuntu-latest / jsoup` 在未转换原版执行 Maven 解析 `maven-javadoc-plugin:3.11.1` 时遭遇 Maven Central 并发限流 `HTTP 429`。在提交 `648ca8cb5b5faa4dbd114230d5612e6493100944` 中为 `.github/workflows/compatibility.yml` 补充 `~/.m2/repository` 缓存、`max-parallel: 10`、`MAVEN_OPTS` 的 `429` 自动退避重试（`aether.transport.http.retryHandler.serviceUnavailable=429,500,502,503,504`）及纯文档 `paths-ignore` 后，再次全量复验全部通过：

- **[checks #49104788428](https://github.com/Sw0rdddd/RepoShuffle/actions/runs/49104788428)**：**8/8 全部通过**。
- **[real-repository compatibility #49104788383](https://github.com/Sw0rdddd/RepoShuffle/actions/runs/49104788383)**：**40/40 对照任务全部通过**（含 `profiles` 合计 **41/41 全部成功**，无 429 限流报错）。
