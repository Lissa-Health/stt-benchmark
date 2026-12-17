# Аннотатор STT набора

Маленький сайт для разметки врачом: отрезок аудио, черновой транскрипт ASR,
поле для правки, ссылка на видео источника в нужной точке, сохранение на сервер.

Без сборки и зависимостей: vanilla JS + PHP (как `mia-assessment`).

## Состав

| Файл | Назначение |
|---|---|
| `index.html`, `app.js`, `styles.css` | фронтенд |
| `api.php` | API: `health`, `index`, `get`, `save`, `export` |
| `lib.php` | хранилище и валидация |
| `data/` | набор: `index.json` + `segments/<id>/{audio.wav,draft.txt}` (не коммитится) |
| `storage/` | ответы разметчиков (не коммитится) |

## API

```
GET  api.php?action=health
GET  api.php?action=index
GET  api.php?action=get&id=<segment>&reviewer=<name>
POST api.php?action=save   {"id","reviewer","ref_text","speaker","status","notes"}
GET  api.php?action=export            # JSONL всех ревизий
```

Статусы: `in_progress`, `ok`, `reject`, `needs_second_listener`.

## Хранение ответов

`storage/annotations/<segment>.jsonl` — append-only: каждая правка добавляет строку
`{ts, reviewer, ref_text, speaker, status, notes}`. Ничего не перезаписывается,
поэтому история и IAA (несколько разметчиков на один отрезок) сохраняются полностью.

## Наполнение набора

```bash
python3 build_annotator_data.py <kits_root> tools/annotator/data --target-minutes 60
```

(`build_annotator_data.py` — внутренний скрипт в
`docs/_workspace/research/stt-benchmark-2026-12/scripts/medical/`.)

## Локальный запуск

```bash
cd tools/annotator
php -S 127.0.0.1:8099 -t .
```

## Деплой на lh-dev (Rigel)

1. `rsync -az --exclude storage ./ ubuntu@rigel.lissa-health.com:/opt/lissa-health/stt-annotator/`
2. `sudo mkdir -p /opt/lissa-health/stt-annotator/storage/annotations && sudo chown -R www-data:www-data /opt/lissa-health/stt-annotator/storage`
3. Блок `/annotation/*` уже есть в версионируемом конфиге
   `/src/lissa-health/backend/docker/compose/server/rigel/caddy/conf.d/dev.lissa-health.com.caddy`.
   Не редактировать `/etc/caddy/conf.d/dev.lissa-health.com.caddy` на rigel вручную напрямую:
   синхронизация конфига перезаписывает хост из репозитория. Правки вносить в репозиторий:

```
	handle_path /annotation/* {
		root * /opt/lissa-health/stt-annotator
		php_fastcgi unix//run/php/php8.5-fpm.sock
		file_server
	}
```

Страница открыта без авторизации (по решению владельца). Если понадобится закрыть:
добавить в блок `basicauth { doctor <bcrypt-hash> }`, хеш — `caddy hash-password --plaintext '<пароль>'`.
4. `sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy`
5. Проверка: `curl -u doctor:<пароль> https://dev.lissa-health.com/annotation/api.php?action=health`

Разметка открывается по адресу **https://dev.lissa-health.com/annotation/**.
