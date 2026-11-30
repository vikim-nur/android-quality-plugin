"""Package consumer formatting stays outside an unrelated included build."""
import hashlib
import json
import subprocess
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
    # A dirty-but-unchanged tracked file catches accidental whole-project fallback.
    def git(*args):
        return subprocess.check_output(["git", "-C", str(project), *args])
    git("init", "-q")
    dirty = "package fixture.app\n\nval answer=1\n"
    untouched = app.with_name("Untouched.kt")
    untouched.write_text(dirty)
    (project / ".gitignore").write_text(".gradle/\nbuild/\n.quality/\n.idea/\nIgnored.kt\n")
    git("add", ".")
    git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")
    execute("15-changed-empty", project, ["qualityFormatChanged"], True, "qualityFormatChanged SKIPPED")
    execute("15-check-empty", project, ["qualityFormatCheckChanged"], True, "qualityFormatCheckChanged SKIPPED")
    app.write_text(dirty.replace("1", "2"))
    git("add", str(app))
    staged_only = app.with_name("Staged.kt")
    staged_only.write_text(dirty)
    git("add", str(staged_only))
    index = git("ls-files", "--stage", "-z")
    app.write_text(dirty.replace("1", "3"))
    new = app.parent / "space here" / "New.kt"
    new.parent.mkdir()
    new.write_text(dirty)
    ignored = app.with_name("Ignored.kt")
    ignored.write_text(dirty)
    protected.write_text(protected.read_text() + "// changed\n")
    before = protected.read_bytes()
    watched = [app, staged_only, new, ignored, untouched, protected]
    contents = [f.read_bytes() for f in watched]
    log = execute("16-check-changed", project, ["qualityFormatCheckChanged"], False, "Formatting check failed")
    assert all(f.name + ":" in log for f in watched[:3])
    assert not any(f.name + ":" in log for f in watched[3:])
    assert contents == [f.read_bytes() for f in watched] and git("ls-files", "--stage", "-z") == index
    execute("16-changed-working-tree", project, ["qualityFormatChanged"])
    execute("17-check-after-format", project, ["qualityFormatCheckChanged"])
    assert app.read_text() == clean.replace("1", "3") and new.read_text() == clean and staged_only.read_text() == clean
    assert untouched.read_text() == ignored.read_text() == dirty and protected.read_bytes() == before
    assert git("ls-files", "--stage", "-z") == index
    new.write_text(dirty)
    execute("18-format-path", project, ["qualityFormat", "--path=src/main/kotlin/space here"])
    assert new.read_text() == clean and untouched.read_text() == ignored.read_text() == dirty
    assert protected.read_bytes() == before and git("ls-files", "--stage", "-z") == index
    result = {"passed": True, "unrelated_included_build_unchanged": True,
              "app_violation_detected_and_corrected": True}
    (evidence / "format-results.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
