# Какие правила работают в 0.8.0-pilot.6

Набор правил совпадает с `.5`. В `.6` исправлен вывод сообщения Parcelable и задан UTF-8 для файлов логов анализа с типами.

[Как запустить проверки для проекта, файла или папки](COMMANDS.ru.md).

Перед коммитом обычно нужна только первая команда. Остальные пригодятся, если надо исправить оформление или разобраться в замечании.

## Какую команду выбрать

| Что запускаю | Что произойдёт и зачем |
|---|---|
| `./gradlew qualityFormatCheckChanged` | ktlint проверит оформление изменённых и новых Kotlin-файлов: например, `count*2` предложит записать как `count * 2`, а вызов с тремя аргументами — разложить по строкам. Это договорённости о читаемости, не ошибки программы. |
| `./gradlew qualityFormatChanged` | Форматер внесёт исправления в эти файлы **целиком**. Посмотрите `git diff` и повторите проверку. Reformat в Studio можно использовать, но его результат иногда отличается. |
| `./gradlew qualityDetekt` | Покажет места для ревью, код не перепишет. Например, `TODO()` упадёт, если до него дойдёт выполнение; комментарий `// TODO` лишь напоминает о незавершённой работе. |
| `./gradlew qualityArchitecture` | Проверит типы и связи между слоями. Например, если экрану передали `NavController` только ради кнопки «назад», предложит оставить контроллер в графе и передать `onBack`. Если UI или domain напрямую использует DTO из проверяемых пакетов, предложит проверить эту зависимость, а не автоматически заводить копию модели. |

В профиле 169 правил: 75 ktlint, 72 Detekt, 20 Compose и 2 архитектурных. В `.5` добавлены 20 предупреждений для ревью. Две устаревшие пустые реализации ktlint (`condition-wrapping` и `discouraged-comment-location`) явно отключены.

**Примеры: зачем нужны эти проверки**

| Что замечают | Зачем смотреть |
|---|---|
| Комментарий `TODO` или исполняемая заглушка `TODO()` | Отличить напоминание от кода, который может упасть. |
| `GlobalScope`, пустой `catch`, исключение из `finally`, `printStackTrace()` | Проверить, когда завершится работа и что станет с исходной ошибкой: она может потеряться или попасть только в консоль. |
| `equals` с постоянным ответом, неверным типом параметра или без парного `hashCode`; ручной вызов сборщика мусора | Проверить сравнение объектов и работу коллекций; не пытаться управлять сборкой мусора без причины. |
| Публичный Compose Preview; пропущенный `remember` | Не выставлять демонстрационную функцию в API компонента; проверить, что при перерисовке состояние или переносимое содержимое не создаётся заново. |
| Повторное использование `Modifier` или слота `content`, модификатор не на корневом элементе, порядок `clickable` | Проверить, к какому элементу применены размер и обработка нажатия и не отрисовалось ли содержимое дважды. |
| Колбэк в перезапускаемом эффекте; функция одновременно рисует UI и возвращает значение | Проверить, что эффект вызовет актуальный колбэк и что вызывающему коду понятна роль функции. |

