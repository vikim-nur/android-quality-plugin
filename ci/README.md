# Что проверяет Git-only CI

Это рабочий harness опубликованного приватного репозитория, не папка staging.
На версии `v0.7.0-pilot.2` прошли Ubuntu GitHub Actions и локальный cold macOS:
25 Gradle-команд и 46 Git-команд.
[Проверенный запуск](https://github.com/vikim-nur/android-quality-plugin/actions/runs/45920858153).

Новичку: [подключение приложения](../README.md), [обновление и откат](../docs/UPDATES.ru.md).
CI не подключается к приложению автоматически и не даёт доступ к его частным зависимостям.

## Сценарии

- JDK21, Gradle9.4.1 с официальным SHA256.
- Исходники инструмента через Git submodule, точный commit и `includeBuild`.
  Собственная Maven-публикация и скачивание нашего plugin artifact не используются.
- Один root plugin, три JVM-модуля Kotlin2.2.21/Java11 и настоящая binary dependency.
- Два локальных Git-коммита/тега, bare remotes, новый `clone --recurse-submodules`.
  Update/rollback меняют только gitlink потребителя.
- Изменение настоящего diagnostic bytecode, JAR/config/version pins, точный откат.
- Bad/allowed и отказ при недостоверном анализе.
- Реальный KSP2.3.12: Kotlin-only output cold/warm, binary output и отрицательные
  controls для missing required/neighbor, failed/disabled/skipped producer.
- Format scope: грязный Kotlin внутри обычного и переименованного submodule
  не проверяется/не форматируется. `build-logic` в том же Git root тоже защищён,
  но приложение и соседние app sources остаются в охвате.
- Проверяются реальные CLI inputs, editorconfig inputs и hashes защищённых файлов.

## Запуск

Workflow находится в [`.github/workflows/quality-git.yml`](../.github/workflows/quality-git.yml).
Запускается на push в `main`, pull request и вручную в Actions.
Публичные внешние зависимости Gradle/Kotlin/Detekt/ktlint/KSP скачиваются штатно:
полностью offline-поставка не обещается.

Локально, из корня **репозитория инструмента**, нужны Python3, JDK21 и проверенный Gradle9.4.1:

```sh
python3 ci/run.py --help
```

Укажи `--source-root .`, `--gradle` с настоящим путём к Gradle9.4.1
(или `GRADLE_BINARY`) и `--work-dir` с новым, ещё не существующим временным каталогом.
В репозитории инструмента нет `gradlew`; wrapper приложения — отдельный файл.
Не используй каталог приложения как временный work-dir.

Тест создаёт только свои Git fixtures/file remotes, без глобальной настройки credentials.
В fixtures используется отдельная синтетическая Git identity; remote push не выполняется.
Сам harness не входит в GitHub и не читает токены.

## Границы и безопасность

Workflow: `contents: read`, checkout credential persistence off,
timeout40min/concurrency; Actions закреплены commit SHA, Gradle — checksum.
Источники pins: [`provenance.json`](provenance.json).
Общий бюджет harness36минут, отдельная Gradle-команда — максимум30минут.
Timeout оставляет failed/incomplete receipt, а не пропускает сценарий.

Artifact allowlist: только synthetic evidence JSON/log/XML/health.
Никаких caches, generated JAR, signing-файлов, source/сборочных настроек реальных приложений
или credentials публиковать нельзя.

Успех этих тестов подтверждает Git-доставку и проверенные controls.
Он не равен проверке всех Android-приложений, IDE, private Git-аутентификации каждого
разработчика, production rollout, утверждению профиля командой или human review.
