package kg.nur.quality

import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.tasks.JavaExec
import org.gradle.api.GradleException
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.provider.Property
import org.gradle.api.provider.MapProperty
import java.io.File

interface QualityPathOption {
    @get:org.gradle.api.tasks.Internal
    var selectPath: (String) -> Unit

    @org.gradle.api.tasks.options.Option(option = "path", description = "Kotlin file or folder relative to the root project")
    fun selectQualityPath(value: String) = selectPath(value)
}

abstract class QualityPathExec : JavaExec(), QualityPathOption { override lateinit var selectPath: (String) -> Unit }
abstract class QualityPathTask : org.gradle.api.DefaultTask(), QualityPathOption { override lateinit var selectPath: (String) -> Unit }

open class NurQualityExtension(project: Project) {
    /** Supply ONE module/variant's complete source set and compile classpath. */
    val architectureClasspath: ConfigurableFileCollection = project.objects.fileCollection()
    val architectureSources: ConfigurableFileCollection = project.objects.fileCollection()
    val architectureJvmTarget: Property<String> = project.objects.property(String::class.java).convention("17")
    /** Only needed for an ambiguous flavored Android project, keyed by full project path. */
    val architectureVariants: MapProperty<String, String> = project.objects.mapProperty(String::class.java, String::class.java).convention(emptyMap())
}

