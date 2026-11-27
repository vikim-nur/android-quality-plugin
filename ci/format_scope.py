"""Package consumer formatting stays outside an unrelated included build."""
import hashlib
import json
import xml.etree.ElementTree as ET


def run_format_scope(work, evidence, repository, version, execute):
    project = work / "format-scope"
    project.mkdir()
    (project / "settings.gradle.kts").write_text(
        'pluginManagement { repositories {\n'
        f' maven {{ url = uri("{repository.as_uri()}") }}\n'
        ' gradlePluginPortal(); mavenCentral() } }\n'
        'includeBuild("build-logic")\n'
        'rootProject.name = "package-format-scope"\n')
    (project / "build.gradle.kts").write_text(
        f'plugins {{ id("kg.nur.quality") version "{version}" }}\n'
        'repositories { mavenCentral() }\n')
    logic = project / "build-logic"
    logic.mkdir()
    (logic / "settings.gradle.kts").write_text('rootProject.name = "unrelated-build-logic"\n')
    (logic / "build.gradle.kts").write_text('plugins { base }\n')
    protected = logic / "src/main/kotlin/DirtyBuildLogic.kt"
    protected.parent.mkdir(parents=True)
    protected.write_text("package fixture.logic\n\n// TODO: excluded build logic\nval answer=1\n")
    digest = hashlib.sha256(protected.read_bytes()).hexdigest()
    app = project / "src/main/kotlin/App.kt"
    app.parent.mkdir(parents=True)
    clean = "package fixture.app\n\nval answer = 1\n"
    app.write_text(clean)
    execute("10-format-clean", project, ["qualityFormatCheck"])
    execute("11-syntax-clean", project, ["qualityDetekt"])
    report = project / "build/reports/quality/detekt.xml"
    assert not any(node.findall("error") for node in ET.parse(report).getroot())
    app.write_text("package fixture.app\n\nval answer=1\n")
    execute("12-format-dirty-detected", project, ["qualityFormatCheck"], False, "Formatting check failed")
    execute("13-format-fix", project, ["qualityFormat"])
    execute("14-format-recheck", project, ["qualityFormatCheck"])
    assert app.read_text() == clean
    assert hashlib.sha256(protected.read_bytes()).hexdigest() == digest
    result = {"passed": True, "unrelated_included_build_unchanged": True,
              "app_violation_detected_and_corrected": True}
    (evidence / "format-results.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
