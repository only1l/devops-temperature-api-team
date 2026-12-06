# Перевод температур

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

GitHub Actions выполняет эти проверки при push в `main` и в pull request с целевой веткой `main`. Ошибка теста или замечание Ruff приводят к неуспешному завершению задания. [Конфигурация CI](.github/workflows/ci.yml) · [История проверок](https://github.com/only1l/devops-temperature-api-team/actions)
