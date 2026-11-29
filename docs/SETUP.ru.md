# Как впервые подключить плагин к приложению

Если плагин уже подключён, нужен только шаг 1 и Gradle Sync. Для запуска Gradle используйте JDK 21 и Gradle Wrapper приложения. На Saima проверена версия Gradle 9.6.1.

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
    id("kg.nur.quality") version "0.8.0-pilot.2"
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
[разбор конфликтов](TROUBLESHOOTING.ru.md).

### 5. Нажмите Sync Now в Android Studio

Gradle скачает плагин и установит правила. [Как проверить свои изменения](../README.md).
