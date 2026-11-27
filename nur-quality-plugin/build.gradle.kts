import java.util.Properties
import java.net.URI
import java.net.HttpURLConnection
import java.util.Base64

plugins {
    kotlin("jvm") version "2.2.21"
    `java-gradle-plugin`
    `maven-publish`
}

val qualityVersions = Properties().apply {
    file("src/main/resources/quality/versions.properties").inputStream().use { load(it) }
}
group = "kg.nur.quality"
version = qualityVersions.getProperty("release")
repositories { mavenCentral() }
kotlin { jvmToolchain(21) }
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
kotlin.compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)

// The plugin and the rules share one source repository; do not maintain a copied JAR.
val nurRules by sourceSets.creating {
    resources.srcDir("../nur-ktlint-rules/src/main/resources")
}
kotlin.sourceSets.named("nurRules") {
    kotlin.srcDir("../nur-ktlint-rules/src/main/kotlin")
}
dependencies {
    add(nurRules.compileOnlyConfigurationName,
        "com.pinterest.ktlint:ktlint-cli:${qualityVersions.getProperty("ktlint")}:all") {
        isTransitive = false
    }
}
val nurRulesJar by tasks.registering(Jar::class) {
    archiveFileName.set("nur-style-rules-${qualityVersions.getProperty("release")}.jar")
    destinationDirectory.set(layout.buildDirectory.dir("rules"))
    from(nurRules.output)
}
// K2 Analysis API uses the runtime's native 2.4.10 compiler, NOT KGP 2.2.21.
// Wrapper plugin and ktlint remain compiled with KGP 2.2.21.
val typedCompiler by configurations.creating {
    isVisible = false
    isTransitive = false
}
dependencies {
    add(typedCompiler.name, "dev.detekt:detekt-cli:${qualityVersions.getProperty("detekt")}:all")
}
val typedSources = fileTree("../nur-detekt-rules") { include("**/*.kt") }
val typedClasses = layout.buildDirectory.dir("nativeArchitectureClasses")
val compileArchitectureRules by tasks.registering(JavaExec::class) {
    classpath = typedCompiler
    mainClass.set("org.jetbrains.kotlin.cli.jvm.K2JVMCompiler")
    javaLauncher.set(javaToolchains.launcherFor { languageVersion.set(JavaLanguageVersion.of(21)) })
    inputs.files(typedSources)
    inputs.files(typedCompiler)
    outputs.dir(typedClasses)
    doFirst {
        delete(typedClasses)
        setArgs(listOf("-no-stdlib", "-no-reflect", "-classpath", typedCompiler.asPath,
            "-jvm-target", "17", "-d", typedClasses.get().asFile.absolutePath) +
            typedSources.files.sortedBy { it.path }.map { it.absolutePath })
    }
}
val architectureRulesJar by tasks.registering(Jar::class) {
    archiveFileName.set("nur-architecture-rules-${qualityVersions.getProperty("release")}.jar")
    destinationDirectory.set(layout.buildDirectory.dir("rules"))
    dependsOn(compileArchitectureRules)
    from(typedClasses)
    from("../nur-detekt-rules") { include("META-INF/**") }
}
// Package the candidate profile directly from the shared config source.
sourceSets.named("main") { resources.exclude("quality/editorconfig") }
tasks.processResources {
    from(nurRulesJar) { into("quality") }
    from(architectureRulesJar) { into("quality") }
    from("../config/profiles/nur-reference.editorconfig") {
        into("quality")
        rename { "editorconfig" }
    }
}
gradlePlugin {
    plugins {
        create("nurQuality") {
            id = "kg.nur.quality"
            implementationClass = "kg.nur.quality.NurQualityPlugin"
        }
    }
}

java { withSourcesJar() }
publishing {
    publications.withType<MavenPublication>().configureEach {
        pom {
            name.set("Nur Android Quality")
            description.set("Pinned Kotlin formatting and architecture checks with bundled rules and configuration.")
            url.set("https://github.com/vikim-nur/android-quality-plugin")
            scm { url.set("https://github.com/vikim-nur/android-quality-plugin") }
        }
    }
    repositories {
        maven {
            name = "deliveryTest"
            url = layout.buildDirectory.dir("delivery-maven").get().asFile.toURI()
        }
        maven {
            name = "gitHub"
            url = uri("https://maven.pkg.github.com/vikim-nur/android-quality-plugin")
            credentials {
                username = providers.environmentVariable("GITHUB_ACTOR").orElse("").get()
                password = providers.environmentVariable("GITHUB_TOKEN").orElse("").get()
            }
        }
    }
}
tasks.withType<org.gradle.api.publish.maven.tasks.PublishToMavenRepository>().configureEach {
    doFirst {
        if (repository.name == "gitHub") {
            val actor = providers.environmentVariable("GITHUB_ACTOR").orNull
            val token = providers.environmentVariable("GITHUB_TOKEN").orNull
            require(!actor.isNullOrBlank() && !token.isNullOrBlank()) {
                "GitHub publication requires GITHUB_ACTOR and GITHUB_TOKEN from the release workflow."
            }
            require(providers.environmentVariable("GITHUB_REF_NAME").orNull == "v${project.version}") {
                "Release tag must exactly match v${project.version}; existing versions must not be reused."
            }
            val p = publication
            val pomPath = p.groupId.replace('.', '/') + "/" + p.artifactId + "/" +
                p.version + "/" + p.artifactId + "-" + p.version + ".pom"
            val probe = URI(repository.url.toString().trimEnd('/') + "/" + pomPath)
                .toURL().openConnection() as HttpURLConnection
            probe.instanceFollowRedirects = false
            probe.requestMethod = "HEAD"
            probe.connectTimeout = 30_000
            probe.readTimeout = 30_000
            val auth = Base64.getEncoder().encodeToString("$actor:$token".toByteArray())
            probe.setRequestProperty("Authorization", "Basic $auth")
            try {
                require(probe.responseCode == 404) {
                    "Publication refused: version exists or registry access is unverified."
                }
            } finally {
                probe.disconnect()
            }
        }
    }
}

tasks.withType<org.gradle.api.tasks.bundling.AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
