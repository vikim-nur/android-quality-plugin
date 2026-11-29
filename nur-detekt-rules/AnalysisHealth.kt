package quality.upgrade

import dev.detekt.api.*
import org.jetbrains.kotlin.analysis.api.KaExperimentalApi
import org.jetbrains.kotlin.analysis.api.analyze
import org.jetbrains.kotlin.analysis.api.components.KaDiagnosticCheckerFilter
import org.jetbrains.kotlin.analysis.api.types.*
import org.jetbrains.kotlin.analysis.api.fir.diagnostics.KaFirDiagnostic
import org.jetbrains.kotlin.analysis.api.symbols.KaNamedFunctionSymbol
import org.jetbrains.org.objectweb.asm.ClassReader
import org.jetbrains.org.objectweb.asm.Opcodes
import org.jetbrains.org.objectweb.asm.tree.ClassNode
import org.jetbrains.kotlin.psi.*
import org.jetbrains.kotlin.psi.psiUtil.collectDescendantsOfType
import java.io.File
import java.security.MessageDigest
import java.util.Base64
import java.util.ServiceLoader

/** Unconditional extension, not a Rule: config.active and @Suppress cannot disable it.
 * A missing/broken listener or light Analysis API failure is rejected by the parent.
 */
@OptIn(KaExperimentalApi::class)
class AnalysisHealth : FileProcessListener {
    override val id = "NurMandatoryAnalysisHealth"
    private val output = File(requireNotNull(System.getProperty("nur.quality.health.path")))
    private val nonce = requireNotNull(System.getProperty("nur.quality.health.nonce"))
    private var count = 0
    // Only the current variant's own Kotlin compiler destination, never a dependency JAR.
    private val classes = System.getProperty("nur.quality.parcelize.classes")?.let(::File)
    private fun hasParcelMethods(name: String): Boolean {
        val root = classes?.canonicalFile ?: return false
        val file = root.resolve("$name.class").canonicalFile
        if (!file.toPath().startsWith(root.toPath()) || !file.isFile) return false
        val node = ClassNode()
        ClassReader(file.readBytes()).accept(node, ClassReader.SKIP_CODE or ClassReader.SKIP_DEBUG or ClassReader.SKIP_FRAMES)
        if (node.name != name) return false
        val methods = node.methods.filter {
            it.access and Opcodes.ACC_PUBLIC != 0 &&
                it.access and (Opcodes.ACC_STATIC or Opcodes.ACC_ABSTRACT or Opcodes.ACC_NATIVE) == 0
        }.map { it.name + it.desc }
        return "describeContents()I" in methods && "writeToParcel(Landroid/os/Parcel;I)V" in methods
    }
    private fun line(value: String) = synchronized(this) { output.appendText(value + "\n") }
    override fun onStart(files: List<KtFile>) {
        output.parentFile.mkdirs()
        output.writeText("NUR_HEALTH\t1\t$nonce\n")
        // Independent channel acknowledgements detect a redirected/dropped stream,
        // even when the parent-created log file still exists but remains empty.
        System.out.println("NUR_HEALTH_STDOUT\t$nonce")
        System.err.println("NUR_HEALTH_STDERR\t$nonce")
        val provider = ServiceLoader.load(RuleSetProvider::class.java, javaClass.classLoader)
            .single { it is ArchitectureRulesProvider }
        val rules = provider.instance().rules.keys.map { it.value }.sorted()
        line("PROVIDER\t${provider.javaClass.name}\t${rules.joinToString(",")}")
    }
    override fun onProcess(file: KtFile) {
        analyze(file) {
            val errors = file.collectDiagnostics(KaDiagnosticCheckerFilter.ONLY_COMMON_CHECKERS)
                .filter { it.severity.toString() == "ERROR" }
            val blocking = errors.filterNot { d ->
                if (classes == null || d !is KaFirDiagnostic.AbstractMemberNotImplemented ||
                    d.classOrObject.annotations.none { it.classId?.asString() == "kotlinx/parcelize/Parcelize" }
                ) return@filterNot false
                val id = d.classOrObject.classId ?: return@filterNot false
                if (id.isLocal) return@filterNot false
                val allowed = setOf("android/os/Parcelable.describeContents():kotlin/Int",
                    "android/os/Parcelable.writeToParcel(android/os/Parcel,kotlin/Int):kotlin/Unit")
                val missing = d.missingDeclarations.map { symbol ->
                    val fn = symbol as? KaNamedFunctionSymbol ?: return@filterNot false
                    val params = fn.valueParameters.joinToString(",") { it.returnType.expandedSymbol?.classId?.asString() ?: "?" }
                    "${fn.callableId}($params):${fn.returnType.expandedSymbol?.classId?.asString()}"
                }
                val binaryName = listOf(id.packageFqName.asString().replace('.', '/'),
                    id.relativeClassName.asString().replace('.', '$')).filter { it.isNotEmpty() }.joinToString("/")
                if (missing.isEmpty() || !allowed.containsAll(missing) || !hasParcelMethods(binaryName)) return@filterNot false
                println("NUR_PARCEL_VERIFIED\t$nonce\t$binaryName\t${d.factoryName}\t${missing.joinToString(";")}")
                true
            }
            fun bad(type: KaType?): Boolean = type == null || type is KaErrorType ||
                (type is KaClassType && type.typeArguments.any { it.type?.let { nested -> bad(nested) } == true })
            // Inferred types matter too: @Suppress must not hide unresolved factory
            // results merely because no explicit KtTypeReference exists.
            val badTypes = file.collectDescendantsOfType<KtTypeReference>().count { bad(it.type) } +
                file.collectDescendantsOfType<KtProperty>().count { bad(it.symbol.returnType) } +
                file.collectDescendantsOfType<KtNamedFunction>().count { bad(it.symbol.returnType) } +
                file.collectDescendantsOfType<KtCallExpression>().count { bad(it.expressionType) }
            val source = File(file.virtualFilePath).canonicalFile
            val path = Base64.getUrlEncoder().withoutPadding().encodeToString(source.path.toByteArray(Charsets.UTF_8))
            val hash = MessageDigest.getInstance("SHA-256").digest(source.readBytes())
                .joinToString("") { "%02x".format(it) }
            line("FILE\t$path\t$hash\t${blocking.size}\t$badTypes\t${blocking.joinToString(",") { it.factoryName }}")
            synchronized(this@AnalysisHealth) { count++ }
        }
    }
    override fun onFinish(files: List<KtFile>, result: Detektion): Detektion {
        line("END\t$count")
        return result
    }
}
