"""Build and consume versioned Maven packages; all inputs are synthetic."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import zipfile
from ksp_regression import run_ksp
from format_scope import run_format_scope


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--gradle", default=os.environ.get("GRADLE_BINARY"))
    parser.add_argument("--gradle-home", default=os.environ.get("GRADLE_USER_HOME"))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    assert args.gradle, "Set GRADLE_BINARY or --gradle"
    source, work = args.source_root.resolve(), args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    evidence = work / "evidence"
    evidence.mkdir()
    env = dict(os.environ, GRADLE_USER_HOME=args.gradle_home or str(work / "gradle-home"))
    for name in ("GITHUB_TOKEN", "GITHUB_ACTOR", "GITHUB_REF_NAME"):
        env.pop(name, None)
    result = {"passed": False, "remote_publication": False, "synthetic_only": True,
              "commands": [], "offline": args.offline}
    start = time.monotonic()

    def save():
        (evidence / "verification.json").write_text(json.dumps(result, indent=2) + "\n")

    def execute(label, project, tasks, success=True, pattern=None, extra_env=None):
        argv = [args.gradle, "-p", str(project), "--console=plain", "--max-workers=2",
                "--no-daemon", "--no-configuration-cache"]
        if args.offline:
            argv.append("--offline")
        argv.extend(tasks)
        entry = {"label": label, "argv": argv, "expected_success": success}
        result["commands"].append(entry)
        save()
        remaining = 2160 - (time.monotonic() - start)
        assert remaining > 0, "Acceptance budget exhausted"
        begin = time.monotonic()
        with (evidence / (label + ".log")).open("w") as out:
            process = subprocess.run(argv, env=dict(env, **(extra_env or {})),
                                     stdout=out, stderr=subprocess.STDOUT, timeout=min(1200, remaining))
        entry.update(exit=process.returncode, seconds=round(time.monotonic() - begin, 2))
        save()
        assert (process.returncode == 0) == success, label + ": see evidence"
        text = (evidence / (label + ".log")).read_text()
        if pattern:
            assert re.search(pattern, text), label + ": missing expected output"
        print(label + ": passed", flush=True)
        return text

    def author(name):
        destination = work / name
        destination.mkdir()
        for part in ("nur-quality-plugin", "nur-detekt-rules", "nur-ktlint-rules", "config"):
            shutil.copytree(source / part, destination / part,
                            ignore=shutil.ignore_patterns("build", ".gradle", ".kotlin", ".git"))
        return destination

    a1 = author("author-v1")
    versions = a1 / "nur-quality-plugin/src/main/resources/quality/versions.properties"
    v1, = re.findall(r"(?m)^release=(.+)$", versions.read_text())
    v2 = v1 + "-acceptance2"
    result["version"] = v1
    execute("01-publish-v1", a1 / "nur-quality-plugin", ["publishAllPublicationsToDeliveryTestRepository"])
    repository = work / "maven"
    shutil.copytree(a1 / "nur-quality-plugin/build/delivery-maven", repository)

    def jar(version):
        prefix = repository / "kg/nur/quality"
        marker = prefix / "kg.nur.quality.gradle.plugin" / version / (
            "kg.nur.quality.gradle.plugin-" + version + ".pom")
        implementation = prefix / "nur-quality-plugin" / version / ("nur-quality-plugin-" + version + ".jar")
        assert marker.exists() and "nur-quality-plugin" in marker.read_text()
        with zipfile.ZipFile(implementation) as archive:
            names = archive.namelist()
            assert "META-INF/gradle-plugins/kg.nur.quality.properties" in names
            assert "release=" + version in archive.read("quality/versions.properties").decode()
            assert "quality/editorconfig" in names
            assert any("nur-style-rules-" in n for n in names)
            assert any("nur-architecture-rules-" in n for n in names)
        return sha(implementation)

    v1_hash = jar(v1)
    consumer = work / "consumer"
    shutil.copytree(Path(__file__).parent / "fixture", consumer)
    settings = """pluginManagement {
    repositories {
        maven { url = uri("%s") }
        gradlePluginPortal()
        mavenCentral()
    }
}
rootProject.name = "package-quality-synthetic"
include(":contracts", ":ui", ":domain")
""" % repository.as_uri()
    (consumer / "settings.gradle.kts").write_text(settings)
    build = """plugins {
    kotlin("jvm") version "2.2.21" apply false
    id("kg.nur.quality") version "%s"
}
allprojects { repositories { mavenCentral() } }
"""
    (consumer / "build.gradle.kts").write_text(build % v1)
    sources = {str(p.relative_to(consumer)): sha(p) for p in consumer.glob("*/src/**/*.kt")}

    def coverage(label):
        path = consumer / "build/reports/quality/architecture-coverage.json"
        data = json.loads(path.read_text())
        assert data["allModulesClaimed"] and not data["failures"]
        assert {m["project"] for m in data["modules"] if m["status"] == "checked"} == {
            ":contracts", ":ui", ":domain"}
        shutil.copyfile(path, evidence / (label + "-coverage.json"))

    execute("02-consume-v1", consumer, ["qualityDetektAll"])
    coverage("02-v1")
    managed = {str(p.relative_to(consumer)): sha(p) for p in (consumer / ".quality").rglob("*")
               if p.is_file() and p.suffix in (".jar", ".properties")}
    a2 = author("author-v2")
    versions2 = a2 / "nur-quality-plugin/src/main/resources/quality/versions.properties"
    versions2.write_text(versions2.read_text().replace("release=" + v1, "release=" + v2))
    # Probe update/rollback and formatter scope with known rules even if the
    # surveyed profile deliberately disables the rules used by these fixtures.
    is_personal = "-profile." in v1 or (source / "survey-release.json").exists()
    if is_personal:
        resources = versions2.parent
        (resources / "architecture.yml").write_text(
            "config:\n  validation: true\n  excludes: [TeamArchitecture]\n"
            "TeamArchitecture:\n  active: true\n  ScreenForbiddenParameterType:\n    active: true\n")
        (resources / "detekt.yml").write_text("config:\n  validation: true\n")
        (a2 / "config/profiles/nur-reference.editorconfig").write_text(
            "root = true\n[*.{kt,kts}]\nktlint_code_style = android_studio\n"
            "ktlint_standard_op-spacing = enabled\n")
    rule = a2 / "nur-detekt-rules/ArchitectureRules.kt"
    text = rule.read_text()
    message = "Keep navigation in the host; pass callbacks to Screen/Content."
    assert text.count(message) == 1
    rule.write_text(text.replace(message, "PACKAGE_V2_BYTECODE: " + message))
    execute("03-publish-v2", a2 / "nur-quality-plugin", ["publishAllPublicationsToDeliveryTestRepository"])
    shutil.copytree(a2 / "nur-quality-plugin/build/delivery-maven", repository, dirs_exist_ok=True)
    assert jar(v2) != v1_hash
    (consumer / "build.gradle.kts").write_text(build % v2)
    execute("04-update-v2", consumer, ["qualityArchitecture"])
    coverage("04-v2")
    assert any("PACKAGE_V2_BYTECODE" in p.read_text()
               for p in consumer.glob("**/build/reports/quality/*.xml"))
    (consumer / "build.gradle.kts").write_text(build % v1)
    execute("05-rollback-v1", consumer, ["qualityArchitecture"])
    coverage("05-v1")
    assert not any("PACKAGE_V2_BYTECODE" in p.read_text()
                   for p in consumer.glob("**/build/reports/quality/*.xml"))
    assert all(sha(consumer / name) == digest for name, digest in managed.items())
    assert jar(v1) == v1_hash
    assert all(sha(consumer / name) == digest for name, digest in sources.items())
    execute("06-reject-upload-without-token", a1 / "nur-quality-plugin",
            ["publishAllPublicationsToGitHubRepository"], False,
            "GitHub publication requires")
    execute("07-reject-upload-without-tag", a1 / "nur-quality-plugin",
            ["publishAllPublicationsToGitHubRepository"], False, "Release tag must exactly match",
            {"GITHUB_ACTOR": "synthetic", "GITHUB_TOKEN": "synthetic-not-a-credential"})
    result["format_scope"] = run_format_scope(work, evidence, repository, v2 if is_personal else v1, execute)
    result["ksp"] = run_ksp(work, evidence, repository, v1, execute)
    result.update(passed=True, version_update_rollback=True, marker_and_implementation=True,
                  no_source_plugin_in_consumer=True, new_bytecode_seen=True,
                  synthetic_source_hashes_preserved=True,
                  limitations=["Filesystem Maven test, not private GitHub authentication.",
                               "No Android Studio UI, application rollout or Parcelize fix."])
    save()
    print("PACKAGE_ACCEPTANCE_PASSED", flush=True)


if __name__ == "__main__":
    if ((Path(__file__).parent / "survey_promotion_check.py").is_file() and
            os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and
            os.environ.get("GITHUB_REF") in ("refs/heads/main", "refs/heads/tools/rule-survey")):
        # The existing read-only acceptance job also exercises the survey on manual branch runs.
        subprocess.run(["git", "fetch", "origin", "tag", "v0.8.0-pilot.5", "tag", "v0.8.0-pilot.6"], check=True)
        subprocess.run(["git", "branch", "survey-ci-base", "v0.8.0-pilot.6"], check=True)
        identity = {"GIT_AUTHOR_NAME": "Survey CI", "GIT_AUTHOR_EMAIL": "survey-ci@users.noreply.github.com"}
        for role in ("NAME", "EMAIL"):
            identity["GIT_COMMITTER_" + role] = identity["GIT_AUTHOR_" + role]
        for ref, version in [("v0.8.0-pilot.5", "0.8.0-pilot.5"), ("survey-ci-base", "0.8.0-pilot.6")]:
            subprocess.run(["python3", "ci/survey_profile.py", ref, version], env={**os.environ, **identity}, check=True)
        subprocess.run(["python3", "ci/survey_promotion_check.py"], env={**os.environ, **identity}, check=True)
    main()
