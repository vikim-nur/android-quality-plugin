"""Install the real GitHub Packages plugin into a source-free synthetic consumer."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--gradle", default=os.environ.get("GRADLE_BINARY"))
    parser.add_argument("--expected-jar", type=Path)
    args = parser.parse_args()
    assert args.gradle and args.version.replace(".", "").replace("-", "").isalnum()
    actor, token = os.environ.get("GITHUB_ACTOR"), os.environ.get("GITHUB_TOKEN")
    assert actor and token, "Provide GitHub Packages read credentials via environment"
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    project = work / "consumer"
    shutil.copytree(Path(__file__).parent / "fixture", project)
    settings = """pluginManagement {
    repositories {
        maven {
            url = uri("https://maven.pkg.github.com/vikim-nur/android-quality-plugin")
            content { includeGroup("kg.nur.quality") }
            credentials {
                username = providers.environmentVariable("GITHUB_ACTOR").orNull
                password = providers.environmentVariable("GITHUB_TOKEN").orNull
            }
        }
        gradlePluginPortal()
        mavenCentral()
    }
}
rootProject.name = "downloaded-package-consumer"
include(":contracts", ":ui", ":domain")
"""
    (project / "settings.gradle.kts").write_text(settings)
    build = (project / "build.gradle.kts").read_text()
    (project / "build.gradle.kts").write_text(build.replace("@PLUGIN_VERSION@", args.version))
    env = dict(os.environ, GRADLE_USER_HOME=str(work / "gradle-home"))
    before = {str(p.relative_to(project)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in project.glob("*/src/**/*.kt")}
    secrets = [token, base64.b64encode((actor + ":" + token).encode()).decode()]
    result = {"passed": False, "version": args.version,
              "registry": "https://maven.pkg.github.com/vikim-nur/android-quality-plugin",
              "consumer_has_no_plugin_sources": True, "commands": []}
    evidence = work / "evidence"
    evidence.mkdir()

    def save():
        (evidence / "verification.json").write_text(json.dumps(result, indent=2) + "\n")

    for label, extra in [("online-install", []), ("offline-repeat", ["--offline"])]:
        command = [args.gradle, "-p", str(project), "--console=plain", "--max-workers=2",
                   "--no-daemon", "--no-configuration-cache", "qualityArchitecture", *extra]
        started = time.monotonic()
        process = subprocess.run(command, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, timeout=1500)
        safe = process.stdout
        for secret in secrets:
            safe = safe.replace(secret, "[REDACTED]")
        (evidence / (label + ".log")).write_text(safe)
        result["commands"].append({"label": label, "argv": command,
                                   "exit": process.returncode,
                                   "seconds": round(time.monotonic() - started, 2)})
        save()
        assert process.returncode == 0, "Package install failed; see redacted evidence"
        coverage = json.loads((project / "build/reports/quality/architecture-coverage.json").read_text())
        assert coverage["allModulesClaimed"] and not coverage["failures"]
        assert len([m for m in coverage["modules"] if m["status"] == "checked"]) == 3
        (evidence / (label + "-coverage.json")).write_text(json.dumps(coverage, indent=2) + "\n")
    jars = list((work / "gradle-home/caches/modules-2/files-2.1/kg.nur.quality/"
                 "nur-quality-plugin" / Path(args.version)).glob("*/*.jar"))
    assert len(jars) == 1
    downloaded_hash = hashlib.sha256(jars[0].read_bytes()).hexdigest()
    if args.expected_jar:
        assert downloaded_hash == hashlib.sha256(args.expected_jar.read_bytes()).hexdigest()
    assert all(hashlib.sha256((project / p).read_bytes()).hexdigest() == digest
               for p, digest in before.items())
    result.update(passed=True, downloaded_jar_sha256=downloaded_hash,
                  checked_modules=3, online_download_and_offline_reuse=True,
                  synthetic_sources_unchanged=True,
                  source_tree_or_includeBuild_used=False,
                  limits=["Synthetic JVM consumer, not Android Studio UI or whole Saima."])
    save()
    print("GITHUB_PACKAGE_INSTALL_PASSED")


if __name__ == "__main__":
    main()
