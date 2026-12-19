# Сертификация продукции

РГЗ по разработке программных приложений, вариант 32. Разделы III–VIII.

## Запуск

Включите Docker Desktop с Linux-контейнерами. В корне проекта создайте локальный файл `.env` с одной строкой `POSTGRES_PASSWORD=ваш_пароль`. Замените значение после знака равенства своим паролем. При повторном запуске с тем же томом используйте прежний пароль. Файл `.env` исключён из Git и сборки.

Выполните в PowerShell из папки, где лежит `compose.yaml`:

~~~powershell
docker compose up -d --build
docker compose ps -a
~~~

Сначала PostgreSQL 16 в сервисе db проходит проверку готовности. Затем migrate создаёт таблицы и завершается с кодом 0. После этого запускается app.

- [Swagger UI](http://localhost:8000/docs)
- [Проверка связи с базой](http://localhost:8000/health)

При исправном подключении ответ содержит `{"status":"ok","db":"ok"}`. Для остановки выполните `docker compose down`. Заявки и их история сохраняются в именованном томе.

## Пример в Swagger UI

Откройте POST /api/v1/certification-requests, нажмите Try it out, укажите X-Role = applicant и X-Actor = Anna. В поле Request body вставьте:

~~~json
{
  "applicant_name": "ООО Пример",
  "product_name": "Насос",
  "manufacturer": "Завод",
  "batch_number": "A-21"
}
~~~

Нажмите Execute. Скопируйте поле id из ответа 201. Для каждой следующей строки используйте POST /api/v1/certification-requests/{id}/actions/{action} с этим id. В X-Actor укажите имя исполнителя латиницей.

| action | X-Role | Тело запроса | Статус после действия |
|---|---|---|---|
| submit | applicant | `{"document_count":3}` | review |
| approve | authority | `{}` | testing |
| record_lab | laboratory | `{"lab_passed":true}` | testing |
| record_expert | expert | `{"expert_passed":true}` | decision |
| approve | authority | `{}` | certified |

При подаче одного или двух документов выполните return_draft от authority и повторите submit с исправленным числом документов. При отрицательном результате любой проверки после получения обоих заключений выполните refuse от authority. Для закрытия по сроку вызовите expire от system в draft. Сигнал о пяти сутках моделируется вручную. К каждому действию можно добавить поле comment.

В GET /api/v1/certification-requests/{id}/actions укажите X-Role. Список учитывает статус и роль до проверки условий. GET /api/v1/certification-requests/{id}/history показывает историю от создания до последнего действия. Для списка заявок можно передать несколько status, даты created_from и created_to с часовым поясом, manufacturer, limit от 1 до 100 и offset.

## Тесты

Для тестов используется отдельная база в проекте Compose rpp32test. В PowerShell из корня проекта выполните:

~~~powershell
docker compose -p rpp32test build migrate
docker compose -p rpp32test run --rm migrate
docker compose -p rpp32test run --rm -v "${PWD}:/src:ro" -w /src -e PYTHONPATH=/tmp/testlibs migrate sh -c "python -m pip install --target /tmp/testlibs -r requirements-dev.txt && python -m pytest -q -p no:cacheprovider"
docker compose -p rpp32test down
~~~

В среде Python 3.12 с отдельной PostgreSQL 16 можно запустить тесты напрямую. Укажите переменные POSTGRES_HOST, POSTGRES_PORT, POSTGRES_USER, POSTGRES_DB и POSTGRES_PASSWORD для тестовой БД. Пользователю БД нужны права для создания таблиц.

~~~powershell
python -m pip install -r requirements-dev.txt
python -m scripts.create_schema
python -m pytest -q
~~~

## CI/CD

Настроено параллельное выполнение стадий lint, test и build с кэшированием зависимостей pip.
