pluginManagement {
    includeBuild("tooling/quality/nur-quality-plugin")
    repositories { gradlePluginPortal(); mavenCentral() }
}
rootProject.name = "git-quality-synthetic"
include(":contracts", ":ui", ":domain")
