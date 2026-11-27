# Проверка поставки через Git

Сейчас это staging. Сборку и тесты новой поставки запускаем только после freeze
исходников. Публикацией и настоящей проверкой доступа к private GitHub занимается
координатор; этот harness не читает credentials и не обращается к GitHub.

## Как подключать

Потребитель хранит плагин как Git submodule, закреплённый конкретным commit:

```sh
git submodule add https://github.com/vikim-nur/android-quality-plugin.git tooling/quality
git -C tooling/quality checkout <проверенный-commit>
git add .gitmodules tooling/quality
```

В `settings.gradle.kts`:

```kotlin
pluginManagement {
    includeBuild("tooling/quality/nur-quality-plugin")
}
```

В корневом `build.gradle.kts` — один раз, без версии:

```kotlin
plugins { id("kg.nur.quality") }
```

Новый checkout потребителя:

```sh
git clone --recurse-submodules <репозиторий-потребителя>
```

Обновление — выбрать проверенный commit внутри submodule и закоммитить изменённый
gitlink в потребителе. Откат — вернуть предыдущий commit submodule и снова выполнить
проверку. Старые Git commits не перезаписываются. Tag удобен человеку, но точная
фиксация потребителя — commit SHA.

**Собственная Maven-публикация плагина не нужна.** Публичные Maven dependencies
Gradle/Kotlin/Detekt/ktlint/KSP по-прежнему скачиваются: offline-поставку не обещаем.

## Что проверяет CI

- JDK21, Gradle9.4.1 с официальным SHA256.
- Source build через `includeBuild`, native custom JAR, formatter JAR/config.
- Один root plugin, три JVM-модуля Kotlin2.2.21/Java11, настоящая binary dependency.
- Локальные Git commits/tags v1/v2, bare repositories и настоящий новый
  `clone --recurse-submodules`; update/rollback только gitlink потребителя.
- Изменение diagnostic bytecode, JAR/config/version pins и точный откат.
- Bad/allowed, fail-closed health и отдельный реальный KSP2.3.12 regression.
- Format scope: грязный Kotlin внутри перемещённого submodule
  `vendor/relocated-quality-kit` и included build `build-logic` не проверяется и
  не меняется. Последний находится в том же Git root: исключение не должно
  выключить всё приложение. Собственная app-ошибка обнаруживается check и
  исправляется format; защищённые исходники остаются побайтно прежними.
  Повторяем и стандартный путь `quality-tools`. Грязные inputs находятся в
  настоящих plugin/ktlint/native/config/CI src; проверяем весь vendor snapshot,
  editorconfig inputs и реальные syntax CLI inputs. Root Kotlin, соседний app/src
  и выбранный app/src должны остаться в охвате.

Локальный запуск из корня private source repository:

```sh
python3 ci/run.py --source-root . --gradle /path/to/gradle-9.4.1/bin/gradle \
  --work-dir /new/owned/work-directory
```

Или задать `GRADLE_BINARY`. Рабочий каталог должен быть новым. Git fixtures используют
только созданные здесь file-remote, с отдельной синтетической Git identity и без
глобальных Git config/credentials. Git push не выполняется даже в local fixtures.

## Папки публикации

Корень нового репозитория: `nur-quality-plugin/`, `nur-detekt-rules/`,
`nur-ktlint-rules/`, `config/`, `ci/`. Этот `workflow.yml` координатор переносит в
`.github/workflows/quality-git.yml`. Source whitelist готовит отдельно владелец source.
Не переносить caches, generated outputs, receipts, реальные приложения или настройки
их сборки. Artifact allowlist включает только synthetic evidence JSON/log/XML/health.

Workflow: main push/PR/manual, contents read, credentials persistence off,
timeout40min/concurrency. Commit-pins Actions и checksum взяты из официальных
источников; provenance рядом. Нет PAT, Packages publishing, remote Git push,
приложений, deployment или lifecycle rollout.
Сам harness ограничен36минутами; одна Gradle-команда — максимум30минут.
Истечение времени оставляет failed/incomplete receipt, а не пропускает проверки.

Успех synthetic CI не равен Android/Studio/readiness, настоящей private Git
авторизации потребителя, утверждению правил командой или human review.
