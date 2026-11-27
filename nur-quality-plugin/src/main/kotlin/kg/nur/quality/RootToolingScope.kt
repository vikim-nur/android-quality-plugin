package kg.nur.quality

import org.gradle.api.Project
import java.io.File
import java.nio.file.Path

/**
 * Root syntax/format tasks must never rewrite their own composite-build inputs.
 * Model-selected included builds are tooling, not application source sets.
 * A distinct nested Git boundary owns the whole vendor checkout (rules/config/CI
 * siblings too). A build-logic project in the app's Git root excludes only itself.
 * No Git command, marker contents, credential lookup, path-name whitelist or
 * blanket exclusion of other application source directories is used.
 */
internal class RootToolingScope(private val project: Project) {
    private val root = project.projectDir.canonicalFile.toPath()
    private val excludedRoots: List<Path> by lazy {
        project.gradle.includedBuilds.mapNotNull { build ->
            val included = build.projectDir.canonicalFile.toPath()
            // Outside this file tree, or the application root itself: never
            // promote an ancestor/shared Git root into a whole-app exclusion.
            if (included == root || !included.startsWith(root)) return@mapNotNull null
            var directory: Path? = included
            var boundary: Path? = null
            while (directory != null && directory != root && directory.startsWith(root)) {
                val marker = directory.resolve(".git").toFile()
                if (marker.isFile || marker.isDirectory) {
                    boundary = directory
                    break
                }
                directory = directory.parent
            }
            boundary ?: included
        }.distinct()
    }

    fun excludes(file: File): Boolean {
        val path = file.canonicalFile.toPath()
        return excludedRoots.any { path.startsWith(it) }
    }
}
