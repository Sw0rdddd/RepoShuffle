"""Byte-preserving Java relocation within Maven/Gradle source-set boundaries.

Java package declarations determine binary names. Standard recursive source
collection can compile files independently of their physical package paths.
No target scripts, effective POMs or Gradle models are executed during planning.
"""

from __future__ import annotations

import collections
import posixpath
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path, PurePosixPath

from ..contents import SnapshotContents, file_hash
from ..inventory import _walk_tree, matches, record_case_collisions
from ..layout import NumberedLayout
from ..models import Diagnostic, FileRecord, Inspection, Plan, ShuffleError, SourceUnit
from ..paths import load_toml
from ..transform import relocate, storage_prefix
from .java_build import adapt_maven_plugins
from .java_paths import overlay_anchors, source_anchors

_BUILD_FILES = {"pom.xml", "build.gradle", "build.gradle.kts"}
_SETTINGS = {"settings.gradle", "settings.gradle.kts"}
_ARTIFACTS = {"build", "target", "out"}
_AUXILIARY = {
    "test",
    "tests",
    "fixtures",
    "examples",
    "docs",
    "doc",
    "benchmarks",
    "buildSrc",
    "build-logic",
}
_GRADLE_LEXER = re.compile(
    r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\r\n]*|/\*[\s\S]*?\*/'
)
_GRADLE_NON_PRODUCTION = re.compile(
    r"(?:sourceSets\.test|tasks\.(?:named|withType)\s*\([^)]*(?:test|javadoc|checkstyle|spotbugs|pmd)[^)]*\)|"
    r"\b(?:test|javadoc|testFixtures|checkstyle\w*|spotbugs\w*|pmd\w*))\s*\{"
)


def _configuration(source: Path) -> tuple[list[str] | None, str | None]:
    path = source / "reposhuffle.toml"
    if not path.is_file():
        return None, None
    config = load_toml(path, "reposhuffle.toml")
    section = config.get("java", {})
    if not isinstance(section, dict):
        raise ShuffleError("java must be a table in reposhuffle.toml")
    roots = section.get("source-dirs")
    if roots is not None and (
        not isinstance(roots, list)
        or not roots
        or any(not isinstance(root, str) or not root or Path(root).is_absolute() for root in roots)
    ):
        raise ShuffleError("java.source-dirs must be a nonempty list of relative paths")
    build_system = section.get("build-system")
    if build_system is not None and build_system not in {"maven", "gradle"}:
        raise ShuffleError("java.build-system must be 'maven' or 'gradle'")
    return roots, build_system


def _strip_gradle_comments(text: str) -> str:
    return _GRADLE_LEXER.sub(
        lambda match: " " if match[0].startswith(("/*", "//")) else match[0], text
    )


