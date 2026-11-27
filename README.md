# Общие проверки Android-кода

Один Gradle-плагин подключает **ktlint, Detekt, Compose Rules, наши правила и настройки**.
Готовые пакеты хранятся в **GitHub Packages этого репозитория**.
Gradle скачивает их при Sync. Исходники плагина в приложение добавлять не нужно.

> Опубликованная пакетная версия: **`0.8.0-pilot.1`**.
> [Успешный выпуск и настоящее скачивание/установка](https://github.com/vikim-nur/android-quality-plugin/actions/runs/45955679107):
> JAR сверён с опубликованной сборкой, три тестовых модуля проверены, offline-повтор прошёл.
> Такое же скачивание и запуск проверены локально на macOS с личным read-token,
> новым Gradle cache и повторным запуском без сети.
> Старые теги `0.7.x` относятся к прежнему эксперименту и не являются Maven-пакетами.

## Подключить к приложению — один раз на проект

Нужны доступ к приватному репозиторию/пакетам и JDK21 для Gradle.
Сценарий проверяется на Gradle9.4.1; не обновляйте AGP/Kotlin приложения вслепую.
Начинайте в отдельной ветке с чистыми или сохранёнными изменениями.

### 1. Один раз настройте доступ на своём компьютере

Входа в Git через Android Studio недостаточно: Maven-пакеты используют отдельную
авторизацию. Нужен **GitHub personal access token (classic)** с `read:packages`.
Аккаунт должен иметь доступ к этому приватному репозиторию и пакетам.
Если у команды есть утверждённый способ хранения credentials, используйте его.

В **пользовательский** файл `~/.gradle/gradle.properties` добавьте:

```properties
githubPackagesUser=ВАШ_GITHUB_ЛОГИН
githubPackagesToken=ВАШ_ТОКЕН_С_READ_PACKAGES
```

Это файл на вашем компьютере, **не `gradle.properties` внутри приложения**.
Не отправляйте токен в чат и не добавляйте в Git.
Файл содержит секрет — ограничьте доступ к нему своим пользователем.
На Windows пользовательская папка Gradle обычно `%USERPROFILE%\.gradle`.
Создавать токен с правами публикации разработчику приложения не требуется.

### 2. Добавьте репозиторий в `settings.gradle.kts`

В существующий `pluginManagement.repositories` добавьте блок `maven`:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://maven.pkg.github.com/vikim-nur/android-quality-plugin")
            content { includeGroup("kg.nur.quality") }
            credentials {
                username = providers.gradleProperty("githubPackagesUser").orNull
                password = providers.gradleProperty("githubPackagesToken").orNull
            }
        }
        // Существующие репозитории не удаляйте.
        gradlePluginPortal()
        mavenCentral()
    }
}
```

Не создавайте второй `pluginManagement`. Если его нет, добавьте в начало файла.
Для внешних инструментов `mavenCentral()` также должен быть доступен
**корневому проекту** в обычных dependency repositories.

### 3. Включите плагин в корневом `build.gradle.kts`

В существующий блок `plugins`:

```kotlin
plugins {
    id("kg.nur.quality") version "0.8.0-pilot.1"
}
```

Без `apply false`. Только в корне — не повторяйте в `app` и остальных модулях.
**Не нужны Git-подмодуль, `includeBuild`, ручное скачивание или сборка JAR.**

### 4. Проверьте существующие конфиги ДО первого Sync

Плагин создаёт управляемые конфиги и копии правил. Если в приложении уже есть
`.editorconfig`, `ktlint-plugins.properties`, `.quality` или `.idea/ktlint-plugin.xml`,
сначала согласуйте их с плагином. **Не удаляйте командный `.editorconfig`.**
Конфликт специально останавливает подключение, а не перезаписывает настройки.

Для нового подключения без существующих управляемых файлов добавьте в `.gitignore`:

```gitignore
/.quality/
/ktlint-plugins.properties
/.editorconfig
/.idea/ktlint-plugin.xml
```

Если файлы уже отслеживаются Git, `.gitignore` не снимает их с учёта.
Для такого проекта сначала нужна согласованная миграция — см.
[разбор конфликтов](docs/TROUBLESHOOTING.ru.md).

### 5. Нажмите Gradle Sync и запустите проверку

```sh
./gradlew qualityFormatCheck --no-configuration-cache
./gradlew qualityDetekt --no-configuration-cache
./gradlew qualityArchitecture --no-configuration-cache
```

На Windows используйте `.\gradlew.bat`.
Gradle сам скачивает плагин и официальные зависимости инструментов.
Отчёты находятся в `build/reports/quality/` корня и модулей.

`qualityFormatCheck` проверяет оформление, `qualityDetekt` запускает проверки
без анализа типов, `qualityArchitecture` — наши архитектурные правила с типами.
`qualityCheck` объединяет эти команды. **Код меняет только явная `qualityFormat`.**
Обычный Sync/build сам проверки и форматирование не запускает.

## Что делают остальные разработчики

Получают изменения приложения обычным `git pull`, один раз настраивают личный
доступ по шагу1 и делают Sync. Повторять шаги2–4 каждому не нужно — они уже в Git.
Никаких дополнительных команд `git submodule update` нет.

## Как обновить и откатить

Поменяйте только номер версии в `id("kg.nur.quality") version "..."`, сделайте
Sync и запустите проверки. Для отката верните предыдущую опубликованную версию.
Правила, конфиги и версии движков меняются одним комплектом.
[Подробнее](docs/UPDATES.ru.md).

## Ограничения пилота

- Пакетная поставка не означает, что все варианты Android/Kotlin уже поддержаны.
- Пакет0.8.0-pilot.1 также проверен в отдельной копии Saima:24/25 production-модулей; оставшийся блокер —
  standalone-анализ Detekt не учитывает генерацию Parcelize.
- Готовый пакет эту проблему не исправляет. Модуль с ошибкой анализа не считается чистым.
- Проверки оформления и синтаксиса на Saima тоже запущены без изменения исходников.
  Найденные замечания в существующем коде и ненулевой exit `qualityFormatCheck`
  не являются ошибкой установки плагина.
- CLI-проверка не подтверждает работу интерфейса Android Studio.
- Скачивание проверено в GitHub CI с его GITHUB_TOKEN и на macOS с личным PAT classic.
  Каждому разработчику всё равно нужен собственный настроенный read-доступ по шагу1.
- Корпоративный CI приложения, рабочие исходники и настройки коллег автоматически не меняются.

[Как выпускается плагин](docs/MAINTAINERS.ru.md) ·
[Ошибки подключения](docs/TROUBLESHOOTING.ru.md) ·
[Что проверяет CI](ci/README.md)
