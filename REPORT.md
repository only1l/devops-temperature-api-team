# Отчёт по DevOps-проекту «Перевод температур»

Выпуск `v1.0.0` собран из коммита `57a0ad8`. Сервис переводит температуру между °C, °F и K. API написан на стандартной библиотеке Python. На локальном стенде Docker Compose запускает три контейнера. Клиент обращается к API, Prometheus опрашивает `/metrics` каждые пять секунд, Grafana читает метрики из Prometheus. [Исходники выпуска](https://github.com/only1l/devops-temperature-api-team/tree/v1.0.0)

## Где проверить требования

| № | Что проверить | Подтверждение |
|---:|---|---|
| 1 | Публичный Git-репозиторий и история изменений | [Репозиторий](https://github.com/only1l/devops-temperature-api-team) · [История слияний](https://github.com/only1l/devops-temperature-api-team/pulls?q=is%3Apr+is%3Amerged) |
| 2 | Защита от случайной публикации секретов | [Правила для локальных файлов и ключей](.gitignore) · [Проверка истории Git и настроек GitHub Actions](evidence/security.md) · [Снимок Settings → Actions secrets](evidence/github-actions-secrets.png) |
| 3 | Инструкция по запуску | [Запуск на Python](README.md#запуск-на-python) · [Запуск в Docker Compose](README.md#запуск-в-docker-compose) |
| 4 | Работоспособность и перевод температуры | [Команды curl и ожидаемые ответы](README.md#проверка-контейнера) · [Ответ `/health` в CI](evidence/release-ci/health.json) · [Ответ `/api/convert` в CI](evidence/release-ci/convert.json) |
| 5 | CI при push и pull request | [Workflow](.github/workflows/ci.yml) · [Успешный PR с мониторингом](https://github.com/only1l/devops-temperature-api-team/actions/runs/48080863813) · [Успешный push в main](https://github.com/only1l/devops-temperature-api-team/actions/runs/48083017442) · [Ошибка тестов](https://github.com/only1l/devops-temperature-api-team/actions/runs/48377122990) |
| 6 | Статический анализ Ruff | [Конфигурация правил](pyproject.toml) · [Шаг Run Ruff на Python 3.11](https://github.com/only1l/devops-temperature-api-team/actions/runs/48376969568/job/148564245513) |
| 7 | Запуск командой `docker compose up -d` | [Конфигурация Compose](docker-compose.yml) · [Dockerfile](Dockerfile) · [Команды запуска и остановки](README.md#запуск-в-docker-compose) · [Три контейнера в релизном CI](evidence/release-ci/compose.txt) |
| 8 | Версия образа и восстановление | [Релиз с образом и SHA256SUMS](https://github.com/only1l/devops-temperature-api-team/releases/tag/v1.0.0) · [Теги после локального `docker load`](evidence/release-local/docker-images.txt) · [SHA-256 и ответы загруженного образа](evidence/release-local/restore.json) |
| 9 | Сбор метрик и работа Grafana | [Цель Prometheus](monitoring/prometheus.yml) · [Шесть панелей Grafana](monitoring/grafana/dashboards/temperature-api.json) · [Ответы на запросы дашборда](evidence/release-ci/monitoring.json) · [Живой дашборд после запуска](http://127.0.0.1:3000/d/temperature-api/temperature-api) |
| 10 | Нагрузочное тестирование и время ответа | [Сценарий нагрузки](tools/load_test.py) · [Результаты по сценариям](#нагрузка-на-релизную-сборку) · [Исходные измерения](evidence/release-ci/load.json) |

## Автоматические проверки

GitHub Actions устанавливает зависимости, выполняет `pip check` и `compileall`, запускает Ruff и 12 тестов на Python 3.11 и 3.13. Тесты охватывают формулы перевода, некорректный ввод, HTTP-коды и метрики. Обе версии Python прошли проверки. Затем CI собрал Docker-образ, запустил сервисы через Compose, проверил API под нагрузкой и восстановил образ из архива в новом контейнере. [CI выпуска v1.0.0](https://github.com/only1l/devops-temperature-api-team/actions/runs/48376969568)

В демонстрационной ветке `demo/ci-regression` смещение в формуле перевода в °F изменено с 32 на 31. Перевод 20 °C дал 67 °F при ожидаемых 68 °F. Ruff прошёл, а проверка результата на Python 3.13 завершилась ошибкой. GitHub Actions пропустил сборку образа. [Журнал проверки](https://github.com/only1l/devops-temperature-api-team/actions/runs/48377122990/job/148564786534) · [Изменение формулы](https://github.com/only1l/devops-temperature-api-team/commit/f55ffbdd1adfde5dbe8bafa07df9f7d8bbc78526)

## Нагрузка на релизную сборку

На Linux-раннере GitHub Actions генератор подавал 10 запросов/с в течение 30 секунд. Четыре рабочих потока проверяли код HTTP и поля JSON каждого ответа. Клиентский p95 — время, за которое завершились 95 % запросов соответствующего сценария. [Измерения клиента](evidence/release-ci/load.json)

| Сценарий | HTTP | Запросы | Неожиданные ответы | p95 клиента, мс |
|---|---:|---:|---:|---:|
| Перевод 20 °C в 68 °F | 200 | 180 | 0 | 1,474 |
| Проверка `/health` | 200 | 90 | 0 | 1,478 |
| Строка `bad` вместо числа | 400 | 30 | 0 | 1,478 |
| **Всего** | | **300** | **0** | **1,474** |

Фактическая интенсивность составила 10 запросов/с, пропусков из-за занятости потоков — 0. За время теста счётчики API выросли на 270 ответов HTTP 200 и 30 ответов HTTP 400. Все 30 ответов HTTP 400 пришлись на запросы с заведомо неверным значением. [Счётчики и ответы по сценариям](evidence/release-ci/load.json)

После нагрузки Prometheus показал `up = 1`. Через Grafana все семь запросов шести панелей вернули данные. В последней точке Prometheus видел 283 запроса и 28 ответов с ошибкой. Опрос идёт раз в пять секунд, поэтому последняя точка может отставать от итоговых счётчиков API. Серверный p95 за минутное окно составил около 0,095 мс. Приложение измеряет обработку до отправки ответа, а клиент также учитывает установку соединения, чтение и проверку JSON. [Снимок метрик](evidence/release-ci/monitoring.json)

Следующий этап командной проверки — 60 секунд нагрузки на образ, загруженный из GitHub Release, и снимок Grafana за интервал этого замера. Этот прогон выполняет `vache4ogan` в отдельном PR с результатами.

## Как повторить демонстрацию

1. Откройте изменения в [PR № 4](https://github.com/only1l/devops-temperature-api-team/pull/4) и [проверки после слияния](https://github.com/only1l/devops-temperature-api-team/actions/runs/48083017442). В задании `integration` видны сборка, запуск и проверка восстановления образа.
2. Для проверки готового образа скачайте два файла из [релиза v1.0.0](https://github.com/only1l/devops-temperature-api-team/releases/tag/v1.0.0) в один каталог. В Linux выполните команды ниже. В PowerShell контрольную сумму выводит `Get-FileHash .\temperature-api-team-v1.0.0-linux-amd64.tar.gz`.

   ```sh
   sha256sum -c SHA256SUMS
   docker load -i temperature-api-team-v1.0.0-linux-amd64.tar.gz
   docker image ls temperature-api-team
   docker run --rm -d --name team-release-check -p 127.0.0.1:18081:8000 temperature-api-team:v1.0.0
   curl --retry 10 --retry-connrefused --retry-delay 1 -i http://127.0.0.1:18081/health
   docker stop team-release-check
   ```

   Среди тегов образа должны появиться `v1.0.0` и `sha-57a0ad800aab950b338a38f962bcd27a99ce7bf7`. После старта контейнера `/health` возвращает HTTP 200 и версию `1.0.0`. [Ответ после восстановления в CI](evidence/release-ci/restore-health.json)
3. Для проверки стенда откройте каталог исходников выпуска и выполните `docker compose up -d`. Когда у API в `docker compose ps` появится статус `healthy`, выполните [примеры curl из README](README.md#проверка-контейнера).
4. Выполните `python tools/load_test.py --seconds 60 --rate 10 --workers 4 --output dist/load.json`, затем `python tools/verify_monitoring.py`. Откройте [цель Prometheus](http://127.0.0.1:9090/targets) и [дашборд Grafana](http://127.0.0.1:3000/d/temperature-api/temperature-api). Для остановки стенда выполните `docker compose down`.

Если Docker сообщает, что порт уже занят, задайте `API_PORT`, `PROMETHEUS_PORT` и `GRAFANA_PORT` в локальном `.env` и используйте выбранные порты при проверке. После запуска для расчёта p95 дайте Prometheus собрать несколько значений под нагрузкой. [Инструкция по портам и проверке метрик](monitoring/README.md)

## Источник и вклад участников

За основу взят учебный Temperature API. Из него перенесены обработчик, метрики, тесты, Dockerfile, конфигурация мониторинга и сценарий нагрузки. В командном репозитории эти части прошли отдельные pull requests. [Исходный проект на момент переноса](https://github.com/only1l/devops-temperature-api/tree/2d78f44327f3ae37766a20a47d4efcc10b041f28)

| Участник | Изменения в командном репозитории |
|---|---|
| `only1l` | Добавил API, настроил локальную привязку и матрицу Python, затем автоматизировал сборку, проверку и восстановление образа. Подготовил выпуск и демонстрацию отказа CI. [PR № 1](https://github.com/only1l/devops-temperature-api-team/pull/1) · [PR № 3](https://github.com/only1l/devops-temperature-api-team/pull/3) |
| `vache4ogan` | Подключил запуск через Docker Compose, добавил команды проверки HTTP, затем подключил Prometheus, Grafana, генератор нагрузки и проверку запросов панелей. [PR № 2](https://github.com/only1l/devops-temperature-api-team/pull/2) · [PR № 4](https://github.com/only1l/devops-temperature-api-team/pull/4) |
