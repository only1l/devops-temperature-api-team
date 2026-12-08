# Мониторинг Temperature API

Prometheus опрашивает `api:8000/metrics` каждые 5 секунд. Grafana использует этот источник и загружает дашборд **Temperature API** при запуске. Конфигурацию, дашборд и сценарий нагрузки мы взяли из [исходного учебного проекта](https://github.com/only1l/devops-temperature-api/tree/2d78f44327f3ae37766a20a47d4efcc10b041f28).

## Запуск стенда

Выполните из корня репозитория на компьютере с Docker Compose v2 и Python 3.11 или новее.

```sh
docker compose up -d
docker compose ps
```

У контейнера `api` дождитесь статуса `healthy`. На [странице Targets](http://127.0.0.1:9090/targets) появится задание `temperature-api` со статусом `UP`. [Дашборд](http://127.0.0.1:3000/d/temperature-api/temperature-api) доступен локально с правами просмотра.

## Проверка метрик под нагрузкой

```sh
python tools/load_test.py --seconds 60 --rate 10 --workers 4 --output dist/load.json
python tools/verify_monitoring.py
```

При таком запуске генератор планирует 600 запросов. Из них 360 переводят 20 °C в 68 °F, 180 обращаются к `/health`, а 60 передают ошибочное значение и должны вернуть HTTP 400. В JSON проверьте `requests`, `unexpected`, `skipped_busy` и `latency_ms.p95`. Предварительный запрос для прогрева учитывается в метриках API отдельно от замера.

Выполните вторую команду сразу после нагрузки. Она проверит `target_up` и выражения PromQL, которые использует Grafana. На шести панелях доступны общее число запросов, ошибки HTTP, серверный p95, доступность, интенсивность по кодам HTTP и график серверных задержек p50/p95. Серверный таймер измеряет время обработки до отправки ответа. Клиент дополнительно измеряет установку соединения, передачу и проверку JSON.

## Если порты заняты

В локальном файле `.env` рядом с `docker-compose.yml` можно задать свободные порты по следующему образцу.

```dotenv
API_PORT=18000
PROMETHEUS_PORT=19090
GRAFANA_PORT=13000
```

Повторите `docker compose up -d` и обновите порты в ссылках на Targets и Grafana. Укажите выбранные порты в командах проверки.

```sh
python tools/load_test.py --port 18000 --seconds 60 --rate 10 --workers 4 --output dist/load.json
python tools/verify_monitoring.py --prometheus-port 19090 --grafana-port 13000
```

Для остановки используйте `docker compose down`. История метрик останется в томе Prometheus.