Основание: [результаты голосования](https://vikim-nur.github.io/android-code-style-lab/survey/reference-ab/results.html?autoload=1), 4 ответа на 28.11.2026. 16 вопросов с большинством; F07, F16, F17, F18, F20 — ничья, оставлена база эксперимента, не решение команды. Порог F04 в три аргумента — интерпретация показанного примера, а не отдельный вопрос.

Источник истины для форматирования — [наш профиль](../config/profiles/nur-reference.editorconfig).
Плагин устанавливает его как `.editorconfig` в корне приложения. Примеры для экспериментов —
[в учебном проекте](../examples/formatter-playground/README.md).

## Стандартный ktlint: база и наши изменения

`ktlint_code_style = android_studio` — один из предустановленных стилей ktlint 1.8.0.
Мы выбрали его вместо `ktlint_official`. В обоих случаях работает движок ktlint и
его набор `standard`; выбранный стиль задаёт умолчания, а не заменяет правила на форматтер IDE.
Отсутствие записи `ktlint_standard_…` означает «использовать умолчание правила для этого
стиля и версии», а не «выключено». Например, `standard:op-spacing` нигде явно не
включён, но на `count*2` требует `count * 2`.

Ниже — **все явные переключатели** стандартных правил нашего профиля. Имена приведены
без префикса `ktlint_standard_`.

| Статус | Правила | Что это значит |
|---|---|---|
| Включены | `no-empty-first-line-in-method-block` | Проверять пустую первую строку тела метода. |
| Выключены, работают наши варианты | `wrapping`, `class-signature`, `chain-method-continuation`, `blank-line-between-when-conditions`, `trailing-comma-on-call-site`, `trailing-comma-on-declaration-site` | Переносы, оформление класса, цепочек, веток `when` и запятых регулируются более узкими правилами ниже. |
| Выключены | `when-entry-bracing`, `multiline-if-else`, `function-expression-body`, `no-empty-class-body`, `no-unit-return`, `mixed-condition-operators` | Эти правила не требуют менять форму выражения или объявления. |
| Выключены | `function-naming`, `class-naming`, `property-naming`, `backing-property-naming`, `enum-entry-name-case`, `package-name`, `filename` | Эти проверки имён не применяются. |
| Включено | `no-unused-imports` | Проверка указывает на неиспользуемый импорт, форматер удаляет его. |
| Выключено | `no-wildcard-imports` | Запрета на `import ….*` нет. Порядок импортов — отдельная настройка. |
| Выключены | `colon-spacing`, `annotation`, `enum-wrapping`, `spacing-between-declarations-with-annotations` | Выбран свой вариант двоеточия и раскладки аннотаций enum. |
| По умолчанию | Остальные стандартные правила | В учебном файле видны, например, `op-spacing`, `comma-spacing`, `indent` и `no-semi`. |

**Параметры — не переключатели.** Отступ — 4 пробела, длина строки — 160,
порядок импортов — `*,java.**,javax.**,kotlin.**,^`. Для подписи функции указан
перенос от 3 параметров, для тела-выражения — режим `default`. Параметр
`ktlint_argument_list_wrapping_ignore_when_parameter_count_greater_or_equal_than` сброшен (`unset`).
Для стандартного `class-signature` тоже записано `4`, но само правило выключено;
конструктор оформляет наш `class-layout`. Завершающие запятые в вызовах и объявлениях
настроены как `false` через `ij_kotlin_allow_trailing_comma_on_call_site` и `ij_kotlin_allow_trailing_comma`.

## Как мы договорились оформлять Kotlin

| Правило `nur:` | Что делает правило |
|---|---|
| `class-layout` | Многострочный конструктор от 2 параметров у data class, от 4 у обычного класса; `@Inject` — многострочный. |
| `modifier-chain` | От двух вызовов каждый на своей строке. |
| `call-arguments` | От трёх аргументов — столбиком (не только именованные). `load(id)` не разворачивается. |
| `compact-call` | Выключено; короткие многострочные вызовы не требуется собирать. |
| `type-colon-spacing` | Перед двоеточием наследования нет пробела; для типов проверяются обычные пробелы. |
| `compact-condition`, `nested-lambda-wrapping` | Собрать подходящее короткое условие; сохранить компактный вызов вокруг вложенной лямбды. |
| `compact-intent` | Включён режим `nur_intent_expanded`: короткий `intent` оформляется блоком. |
| `when-branch-spacing` | Не добавлять пустую строку после многострочной или простой ветки. |
| `call-site-comma`, `declaration-site-comma` | Без завершающей запятой в вызове и объявлении. |
| `ballot-layout-overrides` | Для enum включён `nur_enum_annotation_inline`. |

## Detekt: отдельно от форматирования

| Команда | Что входит | Где полный список |
|---|---|---|
| `qualityDetekt` | 40 проверок Kotlin и 20 Compose без анализа типов. Например: пустой `catch`, вызов `TODO()`, потерянный `Modifier`. | [detekt.yml](../nur-quality-plugin/src/main/resources/quality/detekt.yml) |
| `qualityArchitecture` | 32 встроенных правил с типами (в том числе отмена корутин и владение ресурсами) и 2 командных правила о границах UI и слоёв. | [architecture.yml](../nur-quality-plugin/src/main/resources/quality/architecture.yml) |

У лёгкого Detekt явный список: полный стандартный конфиг поверх него не подключается.

**Новые предупреждения относительно `.4`:**

- Без анализа типов: `DeprecatedBlockTag`, `OutdatedDocumentation`, `CognitiveComplexMethod`, `ComplexCondition`, `ComplexInterface`, `CyclomaticComplexMethod`, `LargeClass`, `LongMethod`, `MethodOverloading`, `NestedBlockDepth`, `TooManyFunctions`, `ExceptionRaisedInUnexpectedLocation`, `ComposableParamOrder`, `ContentTrailingLambda`, `LambdaParameterEventTrailing`, `ModifierWithoutDefault`.
- С анализом типов: `LongParameterList`, `NestedScopeFunctions`, `DontDowncastCollectionTypes`, `UnusedPrivateFunction`.

Для встроенного Reformat выставлены `ij_kotlin_space_before_extend_colon = false`
и `ij_kotlin_line_break_after_multiline_when_entry = false`. Это приближает IDE к
выбранному стилю, но не заменяет проверку ktlint: остаются расхождения у двоеточий
и отступов. Для проверки правок перед коммитом используйте `qualityFormatCheckChanged`.
Отчёт показывает, **что сработало на конкретном коде**; отсутствие сообщения само по себе
не означает, что правило выключено.
