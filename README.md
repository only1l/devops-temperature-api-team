# Перевод температур

[Отчёт по заданию](REPORT.md) · [Релиз v1.0.0 и образ для Docker](https://github.com/only1l/devops-temperature-api-team/releases/tag/v1.0.0) · [Мониторинг и нагрузочный тест](monitoring/README.md)

В этом проекте мы собираем и проверяем REST-сервис перевода температур между градусами Цельсия, градусами Фаренгейта и кельвинами. За основу взят [учебный проект Temperature API](https://github.com/only1l/devops-temperature-api/tree/2d78f44327f3ae37766a20a47d4efcc10b041f28).

Каждую часть проекта добавляем в отдельной ветке. Изменения и результаты проверок доступны в [pull requests](https://github.com/only1l/devops-temperature-api-team/pulls?q=is%3Apr).

Обработчик запросов, метрики и набор тестов перенесены из исходного проекта. В командной версии при запуске из терминала сервис по умолчанию принимает только локальные подключения. В CI проверяем код на Python 3.11 и 3.13.

## Запуск на Python

Для работы сервиса достаточно стандартной библиотеки Python 3.11 или новее. Выполните в корне проекта команду `python -m app.server`. Для остановки нажмите Ctrl+C.

| Запрос | Ожидаемый результат |
| --- | --- |
| [GET /health](http://127.0.0.1:8000/health) | HTTP 200, статус `ok` и версия `1.0.0` |
| [GET /api/convert](http://127.0.0.1:8000/api/convert?value=20&from=c&to=f) | HTTP 200, в поле `result` возвращается `68.0` |
| [GET /metrics](http://127.0.0.1:8000/metrics) | Счётчик HTTP-ответов и гистограмма времени обработки в формате Prometheus |

Для перевода укажите число в параметре `value`, исходную и целевую шкалы в `from` и `to`. Допустимы `c`, `f` и `k`. Ошибочные параметры дают HTTP 400. Адрес, порт и версию задают переменные `HOST`, `PORT` и `APP_VERSION`. Если порт занят, задайте другой `PORT` и замените порт в адресах запросов.

## Проверка кода

Создайте окружение командой `python -m venv .venv`. Активируйте его через `.\.venv\Scripts\Activate.ps1` в PowerShell или `. .venv/bin/activate` в Linux и macOS. Затем выполните команды проверки.

```sh
python -m pip install -r requirements-dev.txt
python -m pip check
python -m compileall -q app tests
python -m ruff check .
python -m unittest discover -s tests -v
```

GitHub Actions выполняет эти проверки в pull request с целевой веткой `main`, при push в `main` и `demo/ci-regression`, а также для тегов `v*`. Ошибка теста или замечание Ruff останавливают сборку образа. [Конфигурация CI](.github/workflows/ci.yml) · [История проверок](https://github.com/only1l/devops-temperature-api-team/actions)

### Образ и результаты CI

После тестов задание `integration` собирает образ с тегом `sha-<SHA>`, запускает Compose и проверяет версию API и перевод 20 °C в 68 °F. SHA соответствует исходникам, которые проверил GitHub Actions. Для pull request это может быть временный коммит слияния. На стенде с мониторингом CI подаёт 10 запросов в секунду в течение 30 секунд и проверяет панели Grafana через Prometheus. Для push и тегов эта проверка обязательна. В pull request она включается, если файлы мониторинга или проверочные скрипты есть в целевой ветке либо в результате слияния.

CI сохраняет образ с двумя тегами, удаляет локальные теги на runner, загружает архив и запускает восстановленный образ. В разделе **Artifacts** успешного запуска можно скачать `temperature-api-team-<SHA>`. Архив хранится 30 дней. После распаковки выполните команды в каталоге с `SHA256SUMS` и `temperature-api-team.tar.gz`.

```sh
sha256sum -c SHA256SUMS
docker load -i temperature-api-team.tar.gz
docker run --rm -p 127.0.0.1:18081:8000 temperature-api-team:v1.0.0
```

В PowerShell для проверки суммы используйте `Get-FileHash .\temperature-api-team.tar.gz` и сравните результат с `SHA256SUMS`. После запуска откройте [проверку работоспособности восстановленного API](http://127.0.0.1:18081/health). В том же артефакте находятся результаты проверки API и, при запуске мониторинга, файлы `load.json` и `monitoring.json`.

## Запуск в Docker Compose

Мы взяли Dockerfile из [исходного проекта](https://github.com/only1l/devops-temperature-api). В командной версии Compose собирает образ `temperature-api-team:v1.0.0` и запускает сервис `api`. Для запуска нужны Docker с Linux-контейнерами и Docker Compose v2 или новее.

В корне репозитория выполните команды и дождитесь статуса `healthy`.

```sh
docker compose up -d
docker compose ps
```

Если установлен совместимый исполняемый файл `docker-compose`, команда запуска — `docker-compose up -d`. Для остановки выполните `docker compose down`.

Порт 8000 контейнера доступен на `127.0.0.1:8000`. Если порт занят, добавьте `API_PORT=18000` в локальный файл `.env` рядом с `docker-compose.yml`, повторите запуск и укажите порт 18000 в запросах ниже.

### Проверка контейнера

В Windows PowerShell используйте `curl.exe`. Ключ `-i` выводит код и заголовки HTTP перед телом ответа.

```sh
curl -i "http://127.0.0.1:8000/health"
curl -i "http://127.0.0.1:8000/api/convert?value=20&from=c&to=f"
curl -i "http://127.0.0.1:8000/api/convert?value=bad&from=c&to=f"
```

| Запрос | HTTP | Ожидаемое тело ответа |
| --- | ---: | --- |
| Проверка работоспособности | 200 | `{"status": "ok", "version": "1.0.0"}` |
| Перевод 20 °C в °F | 200 | `{"value": 20.0, "from": "c", "to": "f", "result": 68.0}` |
| Строка вместо числа | 400 | `{"error": "value must be a finite number"}` |

### Версия образа

Перед сборкой в окружении или в `.env` можно задать `IMAGE_TAG` для тега образа, `APP_VERSION` для версии в ответе `/health` и `VCS_REF` для ревизии исходников. В локальной сборке по умолчанию используются `v1.0.0`, `1.0.0` и `local`. Чтобы связать образ с конкретным коммитом, задайте `VCS_REF` равным выводу `git rev-parse HEAD` и выполните `docker compose up -d --build`. В образе появится метка `org.opencontainers.image.revision` с SHA коммита.
