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

推送 `main` 后的 `checks`（Windows/Linux × Python 3.10–3.13，含 Java 17 + Maven + Gradle 受控构建用例）与 `real-repository compatibility`（Python 10 仓库 + Java 10 仓库 × Windows/Linux，共 40 项对照任务）待运行完成后按实际结果回填。
