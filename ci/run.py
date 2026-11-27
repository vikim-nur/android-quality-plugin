"""Git-only delivery acceptance. Only owned file-remotes; no plugin Maven publication."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import zipfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(root):
    return {p.relative_to(root).as_posix(): sha(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file()}


def jar_hash(path):
    with zipfile.ZipFile(path) as archive:
        entries = {n: sha(archive.read(n)) for n in sorted(archive.namelist()) if not n.endswith("/")}
    return {"archive": sha(path.read_bytes()), "content": sha(json.dumps(entries, sort_keys=True).encode()),
            "entries": entries}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--gradle", default=os.environ.get("GRADLE_BINARY"))
    parser.add_argument("--command-timeout-seconds", type=int, default=1800)
    parser.add_argument("--budget-seconds", type=int, default=2160)
    args = parser.parse_args()
    started = time.monotonic()
    assert 0 < args.command_timeout_seconds <= args.budget_seconds <= 2160
    assert args.gradle, "Set GRADLE_BINARY or --gradle"
    gradle = str(Path(args.gradle).resolve())
    source = args.source_root.resolve()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    evidence = work / "evidence"
    evidence.mkdir()
    env = dict(os.environ, GRADLE_USER_HOME=str(work / "gradle-home"))
    # Git subprocesses cannot use network protocols, global credentials/hooks or signing.
    git_env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0",
                   GIT_AUTHOR_NAME="Synthetic Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Synthetic Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
    git_env.pop("GIT_CONFIG_COUNT", None)
    receipt = {"passed": False, "commands": [], "git_commands": [], "plugin_publication": False,
               "git_push": False, "synthetic_only": True,
               "command_timeout_seconds": args.command_timeout_seconds, "budget_seconds": args.budget_seconds,
               "limitations": ["Local owned bare Git remotes, not private GitHub authentication.",
                               "Public Maven tool dependencies still required.",
                               "No Android/Studio/app rollout or human review."]}

    def git(label, directory, *arguments):
        command = ["git", "-c", "protocol.file.allow=always", "-c", f"core.hooksPath={os.devnull}",
                   "-c", "commit.gpgsign=false", "-c", "tag.gpgSign=false", *map(str, arguments)]
        result = subprocess.run(command, cwd=directory, env=git_env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, timeout=120)
        (evidence / f"git-{len(receipt['git_commands']):03d}-{label}.log").write_text(result.stdout)
        receipt["git_commands"].append({"label": label, "argv": command, "cwd": str(directory),
                                        "exit": result.returncode})
        assert result.returncode == 0, f"Git fixture failure: {label}: {result.stdout}"
        return result.stdout.strip()

    def execute(label, project, tasks, success=True, pattern=None):
        command = [gradle, "-p", str(project), "--console=plain", "--max-workers=2",
                   "--no-configuration-cache", *tasks]
        entry = {"label": label, "argv": command, "expected_success": success}
        receipt["commands"].append(entry)
        start = time.monotonic()
        remaining = args.budget_seconds - (start - started)
        assert remaining > 0, "Whole-run budget exhausted; acceptance is incomplete"
        timeout = min(args.command_timeout_seconds, remaining)
        entry["timeout_seconds"] = round(timeout, 3)
        try:
            with (evidence / f"{label}.log").open("w") as stream:
                process = subprocess.run(command, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            entry.update(exit="timeout", seconds=round(time.monotonic() - start, 3))
            raise
        log = (evidence / f"{label}.log").read_text()
        entry.update(exit=process.returncode, seconds=round(time.monotonic() - start, 3))
        assert (process.returncode == 0) == success, f"{label}: unexpected exit; see evidence"
        if pattern:
            assert re.search(pattern, log), f"{label}: missing postcondition: {pattern}"
        return log

    try:
        assert "Gradle 9.4.1" in execute("00-gradle-version", work, ["--version"])
        plugin = work / "plugin-author"
        plugin.mkdir()
        for name in ("nur-quality-plugin", "nur-detekt-rules", "nur-ktlint-rules", "config"):
            shutil.copytree(source / name, plugin / name,
                            ignore=shutil.ignore_patterns("build", ".gradle", ".kotlin", ".git"))
        for name in ("README.md", ".gitignore"):
            shutil.copyfile(source / name, plugin / name)
        receipt["source_manifest"] = files(plugin)
        assert len(receipt["source_manifest"]) == 28, "Use the frozen 28-file Git delivery"
        shutil.copytree(Path(__file__).parent, plugin / "ci",
                        ignore=shutil.ignore_patterns("__pycache__", "build", ".gradle", ".git"))
        receipt["ci_manifest"] = files(plugin / "ci")
        build_script = (plugin / "nur-quality-plugin/build.gradle.kts").read_text()
        assert "maven-publish" not in build_script and not re.search(r"\bpublishing\s*\{", build_script)
        versions_file = plugin / "nur-quality-plugin/src/main/resources/quality/versions.properties"
        original_versions = versions_file.read_text()
        v1, = re.findall(r"(?m)^release=(.+)$", original_versions)
        assert v1.startswith("0.7."), "Wait for the frozen Git-only source"
        v2 = v1 + "-git-ci-v2"
        receipt["source_release"] = v1
        git("init-plugin", plugin, "init", "--initial-branch=main")
        git("add-plugin-v1", plugin, "add", ".")
        git("commit-plugin-v1", plugin, "commit", "-m", "Synthetic plugin v1")
        commit_v1 = git("plugin-sha-v1", plugin, "rev-parse", "HEAD")
        git("tag-plugin-v1", plugin, "tag", "fixture-v1")
        rule = plugin / "nur-detekt-rules/ArchitectureRules.kt"
        text = rule.read_text()
        diagnostic = "Keep navigation in the host; pass callbacks to Screen/Content."
        assert text.count(diagnostic) == 1
        rule.write_text(text.replace(diagnostic, "GIT_V2_BYTECODE: " + diagnostic))
        versions_file.write_text(re.sub(r"(?m)^release=.*$", "release=" + v2, original_versions))
        git("add-plugin-v2", plugin, "add", ".")
        git("commit-plugin-v2", plugin, "commit", "-m", "Synthetic diagnostic-only plugin v2")
        commit_v2 = git("plugin-sha-v2", plugin, "rev-parse", "HEAD")
        git("tag-plugin-v2", plugin, "tag", "fixture-v2")
        plugin_bare = work / "plugin.git"
        git("bare-plugin", work, "clone", "--bare", plugin.as_uri(), plugin_bare)
        author = work / "consumer-author"
        shutil.copytree(Path(__file__).parent / "fixture", author)
        git("init-consumer", author, "init", "--initial-branch=main")
        git("add-submodule", author, "submodule", "add", plugin_bare.as_uri(), "tooling/quality")
        git("submodule-v1", author / "tooling/quality", "checkout", "--detach", "fixture-v1")
        git("add-consumer-v1", author, "add", ".")
        git("commit-consumer-v1", author, "commit", "-m", "Synthetic consumer pin v1")
        git("tag-consumer-v1", author, "tag", "consumer-v1")
        consumer_bare = work / "consumer.git"
        git("bare-consumer", work, "clone", "--bare", author.as_uri(), consumer_bare)
        consumer = work / "consumer"
        git("clean-recursive-clone", work, "clone", "--recurse-submodules", consumer_bare.as_uri(), consumer)
        module = consumer / "tooling/quality"
        assert git("clone-pin-v1", module, "rev-parse", "HEAD") == commit_v1
        root_template = (consumer / "build.gradle.kts").read_bytes()
        settings_template = (consumer / "settings.gradle.kts").read_bytes()
        fixture_before = {str(p.relative_to(consumer)): sha(p.read_bytes()) for p in consumer.glob("*/src/**/*.kt")}
        previous_nonces = set()

        def capture(label, healthy):
            path = consumer / "build/reports/quality/architecture-coverage.json"
            coverage = json.loads(path.read_text())
            shutil.copyfile(path, evidence / f"{label}-coverage.json")
            assert coverage["mode"] == "auto"
            if healthy:
                assert coverage["allModulesClaimed"] and not coverage["failures"]
                items = {item["project"]: item for item in coverage["modules"]}
                assert set(items) == {":", ":contracts", ":ui", ":domain"}
                assert items[":"]["status"] == "not_module"
                for name in (":contracts", ":ui", ":domain"):
                    item = items[name]
                    assert item["status"] == "checked" and item["compilation"] == "main"
                    report = Path(item["report"])
                    rows = [line.split("\t") for line in report.with_suffix(".health").read_text().splitlines()]
                    assert rows[0][:2] == ["NUR_HEALTH", "1"]
                    nonce = rows[0][2]
                    assert nonce == item["healthNonce"] and nonce not in previous_nonces
                    previous_nonces.add(nonce)
                    assert rows[1][0] == "PROVIDER"
                    assert set(rows[1][2].split(",")) == {"ScreenForbiddenParameterType", "LayerForbiddenDependency"}
                    inputs = [row for row in rows if row[0] == "FILE"]
                    actual = set()
                    for row in inputs:
                        filename = base64.urlsafe_b64decode(row[1] + "=" * (-len(row[1]) % 4)).decode()
                        assert filename not in actual
                        actual.add(filename)
                        assert sha(Path(filename).read_bytes()) == row[2] and row[3:5] == ["0", "0"]
                    expected = {str(p.resolve()) for p in (consumer / name[1:] / "src/main/kotlin").rglob("*.kt")}
                    assert actual == expected and len(inputs) == item["sources"]
                    assert rows[-1] == ["END", str(len(inputs))]
                    for channel in ("stdout", "stderr"):
                        assert f"NUR_HEALTH_{channel.upper()}\t{nonce}" in report.with_suffix(f".{channel}.log").read_text()
            else:
                assert coverage["allModulesClaimed"] is False
            found = []
            for index, report in enumerate(sorted(consumer.glob("**/build/reports/quality/architecture.xml"))):
                shutil.copyfile(report, evidence / f"{label}-{index}.xml")
                for node in ET.parse(report).getroot():
                    found.extend({"file": Path(node.attrib["name"]).name, **e.attrib} for e in node.findall("error"))
            for index, path in enumerate(sorted(consumer.glob("**/build/reports/quality/*"))):
                if path.is_file() and path.suffix in (".health", ".log"):
                    shutil.copyfile(path, evidence / f"{label}-channel-{index}{path.suffix}")
            return coverage, found

        def clear_reports():
            for directory in consumer.glob("**/build/reports/quality"):
                for path in directory.iterdir():
                    if path.is_file() and path.suffix in (".xml", ".json", ".health", ".log"):
                        path.unlink()

        def inspect(label, version, commit, marker):
            assert git(label + "-pin", module, "rev-parse", "HEAD") == commit
            assert (consumer / "build.gradle.kts").read_bytes() == root_template
            assert (consumer / "settings.gradle.kts").read_bytes() == settings_template
            clear_reports()
            log = execute(label, consumer, ["qualityArchitecture", "--info"], pattern=r"Architecture HEALTHY")
            assert "--jvm-target 11" in log
            coverage, found = capture(label, True)
            screens = [e for e in found if e["source"].endswith(".ScreenForbiddenParameterType")]
            assert len(screens) == 4
            assert sum(e["source"].endswith(".LayerForbiddenDependency") for e in found) == 1
            assert {e["file"] for e in found} == {"BadScreens.kt", "BadBoundary.kt"}
            assert all(("GIT_V2_BYTECODE" in e["message"]) == marker for e in screens)
            jar = consumer / f".quality/rules/nur-architecture-rules-{version}.jar"
            style = consumer / f".quality/rules/nur-style-rules-{version}.jar"
            built_plugin = module / f"nur-quality-plugin/build/libs/nur-quality-plugin-{version}.jar"
            with zipfile.ZipFile(built_plugin) as archive:
                assert archive.read("quality/" + jar.name) == jar.read_bytes()
                assert archive.read("quality/" + style.name) == style.read_bytes()
                packaged_versions = archive.read("quality/versions.properties").decode()
                assert re.search(r"(?m)^release=" + re.escape(version) + r"$", packaged_versions)
            with zipfile.ZipFile(jar) as archive:
                assert sorted(n for n in archive.namelist() if n.startswith("META-INF/services/") and not n.endswith("/")) == [
                    "META-INF/services/dev.detekt.api.FileProcessListener", "META-INF/services/dev.detekt.api.RuleSetProvider"]
            with zipfile.ZipFile(style) as archive:
                assert archive.read("META-INF/services/com.pinterest.ktlint.cli.ruleset.core.api.RuleSetProviderV3").strip()
            pins = {name: sha((consumer / name).read_bytes()) for name in (
                ".quality/architecture.yml", ".quality/detekt.yml", ".editorconfig",
                "ktlint-plugins.properties", ".idea/ktlint-plugin.xml", ".quality/managed-files.properties")}
            result = {"commit": commit, "release": version, "coverage": coverage, "findings": found,
                      "jar": jar_hash(jar), "config_pins": pins, "style_jar": jar_hash(style)}
            receipt[label] = result
            return found, result["jar"], pins

        f1, h1, p1 = inspect("01-git-v1", v1, commit_v1, False)
        binary = consumer / "contracts/build/classes/kotlin/main"
        classes = list(binary.rglob("*.class"))
        assert classes and all(int.from_bytes(p.read_bytes()[6:8], "big") == 55 for p in classes)
        receipt["producer_binary"] = files(binary)

        def update_pin(label, commit):
            git(label + "-gitlink", consumer, "update-index", "--cacheinfo", f"160000,{commit},tooling/quality")
            git(label + "-commit", consumer, "commit", "-m", "Synthetic consumer " + label)
            changed = git(label + "-changed", consumer, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD")
            assert changed == "tooling/quality", changed
            git(label + "-tag", consumer, "tag", label)
            git(label + "-submodule-update", consumer, "submodule", "update", "--init", "--recursive")
            assert git(label + "-module-pin", module, "rev-parse", "HEAD") == commit
            # New bare snapshot and recursive clone prove the gitlink survives a fresh checkout.
            bare = work / (label + ".git")
            git(label + "-bare", work, "clone", "--bare", consumer.as_uri(), bare)
            clone = work / (label + "-clone")
            git(label + "-fresh-clone", work, "clone", "--recurse-submodules", bare.as_uri(), clone)
            assert git(label + "-fresh-pin", clone / "tooling/quality", "rev-parse", "HEAD") == commit

        update_pin("consumer-v2", commit_v2)
        f2, h2, p2 = inspect("02-git-v2", v2, commit_v2, True)
        assert h1["archive"] != h2["archive"] and h1["content"] != h2["content"]
        changed = [name for name in h1["entries"] if h1["entries"][name] != h2["entries"].get(name)]
        assert len(changed) == 1 and changed[0].endswith("ScreenForbiddenParameterType.class")
        for name in (".quality/architecture.yml", ".quality/detekt.yml", ".editorconfig", "ktlint-plugins.properties"):
            assert p1[name] == p2[name]
        update_pin("consumer-rollback-v1", commit_v1)
        fr, hr, pr = inspect("03-git-rollback", v1, commit_v1, False)
        assert (fr, hr, pr) == (f1, h1, p1)
        assert receipt["01-git-v1"]["style_jar"] == receipt["03-git-rollback"]["style_jar"]
        assert receipt["01-git-v1"]["style_jar"]["content"] == receipt["02-git-v2"]["style_jar"]["content"]
        lifecycle = execute("04-no-lifecycle", consumer, ["build", "--dry-run"])
        assert not any(name in lifecycle for name in ("qualityArchitectureModule", "qualityArchitectureCoverage"))
        broken = consumer / "ui/src/main/kotlin/Unresolved.kt"
        sentinel = '@file:Suppress("ALL")\npackage fixture.ui\nval broken: missing.Unknown = error("sentinel")\n'
        (consumer / "build.gradle.kts").write_bytes(root_template + (
            '\nproject(":ui") { plugins.withId("org.jetbrains.kotlin.jvm") { tasks.named("compileKotlin") { doLast { '
            'project.file("src/main/kotlin/Unresolved.kt").writeText(' + json.dumps(sentinel) + ') } } } }\n').encode())
        clear_reports()
        execute("05-unresolved-health", consumer, ["qualityArchitecture", "--rerun-tasks"], False,
                r"Architecture NOT TRUSTED.*compiler|Architecture NOT TRUSTED.*error")
        capture("05-unresolved-health", False)
        assert broken.is_file()
        receipt["unresolved_sha256"] = sha(broken.read_bytes())
        after = {str(p.relative_to(consumer)): sha(p.read_bytes())
                 for p in consumer.glob("*/src/**/*.kt") if p != broken}
        assert after == fixture_before
        broken.unlink()
        (consumer / "build.gradle.kts").write_bytes(root_template)
        from format_scope import run_format_scope
        receipt["formatter_scope"] = run_format_scope(
            work, evidence, plugin_bare, commit_v1, git, execute)
        from ksp_regression import run_ksp
        receipt["ksp"] = run_ksp(work, evidence, module, execute)
        assert all(sha((source / name).read_bytes()) == digest
                   for name, digest in receipt["source_manifest"].items())
        receipt.update(passed=True, plugin_commits=[commit_v1, commit_v2],
                       releases=[v1, v2], changed_class=changed, gitlink_only_updates=True,
                       recursive_clones_verified=True, rollback_byte_exact=True)
    except Exception as error:
        receipt["passed"] = False
        receipt["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        receipt["total_seconds"] = round(time.monotonic() - started, 3)
        (evidence / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("PASS: Git includeBuild/submodule update/rollback, exact bytecode/pins and KSP health")


if __name__ == "__main__":
    main()
