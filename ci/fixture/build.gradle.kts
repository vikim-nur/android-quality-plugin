plugins {
    kotlin("jvm") version "2.2.21" apply false
    id("kg.nur.quality") version "@PLUGIN_VERSION@"
}
allprojects { repositories { mavenCentral() } }
