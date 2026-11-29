# Как менять и выпускать плагин

[Подключение для разработчика приложения](../README.md)

## Как просто собрать плагин

Из корня **этого репозитория**, на JDK 21, запусти:

```sh
gradle -p nur-quality-plugin build
```

Python для сборки не нужен. В CI мы используем Gradle 9.4.1: если хочешь повторить ту же сборку на компьютере, бери эту версию. Менять версию Gradle приложения из-за этого не нужно.

## Где исходники

| Что меняем | Где |
|---|---|
| Версия комплекта и движков | `nur-quality-plugin/src/main/resources/quality/versions.properties` |
| Detekt/Compose-конфиг | `nur-quality-plugin/src/main/resources/quality/detekt.yml` |
| Архитектурный конфиг | `nur-quality-plugin/src/main/resources/quality/architecture.yml` |
| Форматирование | `config/profiles/nur-reference.editorconfig` |
| Архитектурные правила | `nur-detekt-rules/ArchitectureRules.kt` |
| Правила ktlint | `nur-ktlint-rules/src/main/kotlin/` |
| Gradle-интеграция | `nur-quality-plugin/src/main/kotlin/` |
| Тесты пакетов | `ci/acceptance.py`, `ci/consume.py` |

Не редактируйте сгенерированные копии правил в приложении как источник новой версии.

## Что публикуется

- `kg.nur.quality:nur-quality-plugin:<version>` — implementation JAR с вложенными
  JAR наших правил и конфигами.
- `kg.nur.quality:kg.nur.quality.gradle.plugin:<version>` — marker POM,
  по которому Gradle находит implementation по ID плагина.

Сам Git-репозиторий содержит исходники. Готовые Maven-пакеты размещаются
в GitHub Packages **этого же репозитория**; consumer их не компилирует.

## Выпуск

1. Измените правило/конфиг и добавьте нарушение и допустимый тестовый пример.
2. Поднимите `release` до новой версии в `versions.properties`.
   Уже выпущенные версии не используйте повторно.
3. Отправьте изменения на проверку. GitHub Actions сам соберёт пакет и проверит установку, обновление и откат.
4. Получите review и зелёный CI точного commit в main.
5. Создайте новый тег `v` + `release` на этом commit. Старые теги не двигайте.
6. Tag-workflow повторит acceptance, соберёт пакеты и опубликует их через
   стандартный GitHub Actions `GITHUB_TOKEN` с `packages:write`.
7. После публикации workflow скачает настоящий пакет в отдельный consumer
   без исходников инструмента и сверит hash скачанного JAR.
8. Передайте пользователям номер версии, ссылку на успешный workflow и ограничения.

Успех одного acceptance ещё не доказывает успех publish/download.
При частично неудачной публикации не перезаписывайте вышедшую версию:
сохраните диагностику, выберите новый номер для исправления.

Авторизация публикации передаётся только через environment.
Отдельный постоянный write-token для CI не нужен.
Из локальной разработки автоматически ничего не публикуется.
Перед upload проверяется отсутствие уже существующего POM; CI выпускает
версии последовательно в рамках одного ref. Сторонние publisher не должны
параллельно публиковать тот же номер: HEAD-проверка не транзакционна.

## Необязательно: как повторить проверку GitHub на компьютере

Только для этого сценария нужны Python 3, JDK 21 и Gradle 9.4.1 в PATH. На macOS/Linux из корня репозитория:

```sh
python3 ci/acceptance.py --work-dir "$(mktemp -d)/acceptance" --gradle "$(command -v gradle)"
```

Скрипт создаёт отдельный тестовый проект, устанавливает в него пакет, обновляет и откатывает версию. Приложение для этого не нужно.

## Проверки и ограничения

Acceptance проверяет marker/implementation, вложенные rules/configs,
новый bytecode при обновлении, откат, форматирование и KSP producer controls.
Consumer проверяет настоящее скачивание из GitHub Packages и offline-повтор.

Ни тот ни другой тест не заменяет проверку Android Studio UI, приложения,
профиля командой и совместимости Parcelize. Не ослабляйте analysis health,
чтобы получить зелёный отчёт.