def _strip_gradle_non_production(text: str) -> str:
    """Remove comments and balanced non-production blocks (test/javadoc/checkstyle)."""
    cleaned = _strip_gradle_comments(text)
    output: list[str] = []
    pos = 0
    length = len(cleaned)
    while pos < length:
        match = _GRADLE_NON_PRODUCTION.search(cleaned, pos)
        if match is None:
            output.append(cleaned[pos:])
            break
        output.append(cleaned[pos : match.start()])
        depth = 1
        index = match.end()
        while index < length and depth > 0:
            char = cleaned[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            index += 1
        output.append(" ")
        pos = index
    return "".join(output)


def _inside(source: Path, project: Path, raw: str) -> str:
    raw = raw.replace("${project.basedir}", str(project)).replace("${basedir}", str(project))
    if "${" in raw:
        raise ValueError(f"Unresolved source directory: {raw}; configure java.source-dirs")
    path = (project / raw).resolve()
    if not path.is_relative_to(source) or path == source:
        raise ValueError(f"Source directory must be strictly inside the input: {raw}")
    return path.relative_to(source).as_posix()


def _build_output(path: Path) -> bool:
    return path.name in _ARTIFACTS and (
        (path.parent / "src/main/java").is_dir()
        or any((path.parent / name).is_file() for name in _BUILD_FILES | _SETTINGS)
    )


def _projects(
    source: Path,
    paths: list[Path],
    ignored: set[str],
    configured: list[str] | None,
    preferred_system: str | None = None,
) -> dict[Path, str]:
    """Discover semantics only from the shared, nonignored inventory."""
    builds: dict[Path, set[str]] = {}
    selection = (
        [(source / root).resolve() for root in configured] if configured is not None else None
    )
    for path in paths:
        relative = path.relative_to(source)
        if relative.as_posix() in ignored or _AUXILIARY.intersection(relative.parts[:-1]):
            continue
        if path.name in _BUILD_FILES | _SETTINGS and (
            selection is None or any(root.is_relative_to(path.parent) for root in selection)
        ):
            builds.setdefault(path.parent, set()).add(path.name)
    projects = {}
    for directory, names in sorted(builds.items()):
        has_maven = "pom.xml" in names
        has_gradle = bool(names.intersection(_BUILD_FILES - {"pom.xml"}))
        if has_maven and has_gradle:
            if preferred_system is None:
                raise ShuffleError(
                    f"Ambiguous Maven/Gradle project: {directory.relative_to(source)}; "
                    "set java.build-system in reposhuffle.toml"
                )
            projects[directory] = preferred_system
        else:
            projects[directory] = "maven" if has_maven else "gradle"
    for path in paths:
        relative = path.relative_to(source).as_posix()
        if relative in ignored or not relative.endswith(".java"):
            continue
        if "/src/main/java/" not in "/" + relative:
            continue
        prefix = ("/" + relative).split("/src/main/java/", 1)[0].lstrip("/")
        if _AUXILIARY.intersection(PurePosixPath(prefix).parts):
            continue
        directory = source / prefix
        if selection is not None and not any(root.is_relative_to(directory) for root in selection):
            continue
        ancestors = [base for base in projects if directory.is_relative_to(base)]
        if ancestors and projects[max(ancestors, key=lambda base: len(base.parts))] == "gradle":
            projects.setdefault(directory, "gradle")
    return projects


def _parse_pom(path: Path) -> ET.Element:
    document = ET.fromstring(path.read_bytes())
    for element in document.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    return document


def _pom_chain(project: Path, source: Path) -> tuple[list[ET.Element], bool]:
    """Return [child, parent, ...] within source, and whether an external parent exists."""
    chain: list[ET.Element] = []
    visited: set[Path] = set()
    current = (project / "pom.xml").resolve()
    external_parent = False
    while len(chain) < 16 and current not in visited and current.is_file():
        visited.add(current)
        document = _parse_pom(current)
        chain.append(document)
        parent = document.find("parent")
        if parent is None:
            break
        rel_element = parent.find("relativePath")
        if rel_element is not None and not (rel_element.text or "").strip():
            external_parent = True
            break
        rel = (rel_element.text or "").strip() if rel_element is not None else "../pom.xml"
        candidate = (current.parent / rel).resolve()
        if candidate.is_dir():
            candidate = (candidate / "pom.xml").resolve()
        if candidate.is_relative_to(source) and candidate.is_file():
            current = candidate
        else:
            external_parent = True
            break
    return chain, external_parent


def _resolve_properties(raw: str, properties: dict[str, str]) -> str:
    for _ in range(8):
        updated = re.sub(
            r"\$\{([^{}]+)\}",
            lambda m: properties.get(m[1], m[0]),
            raw,
        )
        if updated == raw:
            break
        raw = updated
    return raw


def _maven_roots(
    project: Path, source: Path, configured: bool, result: Inspection
) -> tuple[list[str], bool]:
    path = project / "pom.xml"
    relative = path.relative_to(source).as_posix()
    try:
        chain, external_parent = _pom_chain(project, source)
        properties: dict[str, str] = {}
        for ancestor in reversed(chain):
            props_node = ancestor.find("properties")
            if props_node is not None:
                for item in props_node:
                    if isinstance(item.tag, str) and item.text is not None:
                        properties[item.tag] = item.text.strip()
        inherited_source_dir: str | None = None
        for ancestor in chain:
            node = ancestor.find("build/sourceDirectory")
            if node is not None:
                inherited_source_dir = node.text or ""
                break
        raw_roots = [inherited_source_dir if inherited_source_dir is not None else "src/main/java"]
        profiles = [
            node for ancestor in chain for node in ancestor.findall(".//profiles//sourceDirectory")
        ]
        if profiles and not configured:
            raise ValueError("Profile-dependent source roots require java.source-dirs")
        raw_roots.extend(node.text or "" for node in profiles)
        unknown = external_parent
        for ancestor in chain:
            plugins = [
                *ancestor.findall("build/plugins/plugin"),
                *ancestor.findall("profiles/profile/build/plugins/plugin"),
            ]
            for plugin in plugins:
                if (
                    plugin.findtext("artifactId") or ""
                ).strip() == "build-helper-maven-plugin" and any(
                    (goal.text or "").strip() == "add-source" for goal in plugin.findall(".//goal")
                ):
                    if not configured:
                        raise ValueError(
                            "Additional generated/custom source roots require java.source-dirs"
                        )
                    nodes = plugin.findall(".//configuration/sources/source")
                    unknown = unknown or not nodes
                    raw_roots.extend(node.text or "" for node in nodes)
        roots = []
        for raw in raw_roots:
            raw = _resolve_properties(raw.strip(), properties)
            if not raw and not configured:
                raise ValueError("Empty Maven sourceDirectory; configure java.source-dirs")
            unresolved = raw.replace("${project.basedir}", "").replace("${basedir}", "")
            if configured and (not raw or "${" in unresolved):
                unknown = True
                continue
            roots.append(_inside(source, project, raw))
        return list(dict.fromkeys(roots)), unknown
    except (ET.ParseError, ValueError) as exc:
        result.diagnostics.append(Diagnostic("JAVA_BUILD_CONFIGURATION", relative, str(exc)))
        return [], False


def _ant_match(path: str, pattern: str) -> bool:
    if "${" in pattern or any(char in pattern for char in "[]\\"):
        raise ValueError(f"Unsupported compiler source filter: {pattern}")
    pattern = pattern.lstrip("/")
    if pattern.endswith("/"):
        pattern += "**"
    expression = ""
    parts = pattern.split("/")
    for index, part in enumerate(parts):
        if part == "**":
            expression += ".*" if index == len(parts) - 1 else "(?:[^/]+/)*"
        else:
            expression += "".join(
                "[^/]*" if char == "*" else "[^/]" if char == "?" else re.escape(char)
                for char in part
            )
            if index != len(parts) - 1:
                expression += "/"
    return re.fullmatch(expression, path) is not None


def _extract_compiler_filters(
    configuration: ET.Element | None, pom_path: str
) -> tuple[list[str], list[str]] | None:
    if configuration is None:
        return None
    if (
        configuration.find("compilerIncludes") is not None
        or configuration.find("compilerExcludes") is not None
    ):
        raise ValueError(f"{pom_path}: unsupported compiler source filters")
    includes = [
        node.text.strip() for node in configuration.findall("includes/include") if node.text
    ]
    excludes = [
        node.text.strip() for node in configuration.findall("excludes/exclude") if node.text
    ]
    return includes, excludes


def _validate_maven_filters(plan: Plan) -> None:
    """Reject layouts that change declared compiler selection, not whole projects.

    Aggregates production compile executions per plugin so multi-release setups
    (e.g. a dedicated execution for module-info.java) remain valid while
    ensuring every moved file is compiled and keeps identical filter membership.
    """
    units = [unit for unit in plan.inspection.source_units if unit.build_system == "maven"]
    for record in plan.inspection.files:
        if (
            PurePosixPath(record.path).name != "pom.xml"
            or record.reason == "matched .gitignore rule"
        ):
            continue
        project = PurePosixPath(record.path).parent
        affected = [unit for unit in units if PurePosixPath(unit.project).is_relative_to(project)]
        if not affected:
            continue
        document = ET.fromstring(plan.contents[record.path])
        for element in document.iter():
            element.tag = element.tag.rsplit("}", 1)[-1]
        for plugin in document.findall(".//plugin"):
            if (plugin.findtext("artifactId") or "").strip() != "maven-compiler-plugin":
                continue
            plugin_filters = _extract_compiler_filters(plugin.find("configuration"), record.path)
            base_inc, base_exc = plugin_filters if plugin_filters is not None else ([], [])
            executions = plugin.findall("executions/execution")
            effective: list[tuple[list[str], list[str]]] = []
            has_default_compile = False
            for execution in executions:
                exec_id = (execution.findtext("id") or "").strip()
                goals = {(g.text or "").strip() for g in execution.findall("goals/goal")}
                if goals and "compile" not in goals:
                    continue
                if exec_id == "default-compile":
                    has_default_compile = True
                exec_filters = _extract_compiler_filters(
                    execution.find("configuration"), record.path
                )
                if exec_filters is not None:
                    inc = exec_filters[0] if exec_filters[0] else base_inc
                    exc = exec_filters[1] if exec_filters[1] else base_exc
                    effective.append((inc, exc))
                else:
                    effective.append((base_inc, base_exc))
            if not has_default_compile:
                effective.append((base_inc, base_exc))
            if not any(inc or exc for inc, exc in effective):
                continue

            def _make_predicate(inc: list[str], exc: list[str]):
                return lambda path: (
                    (not inc or any(_ant_match(path, value) for value in inc))
                    and not any(_ant_match(path, value) for value in exc)
                )

            predicates = [_make_predicate(inc, exc) for inc, exc in effective]
            for unit in affected:
                root = PurePosixPath(unit.root)
                for original, target in plan.mapping.items():
                    before = PurePosixPath(original)
                    if original == target or not before.is_relative_to(root):
                        continue
                    old = before.relative_to(root).as_posix()
                    new = PurePosixPath(target).relative_to(root).as_posix()
                    if not any(pred(old) for pred in predicates):
                        raise ValueError(
                            f"{record.path}: compiler source selection: cannot relocate excluded source {original}"
                        )
                    if any(pred(old) != pred(new) for pred in predicates):
                        raise ValueError(
                            f"{record.path}: relocation changes compiler source selection for {original}; path filters are not rewritten"
                        )


class JavaAdapter:
    name = "java"
    markers = frozenset(_BUILD_FILES | _SETTINGS)
    suffixes = frozenset({".java"})
    modes = frozenset({"random"})
    strategy = "preserve-java-packages"
    static_checks = (
        "java-source-bytes",
        "java-source-filenames",
        "source-unit-boundaries",
        "java-source-path-suffix",
    )

    def inspect(
        self,
        source: Path,
        *,
        include=None,
        exclude=None,
        contents: SnapshotContents | None = None,
        source_dirs: list[str] | None = None,
    ) -> Inspection:
        source = source.expanduser().resolve()
        if not source.is_dir():
            raise ShuffleError(f"Not a project directory: {source}")
        config_roots, preferred_system = _configuration(source)
        configured = source_dirs if source_dirs is not None else config_roots
        selection = (
            [(source / root).resolve() for root in configured] if configured is not None else None
        )

        def excluded_output(path: Path) -> bool:
            return _build_output(path) and (
                selection is None or any(root.is_relative_to(path.parent) for root in selection)
            )

        result = Inspection(source, language=self.name)
        paths, ignored = _walk_tree(source, result, exclude_directory=excluded_output)
        projects = _projects(source, paths, ignored, configured, preferred_system)
        active = {path for path in paths if path.relative_to(source).as_posix() not in ignored}
        if not result.ok:
            return result
        roots: dict[str, SourceUnit] = {}
        compiler_roots: dict[Path, tuple[list[str], bool]] = {}
        for project, system in sorted(projects.items()):
            discovered = []
            if system == "maven":
                discovered, unknown = _maven_roots(project, source, configured is not None, result)
                compiler_roots[project] = (discovered, unknown)
            else:
                discovered = [(project / "src/main/java").relative_to(source).as_posix()]
                for name in ("build.gradle", "build.gradle.kts"):
                    build = project / name
                    if build in active:
                        rel_build = build.relative_to(source).as_posix()
                        try:
                            raw_text = build.read_text(encoding="utf-8-sig")
                        except UnicodeError as exc:
                            result.diagnostics.append(
                                Diagnostic(
                                    "JAVA_BUILD_CONFIGURATION",
                                    rel_build,
                                    f"Gradle script is not valid UTF-8: {exc}",
                                )
                            )
                            continue
                        production_dsl = _strip_gradle_non_production(raw_text)
                        if configured is None and re.search(
                            r"\b(?:srcDir|srcDirs|setSrcDirs|setSource)\b", production_dsl
                        ):
                            result.diagnostics.append(
                                Diagnostic(
                                    "JAVA_BUILD_CONFIGURATION",
                                    rel_build,
                                    "Custom Gradle source collection requires java.source-dirs; "
                                    "dynamic DSL is not executed or rewritten.",
                                )
                            )
                        if re.search(
                            r"\b(?:include|exclude)\s*\(?\s*['\"][^'\"]*\.java", production_dsl
                        ):
                            result.diagnostics.append(
                                Diagnostic(
                                    "JAVA_BUILD_CONFIGURATION",
                                    rel_build,
                                    "Path-filtered Java inputs are not safely adaptable statically.",
                                )
                            )
            for root in discovered:
                if (source / root).is_dir() and configured is None:
                    roots[root] = SourceUnit(
                        root, project.relative_to(source).as_posix(), "main", system
                    )
        if configured is not None:
            roots = {}
            for raw in configured:
                try:
                    root = _inside(source, source, raw)
                    if not (source / root).is_dir():
                        raise ValueError(f"Configured source directory does not exist: {raw}")
                    ancestors = [
                        (base, system)
                        for base, system in projects.items()
                        if (source / root).is_relative_to(base)
                    ]
                    if not ancestors:
                        raise ValueError(
                            f"No Maven/Gradle build boundary for source directory: {raw}"
                        )
                    project, system = max(ancestors, key=lambda item: len(item[0].parts))
                    if system == "maven":
                        known, unknown = compiler_roots[project]
                        overlaps = any(
                            PurePosixPath(root).is_relative_to(PurePosixPath(boundary))
                            or PurePosixPath(boundary).is_relative_to(PurePosixPath(root))
                            for boundary in known
                        )
                        if root not in known and (not unknown or overlaps):
                            raise ValueError(
                                f"Configured source directory must match a Maven compiler root: {raw}; known roots: {known}"
                            )
                    if any(
                        part in {"test", "tests", "resources", "generated", "build", "target"}
                        for part in PurePosixPath(root).parts
                    ):
                        raise ValueError(
                            f"Test/resource/generated roots cannot be production inputs: {raw}"
                        )
                    roots[root] = SourceUnit(
                        root, project.relative_to(source).as_posix(), "production", system
                    )
                except ValueError as exc:
                    result.diagnostics.append(
                        Diagnostic("JAVA_SOURCE_ROOT", "reposhuffle.toml", str(exc))
                    )
        result.source_units = sorted(roots.values(), key=lambda unit: unit.root)
        for root in roots:
            if any(
                root != other and PurePosixPath(root).is_relative_to(PurePosixPath(other))
                for other in roots
            ):
                result.diagnostics.append(
                    Diagnostic("JAVA_SOURCE_ROOT", root, "Source roots must not overlap")
                )
        record_case_collisions(result, paths)
        for path in paths:
            relative = path.relative_to(source).as_posix()
            sha256, size = file_hash(path)
            if contents is not None:
                contents.defer(relative, path, sha256)
            owners = [
                root
                for root in roots
                if PurePosixPath(relative).is_relative_to(PurePosixPath(root))
            ]
            owner = max(owners, key=len) if owners else None
            role, reason = "preserved", "auxiliary or unselected language file"
            if path.suffix == ".java" and owner:
                role, reason = "source", "Java production source set"
                project_parts = PurePosixPath(relative).relative_to(roots[owner].project).parts
                if (
                    project_parts[0] in _AUXILIARY
                    or (
                        len(project_parts) > 1
                        and project_parts[0] == "src"
                        and project_parts[1]
                        in {
                            "test",
                            "testFixtures",
                            "integrationTest",
                            "componentTest",
                            "functionalTest",
                            "acceptanceTest",
                            "it",
                        }
                    )
                    or (
                        len(project_parts) > 2
                        and project_parts[0] == "src"
                        and project_parts[2] == "resources"
                    )
                ):
                    role, reason = "preserved", "test/resource/auxiliary source scope"
                if path.name in {"module-info.java", "package-info.java"}:
                    role, reason = "preserved", "Java module/package descriptor anchor"
                if include and not matches(relative, include):
                    role, reason = "preserved", "outside explicit include selection"
                if exclude and matches(relative, exclude):
                    role, reason = "preserved", "explicitly excluded from relocation"
            if relative in ignored:
                role, reason = "preserved", "matched .gitignore rule"
            result.files.append(
                FileRecord(relative, sha256, size, role=role, owner=owner, reason=reason)
            )
        anchors = source_anchors(result, projects)
        overlays = overlay_anchors(result, projects)
        result.files = [
            replace(
                record,
                role="preserved",
                reason=(
                    "Java literal filesystem source anchor"
                    if record.path in anchors
                    else "Java production source-set overlay anchor"
                ),
            )
            if record.path in anchors or record.path in overlays
            else record
            for record in result.files
        ]
        if not any(record.role == "source" for record in result.files):
            result.diagnostics.append(
                Diagnostic("NO_IMPLEMENTATION", ".", "No movable Java production sources found")
            )
        if result.source_units:
            result.diagnostics.append(
                Diagnostic(
                    "JAVA_BUILD_ASSUMPTIONS",
                    ".",
                    "Requires recursive source collection independent of package paths. "
                    "Custom plugins, IDE package-path checks, source JARs, annotation processing "
                    "and JPMS need build/runtime verification; no Java compilation was run.",
                    severity="warning",
                )
            )
        return result

    def explain(self, plan: Plan) -> dict:
        candidates = [record for record in plan.inspection.files if record.path.endswith(".java")]
        moved = sum(record.role == "source" for record in candidates)
        return {
            "validation": "static-only",
            "runtime": "not-run",
            "build": {
                "systems": sorted({unit.build_system for unit in plan.inspection.source_units}),
                "artifact_test": "not-run",
                "source_collection": "recursive-required",
            },
            "imports": {
                "logical_names": "unchanged",
                "package_declarations": "unchanged",
                "runtime_loader": "none",
            },
            "selection": {
                "java_files": len(candidates),
                "movable_files": moved,
                "movable_ratio": round(moved / len(candidates), 4) if candidates else 0,
                "preserved_by_reason": dict(
                    collections.Counter(
                        record.reason
                        for record in plan.inspection.files
                        if record.role == "preserved"
                    )
                ),
            },
            "risks": dict(
                collections.Counter(
                    d.rule for d in plan.inspection.diagnostics if d.severity == "warning"
                )
            ),
        }

    def render(self, plan: Plan, layout: NumberedLayout) -> None:
        plan.directories.extend(plan.inspection.directories)
        for unit in plan.inspection.source_units:
            records = [
                record
                for record in plan.inspection.files
                if record.role == "source" and record.owner == unit.root
            ]
            if not records:
                continue
            base = posixpath.commonpath(
                [str(PurePosixPath(record.path).parent) for record in records]
            )
            zone = str(PurePosixPath(base) / (storage_prefix(plan, base) + "_code"))
            names = {
                record.path: PurePosixPath(record.path).relative_to(unit.root).as_posix()
                for record in records
            }
            targets = layout.targets(zone, names)
            for record in records:
                suffix_depth = len(PurePosixPath(names[record.path]).parts)
                plan.allocation_directories[record.path] = str(
                    PurePosixPath(targets[record.path]).parents[suffix_depth - 1]
                )
            relocate(plan, targets, zone)
        adapt_maven_plugins(plan, _ant_match)

    def validate(self, plan: Plan, changed: set[str]) -> None:
        _validate_maven_filters(plan)
        hashes = dict(plan._content_hashes())
        for record in plan.inspection.files:
            if record.role != "source":
                continue
            target = plan.mapping[record.path]
            if PurePosixPath(target).name != PurePosixPath(record.path).name:
                raise ShuffleError(f"Java source filename changed: {record.path}")
            if not PurePosixPath(target).is_relative_to(PurePosixPath(record.owner)):
                raise ShuffleError(f"Java source crossed a build boundary: {record.path}")
            suffix = PurePosixPath(record.path).relative_to(record.owner).parts
            if PurePosixPath(target).parts[-len(suffix) :] != suffix:
                raise ShuffleError(f"Java source package-path suffix changed: {record.path}")
            if hashes[target] != record.sha256:
                raise ShuffleError(f"Java source bytes changed: {record.path}")
