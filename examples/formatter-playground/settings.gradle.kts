pluginManagement {
    // Exercise this checkout's rules before publication. This is a development fixture only.
    includeBuild("../../nur-quality-plugin")
    repositories { mavenCentral(); gradlePluginPortal() }
}
rootProject.name = "formatter-playground"
