# Проверка секретов

9 декабря 2026 года проверил `only1l/devops-temperature-api-team`. Для тега `v1.0.0` и `main` исходной ревизией была `57a0ad8`, для ветки `demo/ci-regression` — `f55ffbd`.

| Что проверил | Результат |
| --- | --- |
| История всех локальных и полученных с GitHub веток и тегов | Gitleaks 8.24.3, стандартные правила, 0 находок |
| Рабочие файлы на ревизии релиза | Gitleaks 8.24.3, 0 находок |
| Файлы отчёта после добавления вывода Docker | Три совпадения стандартного правила `generic-api-key` разобраны ниже. С конфигурацией проекта — 0 находок |
| Исключённые файлы под контролем Git | `git ls-files -ci --exclude-standard` вернул пустой список |
| Настройки GitHub Actions | GitHub REST API для этого репозитория вернул `total_count: 0` для `actions/secrets` и `environments` |

Проверку истории удобно повторить в полном клоне репозитория.

```sh
git fetch origin --tags
gitleaks git --redact --log-opts=--all .
gitleaks dir --redact .
git ls-files -ci --exclude-standard
git check-ignore -v .env .env.production private.key certificate.pem config.p12 .secrets/item
```

Последняя команда выводит правило для каждого из перечисленных путей. Шаблоны для локальной конфигурации и ключей находятся в [.gitignore](../.gitignore).

В `compose.txt` и `restore.json` сканер отметил тег образа `sha-57a0ad8…`. В выводе `docker image ls` совпадение пришлось на идентификатор образа `0df6c2…`. Оба значения публичны и сверены с метаданными релиза. В конфигурации сохранены стандартные правила. Исключения применяются только к двум точным значениям в трёх указанных файлах. [Конфигурация Gitleaks](../.gitleaks.toml) · [Результат `docker load`](release-local/restore.json)

На вкладке **Secrets** пусты оба списка. Имя репозитория в кадр не попало, поэтому область проверки дополнительно подтверждена запросами GitHub API к `/repos/only1l/devops-temperature-api-team/actions/secrets` и `/repos/only1l/devops-temperature-api-team/environments`.

![Пустые списки Environment secrets и Repository secrets на вкладке Secrets](github-actions-secrets.png)
