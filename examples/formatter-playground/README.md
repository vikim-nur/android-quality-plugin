# Попробовать форматирование за пять минут

Это учебный проект: можно спокойно испортить оформление и посмотреть, как его исправит плагин. Скачайте репозиторий плагина целиком и откройте в Android Studio папку `examples/formatter-playground`.
Нужен JDK 21 и доступ к публичным Gradle/Maven-зависимостям для первой сборки.
Android SDK и доступ к приватным пакетам не нужны: именно этот учебный проект
берёт плагин из соседних исходников, чтобы можно было испытывать новые правила.

1. После Gradle Sync откройте `src/main/kotlin/Playground.kt`. Файл намеренно
   не отформатирован. В терминале **из этой папки** выполните:
   ```sh
   ./gradlew qualityFormatCheck --no-configuration-cache
   ./gradlew qualityDetekt --no-configuration-cache
   ```
   Первая команда ожидаемо завершится ошибкой: посмотрите имя файла, строку и
   ID правила в выводе. Вторая найдёт комментарий `TODO`. В пилоте замечания
   Detekt сами по себе не делают сборку красной; XML: `build/reports/quality/detekt.xml`.
2. Нажмите **Code → Reformat Code** без выделения, сохраните файл и посмотрите
   `git diff -- src/main/kotlin/Playground.kt`. Повторите `qualityFormatCheck`:
   так видно, какие замечания остались после встроенного форматтера.
3. Выполните `./gradlew qualityFormat --no-configuration-cache` и снова посмотрите
   что изменилось (`git diff -- src/main/kotlin`). Повторите первую проверку: теперь `qualityFormatCheck` проходит; замечания Detekt форматтер не исправляет.
4. Когда есть свои изменения, попробуйте `qualityFormatCheckChanged` и
   `qualityFormatChanged` вместо общих задач. На чистом клоне обе пропускают
   запуск: намеренные ошибки уже закоммичены, поэтому для первого запуска используется **общая** проверка.

На Windows замените `./gradlew` на `.\gradlew.bat`. Чтобы повторить с начала,
если все свои правки в учебном файле можно отбросить:
`git restore -- src/main/kotlin/Playground.kt`.

## Архитектура и Detekt на том же файле

В конце `Playground.kt` рядом расположены проблемные и допустимые примеры.
Запустите `./gradlew qualityArchitecture --no-configuration-cache`: проверьте четыре
параметра экрана и тип результата `card()`. Сравните с `CallbackScreen` и `value()`.
Отчёт: `build/reports/quality/architecture.xml`. Для `qualityDetekt` ищите
`TODO`-комментарий, `TODO()`, публичный Preview и `GlobalScope.launch`.
В `support/` только минимальные типы для компиляции — открывать их не нужно.

Для одного учебного файла: `./gradlew qualityDetektAll --path=src/main/kotlin/Playground.kt`. [Другие команды](../../docs/COMMANDS.ru.md).
