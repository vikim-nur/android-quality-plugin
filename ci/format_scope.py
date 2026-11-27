"""Formatter scope regression: moved submodule and same-Git-root composite build."""
import hashlib
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def run_format_scope(work, evidence, plugin_bare, plugin_commit, git, execute):
    return {name: _scope(work, evidence, plugin_bare, plugin_commit, git, execute, name, location)
            for name, location in (("default", "quality-tools"), ("moved", "vendor/relocated-quality-kit"))}


def _scope(work, evidence, plugin_bare, plugin_commit, git, execute, name, location):
    project = work / ("format-scope-" + name)
    project.mkdir()
    git("format-" + name + "-init", project, "init", "--initial-branch=main")
    vendor = project / location
    git("format-" + name + "-submodule", project, "submodule", "add", plugin_bare.as_uri(), location)
    git("format-" + name + "-pin", vendor, "checkout", "--detach", plugin_commit)
    (project / "settings.gradle.kts").write_text(
        'pluginManagement {\n'
        f' includeBuild("{location}/nur-quality-plugin")\n'
        ' includeBuild("build-logic")\n'
        ' repositories { gradlePluginPortal(); mavenCentral() }\n'
        '}\nrootProject.name = "formatter-scope-fixture"\ninclude(":app")\n')
    (project / "build.gradle.kts").write_text(
        'plugins {\n kotlin("jvm") version "2.2.21" apply false\n id("kg.nur.quality")\n}\n'
        'allprojects { repositories { mavenCentral() } }\n'
        'listOf("qualityFormatCheck", "qualityFormat", "qualityDetekt").forEach { taskName ->\n'
        ' tasks.named(taskName).configure {\n'
        '  doFirst {\n'
        '   val snapshot = mapOf(\n'
        '    "kotlin" to inputs.files.files.filter { it.extension == "kt" }.map { it.canonicalPath }.sorted(),\n'
        '    "editorconfig" to inputs.files.files.filter { it.name == ".editorconfig" }.map { it.canonicalPath }.sorted())\n'
        '   project.file("scope-" + taskName + ".json").writeText(groovy.json.JsonOutput.toJson(snapshot))\n'
        '  }\n }\n}\n')
    app_dir = project / "app"
    app_dir.mkdir()
    (app_dir / "build.gradle.kts").write_text(
        'plugins { kotlin("jvm") }\n'
        'java { sourceCompatibility = JavaVersion.VERSION_11; targetCompatibility = JavaVersion.VERSION_11 }\n'
        'kotlin { jvmToolchain(21); compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_11) }\n')
    logic = project / "build-logic"
    logic.mkdir()
    (logic / "settings.gradle.kts").write_text('rootProject.name = "same-git-root-build-logic"\n')
    (logic / "build.gradle.kts").write_text('plugins { base }\n')
    apps = {
        app_dir / "src/main/kotlin/App.kt": ("appAnswer", "fixture.app"),
        project / "app-neighbor/src/main/kotlin/Neighbor.kt": ("neighborAnswer", "fixture.neighbor"),
        project / "Root.kt": ("rootAnswer", "fixture.root"),
    }
    clean, dirty = {}, {}
    for path, (symbol, package) in apps.items():
        clean[path] = f"package {package}\n\nval {symbol} = 1\n".encode()
        dirty[path] = f"package {package}\n\nval {symbol}=1\n".encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(clean[path])
    sentinels = {
        vendor / "nur-quality-plugin/src/main/kotlin/fixture/DirtyPlugin.kt": "pluginAnswer",
        vendor / "nur-ktlint-rules/src/main/kotlin/fixture/DirtyKtlint.kt": "ktlintAnswer",
        vendor / "nur-detekt-rules/src/fixture/DirtyNative.kt": "nativeAnswer",
        vendor / "config/src/DirtyConfig.kt": "configAnswer",
        vendor / "ci/fixtures/src/DirtyCI.kt": "ciAnswer",
        logic / "src/main/kotlin/DirtyBuildLogic.kt": "buildLogicAnswer",
    }
    for path, symbol in sentinels.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"package fixture.scope\n\n// TODO: tooling must stay outside app checks\nval {symbol}=1\n")
    (vendor / ".editorconfig").write_text("root = true\n\n[*]\nindent_size = 7\n")
    assert (vendor / ".git").is_file() and not (logic / ".git").exists()

    def snapshot(root):
        # Never read .git marker contents, caches, outputs or Git object databases.
        return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*")
                if p.is_file() and not any(part in (".git", "build", ".gradle", ".kotlin")
                                          for part in p.relative_to(root).parts)}

    protected = {**snapshot(vendor), **snapshot(logic)}

    def assert_protected():
        assert protected == {**snapshot(vendor), **snapshot(logic)}

    def inputs(task):
        path = project / ("scope-" + task + ".json")
        data = json.loads(path.read_text())
        assert set(data["kotlin"]) == {str(p.resolve()) for p in apps}
        assert not any(str(vendor) in p or str(logic) in p for p in data["editorconfig"])
        (evidence / f"format-{name}-{task}-inputs.json").write_text(json.dumps(data, indent=2) + "\n")
        return data

    prefix = "10-format-" + name
    execute(prefix + "-clean-app", project, ["qualityFormatCheck"])
    assert all(p.read_bytes() == clean[p] for p in apps)
    inputs("qualityFormatCheck")
    syntax_log = execute(prefix + "-syntax", project, ["qualityDetekt", "--info"])
    inputs("qualityDetekt")
    report = project / "build/reports/quality/detekt.xml"
    assert not any(node.findall("error") for node in ET.parse(report).getroot())
    actual, = re.findall(r" --input (.*?) --config ", syntax_log)
    assert set(actual.split(os.pathsep)) == {str(p.resolve()) for p in apps}
    (evidence / f"format-{name}-syntax.xml").write_bytes(report.read_bytes())
    assert_protected()
    for path in apps:
        path.write_bytes(dirty[path])
    execute(prefix + "-app-violation", project, ["qualityFormatCheck"], False,
            r"Formatting check failed")
    assert all(p.read_bytes() == dirty[p] for p in apps)
    inputs("qualityFormatCheck")
    assert_protected()
    execute(prefix + "-owned-app-only", project, ["qualityFormat"])
    assert all(p.read_bytes() == clean[p] for p in apps)
    inputs("qualityFormat")
    assert_protected()
    execute(prefix + "-recheck", project, ["qualityFormatCheck"])
    assert_protected()
    result = {
        "passed": True,
        "submodule_location": location,
        "same_git_root_included_build": "build-logic",
        "dirty_vendor_not_checked_or_formatted": True,
        "dirty_same_root_composite_not_checked_or_formatted": True,
        "app_violation_detected_check_only": True,
        "only_owned_app_input_formatted": True,
        "protected_source_files": len(protected),
        "app_inputs": sorted(str(p.relative_to(project)) for p in apps),
        "syntax_actual_input_exact": True,
        "source_and_editorconfig_inputs_exclude_tooling": True,
        "whole_vendor_and_composite_source_hashes": protected,
    }
    (evidence / f"formatter-scope-{name}.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
