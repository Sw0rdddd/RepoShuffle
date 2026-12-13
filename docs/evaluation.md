# 测评方法与状态

## 当前状态

0.6.0 的[验证记录](evaluation-0.6.0.md)记录代码全面审查后的修复、优化、泛化性增强与验证状态；0.5.0 的[历史验证记录](evaluation-0.5.0.md)记录选集调整与完整分支验收结果；0.4.1 的[历史修复验证](evaluation-0.4.1.md)覆盖四项审查问题与严格的生产编译输入覆盖，修复及原始反例见[审查记录](review.md)。完整真实仓库对照结果以相应提交的 [Actions](https://github.com/Sw0rdddd/RepoShuffle/actions/workflows/compatibility.yml) 为准，不将尚未执行的步骤写成通过。0.4.0 的[实施阶段记录](evaluation-0.4.0.md)原样保留，不代表新版本复测。

下方[历史记录](#历史验证记录)保留 0.3.4 及更早的原始版本与结果，其中远端通过对应 0.3.3，不覆盖 0.4.0/0.4.1。方法、配置和工作流存在，不表示已经执行。

## 唯一公开配置与入口

- [Python](../evaluation/python.json)：十仓库，flat/random；依赖、提交和测试范围由配置声明。
- [Java](../evaluation/java.json)：十仓库，random；配置声明提交、JDK、构建工具版本、生产源码根、任务、报告和 JAR 范围。部分 Gradle 项目仅覆盖声明的核心构建单元，不是全仓库全任务验证。
- 共用 [scripts/evaluate.py](../scripts/evaluate.py)。完整真实仓库矩阵仅在 [Actions](../.github/workflows/compatibility.yml) 中执行；不在本地或 Docker 重跑，不另建备选仓库组。

CI 使用 Windows/Linux、seed=42/123。推送 `main`（非纯文档变更）、每周一北京时间 00:00 和手动触发自动运行完整矩阵；纯文档/README 提交不触发远端真实仓库重跑，Maven 任务启用本地仓库缓存、并发限流与 429 自动重试。

## 当前对照规则与缺口

1. 校验仓库固定提交，拒绝已修改的 tracked 文件；新克隆默认保存仓库本地 `core.autocrlf=false`，profile 可显式声明 `checkout_eol=native` 使用平台原生换行；子模块初始化使用相同设置，均遵守上游 `.gitattributes`，不修改全局 Git 配置或夹具；生成 original/shuffled 配对快照。
2. 原版与转换版使用相同配置、依赖、构建/测试命令和上游断言。没有失败节点豁免，也不改上游断言或取消检查。
3. 比较 JUnit 节点、重复次数和结果，拒绝新增、缺失、变化及新增失败。Java 报告带模块/任务目录身份；对于上游构建自带独立重试任务（如 Mockito 的 `retryTest`）且构建以退出码 `0` 完成的项目，可通过配置声明 `retry_reports`，仅归并在重试报告中全部通过、无失败/错误的节点最终结果并审计记录 `retried_passed`；非空报告不等于证明收集了所有预期测试。
4. Python 可执行 wheel 构建、隔离安装及导入检查。Java 要求非空 JAR 类名清单且两版一致，并要求每个迁移 Java 文件在两版都出现在生产编译输入中。Maven 读取 compile/inputFiles.lst，并用生产 compile 阶段的 javac 文件对象诊断补足非增量编译证据，不从 testCompile/Javadoc 取证；Gradle 用临时 init script 记录成功 JavaCompile 的源码和 class 输出，并按选中生产 JAR 的实际 class 输入关联编译任务；不局限于 main，也不把仅有测试编译的文件算作生产迁移。禁用守护进程、构建/配置缓存并强制重跑。缺少编译证据即失败，不按 Java 文件名猜 class 名；不比较 class 字节，也不声称由此证明所有运行行为等价。
5. 报告保留工具版本、实际 profile、日志和对照结果。`--append` 不覆盖已有项目，并检查已有结果的版本、提交和已记录的 profile。

JUnit 与 JSON 报告流式处理，保留全部节点、重复次数和结果，不为大规模测试缩减范围。Gradle 对实际调度的 Test 任务启用 JUnit XML 报告，不更改测试或断言。构建超时会清理进程树；原版构建/测试失败则立即记录失败，不继续生成可被误解为有效对照的转换版结果。

profile 可声明真实 VCS 元数据环境、JVM 资源/并发选项和 CI 超时预算；两版一致使用，不以跳过测试替代资源配置。手动 Actions 可用 `projects=java/jsoup,java/commons-csv` 定点复验同一公开配置；main 推送和定时仍默认完整矩阵。经授权替换 Commons IO、JUnit5、Caffeine 后，当前仍为十仓库；原失败、替换原因和未覆盖范围见[局限性](limitations.md#真实仓库替换与未覆盖场景)。不将更换测试集表述为原仓库已兼容。工作流按声明的超时预算为长任务拆分 seed，每个 seed 仍独立执行原版及完整转换版测试；附件名称带 seed 组，避免六小时任务上限吞掉全部证据。

测试和构建会执行上游代码，应使用隔离环境。使用前阅读脚本 `--help`；输出必须是新目录，追加仅限 `--append --projects ...`。

## 本地验证边界

本地仅运行工具单测、静态检查、必要受控定点工程和工具构建/安装验证，按改动范围选择。受控 Java 构建用例需要 JDK/Maven/Gradle；工具不在 PATH 时可通过 `REPOSHUFFLE_MAVEN`、`REPOSHUFFLE_GRADLE` 指定路径。跳过工具缺失用例，不算构建验证通过。

版本验证记录只写实际执行结果及其环境。后续修复的复验单独标明，不把历史通过数改写为新版本或新工作树结果；局限性与开放问题分别见[局限性](limitations.md)、[审查记录](review.md)。

## 历史验证记录

以下内容从原版本文档合并保留，原版本、提交、计数及陈述不变。“当前”“本轮”均指记录当时，不代表本次工作树或新版本复测。

<details>
<summary>0.3.4 及此前原始记录</summary>

# 真实仓库测评（0.3.4）

版本说明：下方历史本地矩阵执行时标识为 0.3.2，保留原始报告；补齐 Python 3.10 资源导入兼容后发布 0.3.3，并完成远端复测。当前版本为 0.3.4，历史结果不等同于此版本复测。

## 远端复测

[GitHub Actions #40542911307](https://github.com/Sw0rdddd/RepoShuffle/actions/runs/40542911307) 已完整通过，对应提交 `7e3133225e6372785e540edcb5e61d67948bf6cd`、工具版本 **0.3.3**：10 仓库 × Windows/Linux 共 20 个对照任务全部成功，Python 3.13，flat/random 均使用 seed=42、123，并执行 wheel 隔离验证。原始报告见该运行附件；下方本地计数保留原始记录，不替换为远端计数。

当前 **0.3.4** 改用中性生成名称、增加文档引用修正与警告，布局版本升至 5；上述 0.3.3 远端记录不包含这些修改。

## 0.3.4 本地验证

Windows / Python 3.13.13：中性命名修改时工具单测 **223 通过、1 跳过**（符号链接权限）；加入文档链接修正与警告后，本轮工具单测 **246 通过、1 跳过**，其中新增 23 项文档回归。Ruff 检查及格式检查通过，sdist → wheel 构建及隔离目标目录安装、导入通过。README random 示例已实际生成并验证公开导入、物理模块身份和测试；文档回归验证输入及原版快照不变、转换版链接更新和清单审计。未在本地重跑完整真实仓库矩阵；完整远端结果以对应提交的 [Actions 运行记录](https://github.com/Sw0rdddd/RepoShuffle/actions/workflows/compatibility.yml)为准。

### 定点真实仓库验证

经明确授权，在 Windows / Python 3.13.13 上使用公开配置中的 Rich 固定提交 `9d8f9a372cc5916fd4781fec207ced7ddac2f08f` 对 0.3.4 做本地定点验证：

- flat/random × seed=42、123，共 4 个布局，各迁移 82 个实现文件。原版和全部转换版均为 **984 通过、23 跳过**，JUnit 节点及结果完全一致，无新增、缺失、结果变化或新增失败。
- 原版与 4 个转换版的 **5 个 wheel** 均完成构建、安装和源码目录外隔离导入。
- Rich 原始文档没有命中需修正的本地源码链接。另在克隆内临时追加一份文档探针，未改上游源码或测试：flat/random、seed=42 各自动修正 2 处链接，对代码示例、行内路径、目录引用在 3 行发出警告；外部 URL 和逻辑导入未改，输入及原版快照原样保留，输出未携带 Git 历史。探针验证后已从克隆移除。

以上为单仓库定点验证，不冒充完整真实仓库矩阵或远端 Actions 通过。

## 范围与方法

- 公开维护一套 **10 仓库通过集**；固定提交、依赖和测试范围见[配置](../evaluation/python.json)。通过集不代表工具限制已消除。
- 本地 Windows / Python 3.13.13，以及 Linux 原生文件系统 / Python 3.13.16；flat、random 均验证 seed=42、123，使用默认选择范围、complexity=0.7、max-depth=3。
- 原版与转换版使用相同依赖、命令和上游断言，严格比较 JUnit 节点及结果；仅按快照根和转换映射归一化路径。测试根目录显式隔离，不继承外围 conftest。
- **80 个转换布局全部匹配原版；100 个 wheel 均完成构建、安装及源码目录外导入。**各布局均有实际模块迁移，记录文件合计完成 86,340 次哈希核对。

## 原版基线

以下为通过数，不含跳过或预期失败；每个平台的四种转换布局均与其原版节点及结果一致，不要求不同平台的计数相同。

| 仓库 | 测试范围 | Windows | Linux |
| --- | --- | ---: | ---: |
| Flask | `tests/` | 494 | 494 |
| Rich | `tests/` | 984 | 956 |
| Lark | `tests/__main__.py` | 1181 | 1181 |
| Packaging | `tests/`，保留上游默认 property 排除 | 63349 | 63350 |
| SQLAlchemy | base、sql、ORM unitofwork；SQLite、纯 Python | 9468 | 9468 |
| Sphinx | `tests/test_util` | 229 | 229 |
| attrs | `tests/`，不含可选类型检查 | 1342 | 1342 |
| Jinja2 | `tests/` | 909 | 909 |
| tomlkit | `tests/`，包含固定提交的子模块测试数据 | 869 | 869 |
| itsdangerous | `tests/` | 297 | 297 |

没有修改上游断言、删除失败测试或放宽验收条件。验收额外要求原版构建链成功、测试节点可比较；上游测试写回的少量换行夹具仅在测试结束后恢复原始字节，并单独记录。

## 工具与复现

- 已修复 Python 3.10 的标准库资源读取器导入兼容性。工具测试在 Windows 的 Python 3.10 / 3.13 各为 221 通过、1 跳过（符号链接权限）；Linux 的两个版本各为 222 通过。Ruff、格式及 sdist → wheel 构建通过。
- [测评脚本](../scripts/evaluate.py)支持固定提交、多种子、子模块初始化和隔离 wheel 验证；[工作流](../.github/workflows/compatibility.yml)从配置生成 Windows/Linux 矩阵，推送 `main` 时自动运行，也支持每周一北京时间 00:00 定时和手动运行，原始产物通过 CI 附件提供。克隆和运行产物不随源码提交。后续完整仓库矩阵仅交给 GitHub Actions，本地仅运行工具单测和必要的定点验证，不使用 Docker 重跑完整矩阵。
- 上述表格及工具测试计数为历史本地验证；远端复测范围和版本见上节。不将完整框架测试、其他 Python 版本、可选后端或未执行的 CI 视为已通过。构建依赖遵循上游配置，可能随时间变化；限制见[局限性](limitations.md)。

</details>
