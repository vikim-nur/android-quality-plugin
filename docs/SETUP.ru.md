# Как впервые подключить плагин к приложению

Если плагин уже подключён, нужен только шаг 1 и Gradle Sync. Для запуска Gradle используйте JDK 21 и Gradle Wrapper приложения. На Saima проверена версия Gradle 9.6.1.

### 1. Один раз настройте доступ на своём компьютере

Приглашение в публичный репозиторий не нужно. Но для скачивания через GitHub Packages Gradle нужен **ваш личный токен GitHub**. Он работает как пароль только для скачивания. Вход в браузере эту настройку не заменяет.

**Создайте токен.** Войдите в свой GitHub → [Tokens (classic)](https://github.com/settings/tokens) → **Generate new token → Generate new token (classic)**. Если GitHub попросит пароль или код подтверждения, подтвердите вход. В поле **Note** напишите `Android Gradle download`, в **Expiration** выберите срок по правилам команды. Из списка прав отметьте только **`read:packages`**. Нажмите **Generate token** внизу и сразу скопируйте значение: повторно GitHub его не покажет.

**Куда вставить? Не в проект.** Нужен личный файл `gradle.properties` в домашней папке компьютера. Не путайте его с `local.properties` и `gradle.properties` рядом с `gradlew` — туда токен не пишем.

- **macOS:** в Finder нажмите `⌘⇧G`, введите `~/.gradle` и нажмите Enter. Откройте `gradle.properties` текстовым редактором.
- **Windows:** в адресной строке Проводника введите `%USERPROFILE%\.gradle`. Откройте `gradle.properties` в Блокноте.
- **Linux:** откройте `~/.gradle/gradle.properties` в текстовом редакторе.

Если папки `.gradle` или файла нет, создайте их. Имя файла — ровно `gradle.properties`, без `.txt`. Если вы специально меняли `GRADLE_USER_HOME`, используйте эту папку вместо `~/.gradle`. Добавьте две строки в конец файла, заменив примеры своими значениями, без кавычек:

```properties
githubPackagesUser=ВАШ_GITHUB_ЛОГИН
githubPackagesToken=ВАШ_ТОКЕН_С_READ_PACKAGES
```

Сохраните файл. Если проект уже подключён, нажмите **Sync Now** в Android Studio — на этом всё. Повторять для каждого проекта не нужно. Когда токен истечёт, создайте новый и замените только значение `githubPackagesToken`. Не отправляйте его в чат или в Git.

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
    id("kg.nur.quality") version "0.8.0-pilot.5"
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
