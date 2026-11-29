package kg.nur.quality

import org.jetbrains.kotlin.psi.*

/**
 * Only val/var properties declared in a data class primary constructor.
 * Annotation names do not matter: JSON, Room and parcelable models use the same layout.
 * Function parameters, ordinary constructors and class annotations keep their existing rules.
 */
internal fun KtParameter.isDataConstructorProperty(): Boolean {
    if (!hasValOrVar()) return false
    val constructor = (parent as? KtParameterList)?.parent as? KtPrimaryConstructor ?: return false
    return (constructor.parent as? KtClass)?.isData() == true
}
