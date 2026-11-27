# Android quality tools — Git source delivery

Source release: **0.7.0-pilot.2**. This repository is built locally by the
consumer's Gradle composite build. No private quality Maven repository, published
quality plugin marker, downloaded quality JAR or manually copied JAR is required.

The repository URL below is the coordinator's intended private destination.
Use it only after the coordinator has created/published the repository and
provided its verified release commit. This source snapshot itself does not
create a remote repository or tag.

## Initial connection

From the consumer repository, using its normal approved Git authentication:

```sh
git submodule add git@github.com:vikim-nur/android-quality-plugin.git quality-tools
git -C quality-tools fetch origin --tags
git -C quality-tools checkout --detach <verified-full-release-commit>
git add .gitmodules quality-tools
git commit -m "Pin shared quality tools"
```

`<verified-full-release-commit>` must be a concrete reviewed commit, not
`main`, `latest` or a tracking branch. A release tag is a convenient lookup;
the consumer commits the exact gitlink SHA. Do not configure `submodule.branch`
or use `git submodule update --remote`.

In `settings.gradle.kts`, inside the existing `pluginManagement` block:

```kotlin
pluginManagement {
    includeBuild("quality-tools/nur-quality-plugin")
    repositories {
        gradlePluginPortal()
        mavenCentral()
        // Keep google() here if the Android build already needs it.
    }
}
```

In the **root** `build.gradle.kts`, apply once:

```kotlin
plugins {
    id("kg.nur.quality")
}
```

Do not specify a quality plugin version or add a quality Maven repository.
Keep the application's existing Kotlin/Android plugins and repository policy.
Official external engines still resolve from Maven Central: the build supplying
the quality tasks must have `mavenCentral()` available, including the root
project. Under `FAIL_ON_PROJECT_REPOS`, configure this in the existing
`dependencyResolutionManagement.repositories` instead of adding project repos.

```sh
./gradlew qualityArchitecture
```

The consumer's **verified Gradle wrapper** runs both builds. The local acceptance
tested Gradle **9.6.1 / JDK21**. Other Gradle versions are not implied tested.
KGP **2.2.21**, ktlint **1.8.0**, Detekt **2.0.0-alpha.6** (native compiler
**2.4.10**) and Compose Rules **0.6.8** remain pinned in this source release.

## Clone, update and rollback

Fresh clone:

```sh
git clone --recurse-submodules <consumer-repository-url>
```

Existing checkout after switching a consumer commit:

```sh
git submodule update --init --recursive
```

Update explicitly, after reviewing the next release:

```sh
git -C quality-tools fetch origin --tags
git -C quality-tools checkout --detach <verified-new-release-commit>
git add quality-tools
git commit -m "Update shared quality tools"
./gradlew qualityArchitecture
```

Rollback uses the same operation with the previous full release commit, followed
by a new consumer commit recording the old gitlink. Do not reset application
history or overwrite shared tags.

## What happens to the JAR and configuration

Gradle builds the plugin, native architecture rules and ktlint rules from the
pinned submodule source. JARs are local build outputs under
`quality-tools/nur-quality-plugin/build/`; they are **not** tracked source or
downloaded quality artifacts. Gradle's ordinary input tracking rebuilds changed
code/resources after a gitlink update. Official engines remain separate pinned
external dependencies.

On application/configuration the plugin syncs its managed configuration:
`.editorconfig`, `.quality/{architecture.yml,detekt.yml,rules/,managed-files.properties}`,
`ktlint-plugins.properties` and `.idea/ktlint-plugin.xml`.
Existing unmanaged/local edits cause a conflict instead of silent overwrite.
Review and resolve conflicts explicitly; do not delete user settings blindly.
Rollback restores the active managed configuration and rule references;
previous versioned inactive JAR files can remain in `.quality/rules`.

No automatic Git fetch, branch following, app source formatting, lifecycle
`build`/`check` wiring, CI rollout or remote publication is performed.
Applying the plugin **does** synchronize the managed files listed above.

## Scope and known gaps

Architecture tasks/protocol/policy are inherited unchanged from frozen
`0.6.0-pilot.3`: root `qualityArchitecture`, module
`qualityArchitectureModule`, manual `qualityArchitectureManual`, and coverage
`build/reports/quality/architecture-coverage.json`.
Only Kotlin JVM main / one Android production debug compilation are claimed.
Unsupported/blocked modules remain gaps; successful full mandatory native health
is required for checked status. Configuration cache is not supported.

**Parcelize remains an analyzer compatibility gap.** This release does not
enable compiler plugins inside Detekt, suppress diagnostics or claim to fix it.
Git delivery also does not grant access to any private application dependency.

Root syntax analysis and formatting select application Kotlin files but exclude
tooling using **Gradle `includedBuilds.projectDir`**, not the spelling of
`quality-tools`. When an included build belongs to a distinct nested Git
checkout/submodule, its nearest `.git` boundary owns the entire tooling checkout:
plugin, rules, config and CI fixture siblings are all outside the application
scope. `.git` marker contents are not read, and no Git command is run by the
plugin. Renaming the submodule does not change this boundary.

An ordinary `build-logic` included build sharing the application's Git root
excludes only its own project directory: the application Git root and other
application `src` trees are **not** excluded. Included builds outside the
application tree do not change that tree's scope. The same exclusion applies to
formatter editorconfig inputs. Typed architecture module sources/producers and
mandatory health are unchanged.

Use an actual Git checkout/submodule, retaining its `.git` marker. Copying only
the plugin directory without its repository boundary is not equivalent to this
Git-delivery contract: without a distinct nested marker, only the model-selected
included build itself can be identified as tooling, not arbitrary siblings.

The Git acceptance regression uses throwaway consumer repositories only. It
checks both normal and renamed submodules, a same-Git-root `build-logic`,
dirty plugin/rule/config/CI Kotlin, an application formatting violation and
application-neighbor/root files. Check-only must find application violations;
explicit format must fix them while all tooling sources stay byte-for-byte
unchanged. `qualityDetekt` must use the same application-only boundary.

## Source layout

- `nur-quality-plugin/`: the included Gradle plugin build.
- `nur-detekt-rules/`: native typed rules and mandatory health listener.
- `nur-ktlint-rules/`: custom formatting rules packaged from source.
- `config/profiles/`: bundled reference formatting profile.

The **only active Detekt YAML profiles** are
`nur-quality-plugin/src/main/resources/quality/architecture.yml` (full typed
architecture) and `nur-quality-plugin/src/main/resources/quality/detekt.yml`
(syntax/Compose rules). These resources become the consumer's
`.quality/architecture.yml` and `.quality/detekt.yml`. There are no legacy
`profile.proposed.yml` / `profile-domain-ui.proposed.yml` alternatives in this
repository. The formatter's canonical source is
`config/profiles/nur-reference.editorconfig`, packaged as `quality/editorconfig`.

There is intentionally no `maven-publish`/`publishing` delivery configuration.
Release commits/tags and hosted CI are managed by the coordinator separately.
