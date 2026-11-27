# Что проверяет пакетный CI

Workflow: [quality-packages.yml](../.github/workflows/quality-packages.yml).

Версия0.8.0-pilot.1: [acceptance, publish и реальное скачивание прошли](https://github.com/vikim-nur/android-quality-plugin/actions/runs/45955679107).
Это проверка CI-авторизации, не личного read-token разработчика и не UI Studio.
Дополнительно0.8.0-pilot.1 скачан и установлен наmacOS с личнымPATclassic:
новыйGradlecache, триJVM-модуля иofflineповтор прошли. StudioUI этим не проверена.

## Acceptance — без внешней публикации

`acceptance.py` собирает implementation и marker в собственный файловый Maven.
Synthetic consumer подключает плагин по ID/version, без исходников/подмодуля.
Проверяются новый rule bytecode при v1→v2, точный откат v1,
вложенные конфиги/JAR, сохранность consumer sources и отказ upload без token/tag.

Сохранены функциональные проверки KSP2.3.12, cold/warm producer, binary output,
missing required/neighbor, failed/disabled/skipped producer.
Форматирование проверяется отдельно; чужой build-logic не изменяется.
Его includeBuild относится к посторонней сборке приложения, не к установке плагина.
Старый Git-delivery harness удалён.

Локальный запуск:

```sh
python3 ci/acceptance.py --work-dir /НОВЫЙ/ПУТЬ --gradle /ПУТЬ/К/gradle
```

Нужны Python3/JDK21/Gradle9.4.1. `--offline` предназначен только для уже
заполненного dependency cache; по умолчанию публичные зависимости скачиваются.
Временный каталог приложения использовать нельзя.

## Publish и реальное скачивание

Запускаются только для новых `v0.8.*` тегов после acceptance.
Используется ephemeral GITHUB_TOKEN с packages:write.
Публикуются оба Maven-пакета. `consume.py` создаёт отдельный проект и Gradle cache,
скачивает настоящий пакет, сверяет JAR с опубликованной сборкой,
запускает проверки трёх synthetic-модулей и повторяет их offline.

Artifacts содержат только synthetic JSON/log/XML/health, не токены/кэши/JAR
или исходники приложения. CI не переносит Saima и не изменяет её корпоративный pipeline.
Успех package workflow не означает готовность Parcelize, Studio UI или rollout.
