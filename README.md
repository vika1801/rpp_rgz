# Сертификация продукции

[![Certification CI](https://github.com/vika1801/rpp_rgz/actions/workflows/pipeline.yml/badge.svg?branch=main)](https://github.com/vika1801/rpp_rgz/actions/workflows/pipeline.yml)

РГЗ по дисциплине «Разработка программных приложений». Вариант 32.

Приложение позволяет регистрировать заявки на сертификацию, записывать результаты проверок и отслеживать историю каждой заявки.

## Запуск в GitHub Codespaces


```bash
read -rsp "Пароль PostgreSQL: " POSTGRES_PASSWORD
echo
export POSTGRES_PASSWORD
docker compose up -d --build
docker compose ps -a
```

Когда у сервисов `db` и `app` появится статус `healthy`, откройте порт `8000` на вкладке «Порты». Добавьте к адресу `/docs` для работы с API через Swagger UI или `/health` для проверки подключения к базе данных.

## Остановка

```bash
docker compose down
```
python -m pytest -q
~~~
