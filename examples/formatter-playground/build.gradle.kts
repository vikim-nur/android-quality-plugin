plugins {
    id("kg.nur.quality")
    kotlin("jvm") version "2.2.21"
}
repositories { mavenCentral() }
dependencies { implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.10.2") }
kotlin { jvmToolchain(21) }