/** Root-only prototype: isolated CLI processes avoid mixing the engines' Kotlin runtimes. */
class NurQualityPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        require(project == project.rootProject) { "Apply kg.nur.quality only to the root project" }
        val root = project.projectDir
        ManagedQualityFiles.sync(root.toPath())
        val versions = ManagedQualityFiles.versions()
        val extension = project.extensions.create("nurQuality", NurQualityExtension::class.java, project)
        val ktlint = project.configurations.create("nurKtlint") { it.isVisible = false }
        val detekt = project.configurations.create("nurDetekt") { it.isVisible = false }
        val compose = project.configurations.create("nurComposeRules") { it.isVisible = false; it.isTransitive = false }
        project.dependencies.add(ktlint.name, "com.pinterest.ktlint:ktlint-cli:${versions.getProperty("ktlint")}:all")
        project.dependencies.add(detekt.name, "dev.detekt:detekt-cli:${versions.getProperty("detekt")}:all")
        for (artifact in listOf("detekt", "common-detekt")) {
            project.dependencies.add(compose.name, "io.nlopez.compose.rules:$artifact:${versions.getProperty("composeRules")}")
        }
        ktlint.isTransitive = false
        detekt.isTransitive = false
        val toolingScope = RootToolingScope(project)
        val sources = project.fileTree(root) {
            it.include("**/src/**/*.kt", "*.kt")
            it.exclude("**/build/**", "**/.gradle/**", "**/.quality/**", "**/.git/**")
            it.exclude { element -> toolingScope.excludes(element.file) }
        }
        val rules = File(root, ".quality/rules/nur-style-rules-${versions.getProperty("release")}.jar")
        val architectureRules = File(root, ".quality/rules/nur-architecture-rules-${versions.getProperty("release")}.jar")
        val reportDir = project.layout.buildDirectory.dir("reports/quality")
        project.tasks.register("qualitySync") {
            it.group = "quality"
            it.description = "Restore managed IDE and quality configuration; also performed on plugin application."
            it.doLast { ManagedQualityFiles.sync(root.toPath()) }
        }
        val sharedPath = project.objects.property(String::class.java)
        fun setPath(value: String) {
            if (sharedPath.isPresent && sharedPath.get() != value) throw GradleException("Use one --path per Gradle invocation.")
            sharedPath.set(value)
        }
        fun pathSources(): List<File> {
            val value = sharedPath.orNull
            if (value.isNullOrBlank()) throw GradleException("Specify --path=<file or folder> relative to the project root.")
            val base = root.canonicalFile.toPath()
            val target = base.resolve(value).normalize()
            if (!target.startsWith(base) || target == base || target.toFile().canonicalFile.toPath() != target || !target.toFile().exists())
                throw GradleException("path must be an existing file or subfolder inside the project (no symbolic links).")
            return sources.files.filter {
                val path = base.resolve(it.relativeTo(root).path).normalize()
                path.startsWith(target) && path == it.canonicalFile.toPath()
            }.sortedBy { it.path }.also { files ->
                if (files.isEmpty()) throw GradleException("No eligible Kotlin sources at path: $value")
                if (files.any { f -> f.relativeTo(root).invariantSeparatorsPath.any { it in "*?[]{}\\\\" } })
                    throw GradleException("Selected filenames contain unsupported ktlint glob characters.")
            }
        }
        fun formatter(name: String, format: Boolean, changed: Boolean = false) = project.tasks.register(name, if (changed) JavaExec::class.java else QualityPathExec::class.java) { task ->
            if (task is QualityPathOption) task.selectPath = ::setPath
            task.group = "quality"
            task.description = if (format) "Apply the shared ktlint formatter." else "Check formatting without changing sources."
            if (changed) task.description = if (format) "Format only Git-changed Kotlin working files; never stage changes."
                else "Check formatting of Git-changed Kotlin working files without editing them."
            val selected by lazy {
                when {
                    changed -> changedKotlinFiles(root, toolingScope)
                    sharedPath.isPresent -> pathSources()
                    else -> sources.files.sortedBy { it.path }
                }
            }
            task.classpath = ktlint
            task.mainClass.set("com.pinterest.ktlint.Main")
            task.workingDir(root)
            task.maxHeapSize = "512m"
            task.isIgnoreExitValue = true
            if (!changed) task.inputs.files(project.provider { selected }).withPropertyName("sources")
            task.inputs.files(project.fileTree(root) {
                it.include("**/.editorconfig")
                it.exclude("**/build/**", "**/.gradle/**", "**/.quality/**", "**/.git/**")
                it.exclude { element -> toolingScope.excludes(element.file) }
            }).withPropertyName("editorConfigs")
            task.inputs.file(rules).withPropertyName("customRules")
            val marker = reportDir.map { it.file(if (sharedPath.isPresent) "$name-path.ok" else "$name.ok") }
            if (!format && !changed) task.outputs.file(marker)
            task.onlyIf { selected.isNotEmpty() }
            task.doFirst {
                if (!changed) marker.get().asFile.delete()
                task.setArgs(buildList {
                    add("--ruleset=${rules.absolutePath}")
                    if (format) add("--format")
                    add("--log-level=none")
                    addAll(selected.map { (if (changed || sharedPath.isPresent) "./" else "") + it.relativeTo(root).invariantSeparatorsPath })
                })
            }
            if (!format) task.doLast {
                if (task.executionResult.get().exitValue != 0) {
                    throw GradleException("Formatting check failed; see ktlint output.")
                }
                if (!changed) marker.get().asFile.apply { parentFile.mkdirs(); writeText("passed\n") }
            }
            if (format) task.doLast {
                if (task.executionResult.get().exitValue != 0) throw GradleException("ktlint failed.")
            }
        }
        val check = formatter("qualityFormatCheck", false)
        formatter("qualityFormat", true)
        formatter("qualityFormatChanged", true, changed = true)
        formatter("qualityFormatCheckChanged", false, changed = true)
        val analysis = project.tasks.register("qualityDetekt", QualityPathExec::class.java) { task ->
            task.selectPath = ::setPath
            task.group = "quality"
            task.description = "Run syntax-based Detekt and Compose rules, without detekt-formatting or autocorrect."
            task.classpath = detekt
            task.mainClass.set("dev.detekt.cli.Main")
            task.workingDir(root)
            task.maxHeapSize = "512m"
            task.isIgnoreExitValue = true
            val selected = project.provider { if (sharedPath.isPresent) pathSources() else sources.files.sortedBy { it.path } }
            task.inputs.files(selected).withPropertyName("sources")
            task.inputs.file(File(root, ".quality/detekt.yml")).withPropertyName("config")
            task.inputs.files(compose).withPropertyName("composeRules")
            val report = reportDir.map { it.file(if (sharedPath.isPresent) "detekt-path.xml" else "detekt.xml") }
            task.outputs.file(report)
            task.onlyIf { selected.get().isNotEmpty() }
            task.doFirst {
                report.get().asFile.parentFile.mkdirs()
                report.get().asFile.delete()
                task.setArgs(listOf("--analysis-mode", "light", "--fail-on-severity", "Never",
                    "--input", selected.get().joinToString(File.pathSeparator) { it.absolutePath },
                    "--config", File(root, ".quality/detekt.yml").absolutePath,
                    "--plugins", compose.files.sortedBy { it.path }.joinToString(File.pathSeparator) { it.absolutePath },
                    "--report", "checkstyle:${report.get().asFile.absolutePath}", "--base-path", root.absolutePath))
            }
            task.doLast {
                val exit = task.executionResult.get().exitValue
                if (exit != 0 && exit != 2) throw GradleException("Detekt failed (exit $exit); not a clean analysis.")
                if (!report.get().asFile.isFile) throw GradleException("Detekt did not produce its XML report.")
            }
        }
        val coverage = ArchitectureCoverage(reportDir.get().file("architecture-coverage.json").asFile,
            project.allprojects.map { it.path })
        coverage.requested = project.gradle.startParameter.taskNames.any {
            it.substringAfterLast(':').startsWith("qualityArch") || it.substringAfterLast(':') == "qualityCheck"
        }
        val manualEntry = ArchitectureScope("@manual").apply {
            kind = "manual"
            compilation = "explicit"
            taskPath = ":qualityArchitectureManual"
            report = reportDir.get().file("architecture.xml").asFile.path
        }
        val manual = ArchitectureTasks.register(project, "qualityArchitectureManual", root, detekt,
            architectureRules, extension.architectureSources, extension.architectureClasspath,
            extension.architectureJvmTarget, versions.getProperty("release"), entry = manualEntry, coverage = coverage)
        val coverageTask = project.tasks.register("qualityArchitectureCoverage") { task ->
            task.group = "quality"
            task.description = "Write coverage inventory/results; unexecuted scopes are never called checked."
            task.notCompatibleWithConfigurationCache("Live compilation coverage")
            task.doLast { coverage.write() }
        }
        val architecture = project.tasks.register("qualityArchitecture", QualityPathTask::class.java) { task ->
            task.selectPath = ::setPath
            task.group = "quality"
            task.description = "Analyze every supported production Kotlin module from one root plugin."
            task.notCompatibleWithConfigurationCache("Automatic project/compiler model discovery")
            task.finalizedBy(coverageTask)
            task.doLast { if (!sharedPath.isPresent) coverage.assertComplete() }
        }
        fun manualConfigured() = extension.architectureSources.from.isNotEmpty() ||
            extension.architectureClasspath.from.isNotEmpty()
        project.afterEvaluate {
            // Root-only task selection must still discover modules with configuration-on-demand.
            if (!manualConfigured()) project.allprojects.filter { it != project }.forEach {
                project.evaluationDependsOn(it.path)
            }
            // Must wire before task selection under configuration-on-demand:
            // projectsEvaluated can be too late for the already-selected root task.
            if (manualConfigured()) {
                coverage.mode = "manual"
                coverage.scopes.values.forEach {
                    it.status = "not_selected"
                    it.reason = "Explicit manual scope selected; no all-module coverage claim."
                }
                coverage.scopes["@manual"] = manualEntry
                architecture.configure { it.dependsOn(java.util.concurrent.Callable { if (sharedPath.isPresent) emptyList() else listOf(manual) }) }
                manual.configure { it.finalizedBy(coverageTask) }
            } else {
                val discovered = AutomaticArchitecture.discover(project, extension, detekt,
                    architectureRules, versions.getProperty("release"), coverage)
                architecture.configure { it.dependsOn(java.util.concurrent.Callable { if (sharedPath.isPresent) emptyList() else discovered }) }
                discovered.forEach { task -> task.configure { it.finalizedBy(coverageTask) } }
            }
        }
        project.gradle.taskGraph.whenReady { graph ->
            coverage.requested = graph.allTasks.any {
                it.name in setOf("qualityArchitecture", "qualityArchitectureModule",
                    "qualityArchitectureManual", "qualityArchitectureCoverage")
            }
            coverage.write() // Fresh non-clean inventory BEFORE producers/analyzers.
        }
        @Suppress("DEPRECATION")
        project.gradle.taskGraph.afterTask { task ->
            task.state.failure?.let { if (coverage.requested) coverage.failed(task.path, it) }
        }
        @Suppress("DEPRECATION")
        project.gradle.buildFinished { result ->
            // A failed producer may prevent a task/finalizer from starting. Always retain gaps.
            coverage.finish(result.failure != null)
        }
        fun scopedTyped(task: org.gradle.api.Task) {
            val files by lazy { pathSources().toSet() }
            val entries by lazy {
                if (manualConfigured()) throw GradleException("Scoped analysis requires automatic module discovery.")
                val modules = project.allprojects.sortedByDescending { it.projectDir.canonicalPath.length }
                files.map { file ->
                    val owner = modules.first { file.toPath().startsWith(it.projectDir.toPath()) }
                    coverage.scopes.getValue(owner.path).also {
                        if (it.taskPath.isNullOrBlank()) throw GradleException("No full Kotlin analysis for ${owner.path}: ${it.reason}")
                    }
                }.distinctBy { it.taskPath }
            }
            task.dependsOn(java.util.concurrent.Callable { if (!sharedPath.isPresent) emptyList() else entries.map { it.taskPath } })
            task.doLast {
                if (!sharedPath.isPresent) return@doLast
                val visited = mutableSetOf<File>()
                for (entry in entries) {
                    if (entry.status != "checked") throw GradleException("Module not checked: ${entry.taskPath}")
                    val report = File(requireNotNull(entry.report))
                    report.resolveSibling("architecture.health").forEachLine { line ->
                        if (line.startsWith("FILE\t")) visited += File(String(java.util.Base64.getUrlDecoder()
                            .decode(line.split('\t')[1]), Charsets.UTF_8))
                    }
                    val parser = javax.xml.parsers.DocumentBuilderFactory.newInstance()
                    parser.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true)
                    val nodes = parser.newDocumentBuilder().parse(report).getElementsByTagName("file")
                    for (i in 0 until nodes.length) {
                        val node = nodes.item(i) as org.w3c.dom.Element
                        val file = root.toPath().resolve(node.getAttribute("name")).toFile().canonicalFile
                        if (file !in files) continue
                        val errors = node.getElementsByTagName("error")
                        for (j in 0 until errors.length) {
                            val error = errors.item(j) as org.w3c.dom.Element
                            task.logger.lifecycle("${file.relativeTo(root)}:${error.getAttribute("line")}: ${error.getAttribute("message")} (${error.getAttribute("source")})")
                        }
                    }
                }
                val outside = files - visited
                if (outside.isNotEmpty()) task.logger.lifecycle("Not covered by typed analysis (outside selected production variant): " +
                    outside.joinToString { it.relativeTo(root).path })
            }
        }
        architecture.configure { scopedTyped(it) }
        project.tasks.register("qualityDetektAll", QualityPathTask::class.java) { task ->
            task.selectPath = ::setPath
            task.group = "quality"
            task.description = "Run light and full analysis including architecture, without ktlint."
            task.dependsOn(analysis, architecture)
        }
        project.tasks.register("qualityCheck", QualityPathTask::class.java) { task ->
            task.selectPath = ::setPath
            task.group = "quality"
            task.description = "Check formatting and run Detekt. Use --path for a module directory, folder or file."
            task.dependsOn(check, analysis, architecture)
        }
    }
}
