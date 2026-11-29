package kg.nur.quality

import com.pinterest.ktlint.rule.engine.core.api.*
import com.pinterest.ktlint.rule.engine.core.api.editorconfig.EditorConfig
import org.jetbrains.kotlin.com.intellij.lang.ASTNode
import org.jetbrains.kotlin.com.intellij.psi.PsiComment
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil
import org.jetbrains.kotlin.psi.*

/** Optional survey prototypes. Disabled by default; not installed in application projects. */
class BallotLayoutOverridesRule : Rule(
    RuleId("nur:ballot-layout-overrides"), About(),
    usesEditorConfigProperties = setOf(BODY_FIRST_BLANK_LINE, PARAMETER_ANNOTATION_NEWLINE, ENUM_ANNOTATION_INLINE, EMPTY_CALL_PARENTHESES, EMPTY_LAMBDA_MULTILINE),
    visitorModifiers = setOf(VisitorModifier.RunAsLateAsPossible,
        VisitorModifier.RunAfterRule(RuleId("nur:class-layout"), VisitorModifier.RunAfterRule.Mode.REGARDLESS_WHETHER_RUN_AFTER_RULE_IS_LOADED_OR_DISABLED),
        VisitorModifier.RunAfterRule(RuleId("standard:function-signature"), VisitorModifier.RunAfterRule.Mode.REGARDLESS_WHETHER_RUN_AFTER_RULE_IS_LOADED_OR_DISABLED),
        VisitorModifier.RunAfterRule(RuleId("nur:nested-lambda-wrapping"), VisitorModifier.RunAfterRule.Mode.REGARDLESS_WHETHER_RUN_AFTER_RULE_IS_LOADED_OR_DISABLED)),
), RuleAutocorrectApproveHandler {
    private var emptyLambda = false
    private var emptyParentheses = false
    private var blankFirst = false
    private var parameterAnnotation = false
    private var enumAnnotation = false
    override fun beforeFirstNode(editorConfig: EditorConfig) {
        blankFirst = editorConfig[BODY_FIRST_BLANK_LINE]
        emptyParentheses = editorConfig[EMPTY_CALL_PARENTHESES]
        emptyLambda = editorConfig[EMPTY_LAMBDA_MULTILINE]
        parameterAnnotation = editorConfig[PARAMETER_ANNOTATION_NEWLINE]
        enumAnnotation = editorConfig[ENUM_ANNOTATION_INLINE]
    }
    override fun beforeVisitChildNodes(node: ASTNode, emit: (Int, String, Boolean) -> AutocorrectDecision) {
        val element = node.psi
        if (element is KtLambdaExpression && emptyLambda && element.bodyExpression?.statements?.isEmpty() == true) {
            if ('\n' !in element.text && PsiTreeUtil.findChildOfType(element, PsiComment::class.java) == null) {
                emit(element.textOffset, "Expand the empty lambda", true).ifAutocorrectAllowed {
                    element.rightCurlyBrace?.upsertWhitespaceBeforeMe("\n")
                }
            }
        }

        if (element is KtCallExpression && emptyParentheses && element.valueArgumentList == null && element.lambdaArguments.size == 1) {
            val anchor = element.typeArgumentList ?: element.calleeExpression ?: return
            emit(element.textOffset, "Use empty parentheses before the trailing lambda", true).ifAutocorrectAllowed {
                val args = KtPsiFactory(element.project).createCallArguments("()")
                node.addChild(args.node, anchor.node.treeNext)
            }
        }
        if (element is KtBlockExpression && blankFirst && element.parent is KtNamedFunction) {
            val first = element.statements.firstOrNull() ?: return
            // Do not move a leading comment or rewrite its relation to the first statement.
            if (element.children.any { it is PsiComment && it.textOffset < first.textOffset }) return
            val leaf = first.node.firstChildLeafOrSelf20
            val whitespace = leaf.prevLeaf?.takeIf { it.elementType == ElementType.WHITE_SPACE }
            val old = whitespace?.text.orEmpty()
            if (old.count { it == '\n' } != 2) {
                emit(first.textOffset, "Separate the first statement with one blank line", true).ifAutocorrectAllowed {
                    leaf.upsertWhitespaceBeforeMe("\n\n" + old.substringAfterLast('\n').takeWhile { it == ' ' || it == '\t' })
                }
            }
        }
        if (element is KtParameter && parameterAnnotation && element.isDataConstructorProperty() && element.annotationEntries.isNotEmpty()) {
            if (PsiTreeUtil.findChildOfType(element, PsiComment::class.java) != null) return
            val annotation = element.annotationEntries.last()
            val following = annotation.node.lastChildLeafOrSelf20.nextLeaf ?: return
            if (following.elementType == ElementType.WHITE_SPACE && '\n' in following.text) return
            emit(annotation.textOffset, "Move the parameter after its annotation", true).ifAutocorrectAllowed {
                val text = element.containingFile.text
                val lineStart = text.lastIndexOf('\n', annotation.textOffset - 1) + 1
                val indent = text.substring(lineStart, annotation.textOffset).takeWhile { it == ' ' || it == '\t' }
                val desired = "\n" + indent
                if (following.elementType == ElementType.WHITE_SPACE) following.replaceTextWith(desired)
                else following.upsertWhitespaceBeforeMe(desired)
            }
        }
        if (element is KtEnumEntry && enumAnnotation && element.annotationEntries.size == 1) {
            if (PsiTreeUtil.findChildOfType(element, PsiComment::class.java) != null) return
            val whitespace = element.node.prevLeaf?.takeIf { it.elementType == ElementType.WHITE_SPACE }
            if (whitespace != null && whitespace.text.count { it == '\n' } > 1) {
                emit(element.textOffset, "Use one newline between annotated enum entries", true).ifAutocorrectAllowed {
                    whitespace.replaceTextWith("\n" + whitespace.text.substringAfterLast('\n'))
                }
            }
            val name = element.nameIdentifier ?: return
            val previous = name.node.firstChildLeafOrSelf20.prevLeaf
            if (previous?.elementType == ElementType.WHITE_SPACE && previous.text == " ") return
            emit(name.textOffset, "Keep the enum annotation with its entry", true).ifAutocorrectAllowed {
                name.node.firstChildLeafOrSelf20.upsertWhitespaceBeforeMe(" ")
            }
        }
    }
}
