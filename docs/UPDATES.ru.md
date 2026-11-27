# Обновить или откатить комплект

[Вернуться к подключению](../README.md)

## Главное

У приложения **одна закреплённая версия папки `quality-tools`**.
В ней вместе закреплены плагин, правила, конфиги и версии движков.
Не надо обновлять ktlint/Detekt отдельно в каждом модуле.

Сама папка после изменения `main` у сопровождающего **не обновляется**.
Это защита от внезапных изменений проверок.

## Обновление приложения

Все команды выполняй **из корня приложения**, не внутри `quality-tools`.

### 1. Убедись, что внутри инструмента нет твоих правок

```sh
git status --short
git diff --cached --name-only
git -C quality-tools status --short
git -C quality-tools rev-parse HEAD
```

Запиши последний SHA — это точный номер прежнего состояния для отката.
Если внутри `quality-tools` есть изменения, не стирай их checkout/reset/clean:
сначала выясни, откуда они. Обычно разработчик приложения эту папку не редактирует.
Если в index уже подготовлены посторонние изменения, остановись: `git commit`
включает их тоже. Не снимай чужие изменения с учёта автоматически.
Если управляемые копии конфигов уже tracked, сначала согласуй режим владения:
эта инструкция использует неотслеживаемую генерацию, а не миграцию командных настроек.

### 2. Получи список опубликованных версий

```sh
git -C quality-tools fetch origin --tags
git -C quality-tools tag --list "v*"
```

Для каждой новой версии сопровождающий должен дать имя тега, commit и результат CI.
**На момент написания проверенная версия — `v0.7.0-pilot.2`.**

### 3. Выбери проверенную версию

```sh
git -C quality-tools checkout --detach v0.7.0-pilot.2
git -C quality-tools rev-parse HEAD
```

Команда выше выбирает текущую опубликованную версию — её можно использовать для тренировки
или восстановления. При настоящем следующем обновлении **замени только имя тега**
на реально опубликованное и проверенное сопровождающим. Не выдумывай `v…3` заранее.

Для `v0.7.0-pilot.2` ожидаемый SHA:

```text
8793b7ab09dd7c99fabaaa75e114658050f5f9ea
```

Если SHA не совпал с опубликованным сопровождающим — остановись до запуска Gradle.

### 4. Пересобери и проверь

```sh
./gradlew qualitySync --no-configuration-cache
./gradlew qualityDetekt --no-configuration-cache
./gradlew qualityArchitecture --no-configuration-cache
```

На Windows используй `.\gradlew.bat`.
Gradle сам пересоберёт изменившийся плагин/JAR и обновит управляемые конфиги.
При конфликте настроек остановись и смотри [разбор ошибок](TROUBLESHOOTING.ru.md);
не удаляй `.editorconfig` и манифест владения вслепую.

### 5. Запиши новую ссылку в приложение

```sh
git diff --submodule=log -- quality-tools
git add quality-tools
git diff --cached --stat
git diff --cached --submodule=log
git commit -m "Update shared quality tools"
```

В коммит приложения попадает **указатель на версию инструмента**, не исходники его JAR.
Если ты уже на этой версии, Git может сообщить `nothing to commit` — это нормально.
Отправка ветки и review — по обычным правилам вашего проекта.

## Что увидит коллега после pull

После получения коммита приложения:

```sh
git submodule update --init --recursive
./gradlew qualitySync --no-configuration-cache
```

Затем обычный Gradle Sync в Studio.
Без `git submodule update` папка может остаться на прежней версии, даже если основной pull прошёл.
Нужен личный Git-доступ к приватному репозиторию инструмента.

## Откат

Откат — **новый коммит приложения с прежним указателем**, а не удаление истории.

1. Возьми прежний SHA/проверенный тег, записанный перед обновлением.
2. Выполни те же шаги выбора версии, проверки и `git add quality-tools`.
3. Сделай новый коммит с понятным сообщением об откате.

Для восстановления опубликованной версии, например:

```sh
git -C quality-tools checkout --detach v0.7.0-pilot.2
./gradlew qualitySync --no-configuration-cache
./gradlew qualityArchitecture --no-configuration-cache
git add quality-tools
git diff --cached --stat
git diff --cached --submodule=log
git commit -m "Restore shared quality tools v0.7.0-pilot.2"
```

`git reset --hard`, `git clean` и перезапись тегов для этого не нужны.
Старые неактивные JAR могут оставаться в `.quality/rules` — используется ссылка нужной версии,
а не «самый свежий файл в папке». Руками выбирать/копировать их не надо.
