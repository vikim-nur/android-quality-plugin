package kg.nur.quality

import com.pinterest.ktlint.rule.engine.core.api.editorconfig.EditorConfigProperty
import org.ec4j.core.model.PropertyType

private fun positiveInt(name: String, description: String, default: Int) = EditorConfigProperty(
    type = PropertyType.LowerCasingPropertyType(
        name, description, PropertyType.PropertyValueParser.POSITIVE_INT_VALUE_PARSER,
        setOf(default.toString()),
    ),
    defaultValue = default,
)

val MODIFIER_MIN_CALLS = positiveInt("nur_modifier_chain_min_calls", "Minimum Modifier calls before wrapping", 2)
val CALL_MIN_ARGUMENTS = positiveInt("nur_call_arguments_min_count", "Minimum parenthesized call arguments before wrapping", 4)
val COMPACT_INTENT_MAX_WIDTH = positiveInt("nur_compact_intent_max_line_length", "Maximum width of a compact intent line", 120)

val CONSTRUCTOR_MIN_PARAMETERS = positiveInt("nur_constructor_min_parameters", "Wrap ordinary constructors at this parameter count", 4)
val DATA_CONSTRUCTOR_MIN_PARAMETERS = positiveInt("nur_data_constructor_min_parameters", "Wrap data class constructors at this parameter count", 4)
val INJECT_MULTILINE = EditorConfigProperty(
    type = PropertyType.LowerCasingPropertyType(
        "nur_inject_constructor_multiline", "Wrap nonempty Inject constructors", PropertyType.PropertyValueParser.BOOLEAN_VALUE_PARSER,
        setOf("true", "false"),
    ),
    defaultValue = true,
)

val WRAPPED_BASE_ARGUMENTS = EditorConfigProperty(
    type = PropertyType.LowerCasingPropertyType(
        "nur_wrapped_base_arguments_multiline", "Wrap arguments of a base call moved below the class header", PropertyType.PropertyValueParser.BOOLEAN_VALUE_PARSER,
        setOf("true", "false"),
    ),
    defaultValue = true,
)

private fun flag(name: String, description: String, default: Boolean = false) = EditorConfigProperty(
    type = PropertyType.LowerCasingPropertyType(name, description,
        PropertyType.PropertyValueParser.BOOLEAN_VALUE_PARSER, setOf("true", "false")),
    defaultValue = default,
)
val BASE_ARGUMENT_MINIMUM = positiveInt("nur_base_arguments_min_count", "Expand base calls at this argument count", Int.MAX_VALUE)
val PLAIN_CONSTRUCTOR_BASE_NEWLINE = flag("nur_plain_constructor_base_newline", "Move the single base after an ordinary constructor to a new line")
val FIRST_BASE_INLINE = flag("nur_first_of_multiple_bases_inline", "Keep the first of several bases on the header line when it fits")
val INHERITANCE_COLON_SPACE = flag("nur_inheritance_space_before_colon", "Space before inheritance colon", true)
val INTENT_EXPANDED = flag("nur_intent_expanded", "Expand short intent bodies")
val BODY_FIRST_BLANK_LINE = flag("nur_body_first_blank_line", "Insert a blank line before the first function statement")
val PARAMETER_ANNOTATION_NEWLINE = flag("nur_parameter_annotation_newline", "Place data class constructor properties below their annotations")
val ENUM_ANNOTATION_INLINE = flag("nur_enum_annotation_inline", "Keep a single enum annotation before its name")

val EMPTY_CALL_PARENTHESES = flag("nur_empty_call_parentheses", "Add empty parentheses before a trailing lambda")

val EMPTY_LAMBDA_MULTILINE = flag("nur_empty_lambda_multiline", "Expand empty lambda bodies")

val COMPACT_SHORT_MODIFIER = flag("nur_compact_short_modifier", "Compact Modifier chains below the wrap threshold when the full line fits")
