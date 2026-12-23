# 🦆 Лента под нагрузкой: FastAPI, Next.js и nginx

Рабочее демо к двум задачам тестового на позицию Fullstack developer. Первая задача: персональная лента «Моя лента» с подписками на авторов и категории. Готовые ленты лежат в Redis, PostgreSQL остаётся источником правды. Вторая задача: публичные страницы, которые гостям отдаёт кэш nginx, медленные комментарии не задерживают страницу, а кнопка «Подписаться» работает до загрузки JS. <img src="docs/images/cover.webp" alt="Мопс и утка у доски с карточками постов и конвертами" width="100%">

📄 Ответы на вопросы задания: [ANSWERS.md](ANSWERS.md). 🌐 Демо: [feed.5.180.173.9.sslip.io](https://feed.5.180.173.9.sslip.io). 🧭 Решения и их цена: [DECISIONS.md](DECISIONS.md).

## 👀 Что посмотреть в демо за 2 минуты

1. 🗄️ **Кэш для гостей.** Запрос страницы поста дважды:
   ```bash
   curl -s -o /dev/null -D - https://feed.5.180.173.9.sslip.io/posts/1 | grep -i x-cache
   ```
   Первый ответ после истечения 60-секундной копии даёт `MISS`, следующие `HIT`. Такую страницу отдаёт nginx, Next.js и FastAPI запрос не получают.
2. 🐢 **Медленные комментарии.** У поста [№13](https://feed.5.180.173.9.sslip.io/posts/13) сервис комментариев всегда отвечает через 3 с. Сам пост приходит сразу, а вместо комментариев меньше чем через секунду появляется плашка «Комментарии загрузим позже». У остальных постов комментарии быстрые.
3. 🔘 **Подписка без JS.** На главной войти кнопкой «Анна», «Борис» или «Вера». В Chrome выключить JavaScript (DevTools, `Cmd+Shift+P`, Disable JavaScript), открыть автора, на которого пользователь ещё не подписан, например `/u/morning_run` для Анны, и нажать «Подписаться». Форма уходит обычным POST, после перезагрузки на странице «Вы подписаны».
4. 📰 **Лента.** После входа раздел «Моя лента». В ней вместе идут посты крупного автора «Мопс Бублик» (читаются при запросе), обычных авторов (разложены при публикации) и подписанной категории, каждый пост один раз.

## 🖼️ Как выглядит

| 🖥️ Главная | 🖥️ Моя лента |
|---|---|
| <img src="docs/images/screens/home-desktop.webp" alt="Главная, компьютер"> | <img src="docs/images/screens/feed-desktop.webp" alt="Лента, компьютер"> |
| 🖥️ Пост | 🖥️ Автор |
| <img src="docs/images/screens/post-desktop.webp" alt="Пост, компьютер"> | <img src="docs/images/screens/user-desktop.webp" alt="Автор, компьютер"> |
| 🐢 Пост №13 с медленными комментариями | |
| <img src="docs/images/screens/slow-comments-desktop.webp" alt="Плашка вместо медленных комментариев"> | |

| 📱 Главная | 📱 Пост |
|---|---|
| <img src="docs/images/screens/home-phone.webp" alt="Главная, телефон"> | <img src="docs/images/screens/post-phone.webp" alt="Пост, телефон"> |
| 📱 Автор | |
| <img src="docs/images/screens/user-phone.webp" alt="Автор, телефон"> | |

## 📊 Главные цифры

Сняты командой `make measure` на локальном стенде `docker compose` 23.12.2026. Сырые данные лежат в [`docs/measurements.json`](docs/measurements.json).

| Что мерили, 23.12.2026 | Медиана | p95 | Замеров |
|---|---|---|---|
| 🗄️ 100 одновременных гостей на странице поста, холодный кэш: запросов в бэкенд | 1 из 100 | | 100 |
| 🗄️ Ответ из прогретого кэша nginx | 6,3 мс | 7,0 мс | 100 |
| 🐢 HTML страницы поста в обход кэша при задержке комментариев 3 с | 7,7 мс | 9,4 мс | 20 |
| 🐢 Плашка вместо комментариев видна в браузере при задержке 3 с | 900 мс | 925 мс | 5 |
| 🐢 Ответ комментариев, когда предохранитель уже сработал | 3,5 мс | 4,3 мс | 10 |
| 🔘 Нажатие «Подписаться» до прихода скриптов: время до записи подписки | 88 мс | 94 мс | 5, записаны все 5 |
| 📰 `GET /api/feed` полной ленты одного читателя | 6,2 мс | 7,2 мс | 200 |
| 📰 Публикация поста: через сколько он виден в ленте подписчика | 504 мс | 520 мс | 10 |

Раннее нажатие мерил Playwright с процессором, замедленным в 6 раз, и скриптами, задержанными на 6 с. Почти все 504 мс до появления поста в ленте уходят на паузу опроса таблицы `outbox` в 0,5 с. Нагрузку в сотни запросов в секунду замеры не подают: это время одного запроса без очереди.

## 🚀 Запуск у себя

Нужен Docker с compose. Для `make test` ещё [uv](https://docs.astral.sh/uv/), для `make measure` ещё Node.js 22 и Chrome.

```bash
make up        # весь стенд на http://localhost:8080, демо-данные засеваются при старте
make test      # тесты бэкенда и сервиса комментариев на настоящих PostgreSQL и Redis в контейнерах
make measure   # замеры из таблицы выше на запущенном стенде, пишет docs/measurements.json
```

Браузерные тесты Playwright идут на запущенном стенде: `cd frontend && npx playwright test`. Линтеры и типы: `make lint` и `make typecheck`. Остановить стенд: `make down`.

## 🧰 Стек

Python и FastAPI заданы условием, Next.js и nginx названы во второй задаче. PostgreSQL и Redis выбраны под ленту, причины в [DECISIONS.md](DECISIONS.md). <img src="https://skillicons.dev/icons?i=py,fastapi,postgres,redis,nextjs,react,ts,nginx,docker&perline=9" alt="Иконки технологий проекта">

| Часть | На чём |
|---|---|
| 🐍 Бэкенд | Python 3.13 и FastAPI |
| 🗄️ Данные | PostgreSQL 17 через SQLAlchemy 2 async и Alembic |
| ⚡ Готовые ленты и очередь | Redis 7 и Redis Streams |
| 🖥️ Фронтенд | Next.js 15 App Router на строгом TypeScript |
| 🚦 Вход и кэш | nginx 1.27 |
| 🧪 Тесты и стенд | pytest, Playwright и Docker Compose |

## 🗂️ Структура

```text
backend/     FastAPI: посты, подписки, лента, outbox, раздатчик, клиент комментариев, миграции и тесты
comments/    отдельный сервис комментариев с настраиваемой задержкой
frontend/    Next.js: страницы, middleware с таймаутом, Server Actions, тесты Playwright
nginx/       кэш страниц, комментариев и статики, таймауты upstream
scripts/     make measure: замеры кэша, медленных комментариев, раннего нажатия и ленты
docs/        картинки README и measurements.json
.cursor/     правила проекта для кода, тестов и ревью
ANSWERS.md   ответы на вопросы задания
```

## 🧑‍💻 О кандидате
<table><tr><td width="180" valign="top"><img src="docs/images/stepan.jpg" alt="Степан Турченко" width="160"></td><td valign="top">

**Степан Турченко**<br>Кандидат на позицию Fullstack developer (FastAPI + Next.js).

- 💼 6 лет коммерческой разработки на TypeScript: React и React Native на клиенте, Node.js и NestJS на сервере. Около 70% работы приходится на бэкенд: микросервисы, очереди на Redis и RabbitMQ, выкладка в Docker и GCP.
- 💳 Платежи на сервере и клиенте: Stripe, PayPal и API банков. Английский C1: провожу на нём собеседования и переговоры.
- [GitHub](https://github.com/interhub) · [LinkedIn](https://www.linkedin.com/in/stepanturchenko) · [Telegram](https://t.me/Stepan_Turchenko) · [Сайт](https://personal-info.ru)

</td></tr></table>
