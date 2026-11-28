package kg.nur.quality

import org.gradle.api.GradleException
import java.io.File

/** Read-only Git queries, relative to the Gradle root (also works in a monorepo). */
internal fun changedKotlinFiles(root: File, scope: RootToolingScope): List<File> {
    fun paths(vararg args: String): List<String> {
        val process = ProcessBuilder(listOf("git") + args).directory(root)
            .redirectError(ProcessBuilder.Redirect.INHERIT).start()
        val bytes = process.inputStream.use { it.readBytes() }
        if (process.waitFor() != 0) throw GradleException("Cannot select changed files with Git. No files formatted.")
        return bytes.toString(Charsets.UTF_8).split('\u0000').filter(String::isNotEmpty)
    }
    fun diff(vararg options: String) = paths("diff", "--no-ext-diff", "--no-renames", "--relative",
        "--name-only", "-z", *options, "--", ".")
    val names = (diff("--cached", "--diff-filter=AMT") + diff("--diff-filter=AMT") +
        paths("ls-files", "--others", "--exclude-standard", "-z", "--", ".")).toSet()
    val conflicts = diff("--diff-filter=U").toSet()
    return (names + conflicts).sorted().mapNotNull { name ->
        val parts = name.split('/')
        val dirs = parts.dropLast(1)
        if (!name.endsWith(".kt") || (dirs.isNotEmpty() && "src" !in dirs) ||
            dirs.any { it in setOf("build", ".gradle", ".quality", ".git") }) return@mapNotNull null
        val file = root.resolve(name)
        if (!file.isFile || file.canonicalFile != root.canonicalFile.resolve(name) || scope.excludes(file))
            return@mapNotNull null
        if (name in conflicts) throw GradleException("Resolve Git conflict before formatting: $name")
        // ktlint CLI treats inputs as globs. Never allow a literal Git path to broaden scope.
        if (name.any { it in "*?[]{}\\!" || it.isISOControl() })
            throw GradleException("Cannot pass this path literally to ktlint: $name. No files formatted.")
        file
    }
}
