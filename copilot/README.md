# Newtrobat Copilot tools

Инструменты для нейросетей и агентной автоматизации проектов NewCatroid.
Здесь нет GUI и загрузчика моделей: агент читает и изменяет проект через
JSON API, а каталог предоставляет описания доступных элементов языка.

## JSON API

Из корня репозитория отправьте один JSON-объект в stdin:

```bash
echo '{"action":"inspect","path":"project.newtrobat"}' \
  | python3 copilot/newtrobat_editor.py --json
```

Процесс выводит одну JSON-строку в stdout. Успешный ответ:
`{"ok":true,"result":...}`; ошибка печатается в stderr в форме
`{"ok":false,"error":"..."}` с ненулевым кодом выхода.

Основные запросы:

```json
{"action":"catalog","kind":"blocks","category":"Управление"}
{"action":"catalog","kind":"functions","query":"SIN"}
{"action":"catalog","kind":"sensors","category":"date_time"}
{"action":"catalog","kind":"logic","category":"operators"}
{"action":"inspect","path":"project.newtrobat"}
{"action":"validate","path":"project.newtrobat"}
{"action":"create","path":"project.newtrobat","name":"Проект агента"}
{"action":"create_clicker","path":"clicker.newtrobat","name":"Кликер"}
{"action":"add_object","path":"project.newtrobat","scene_index":0,"name":"Игрок"}
{"action":"add_script","path":"project.newtrobat","scene_index":0,"object_index":1,"type":"StartScript"}
{"action":"add_brick","path":"project.newtrobat","scene_index":0,"object_index":1,"script_index":0,"type":"WaitBrick","formulas":{"TIME_TO_WAIT_IN_SECONDS":"1"}}
{"action":"set_formula","path":"project.newtrobat","scene_index":0,"object_index":1,"script_index":0,"brick_index":0,"category":"TIME_TO_WAIT_IN_SECONDS","expression":"2 + 3"}
{"action":"set_name","path":"project.newtrobat","name":"Новое имя"}
{"action":"delete_object","path":"project.newtrobat","scene_index":0,"object_index":1}
```

Индексы сцен, объектов, скриптов и блоков начинаются с нуля. Редактирующие
запросы сохраняют изменения в том же архиве. Синтаксис формул, типы блоков,
поля и исправление XML-ссылок делегированы общему ядру
`python/newtrobat_core.py`.

`create_clicker` строит минимальный проект: счётчик создаётся со значением 0,
отображается на сцене и увеличивается на 1 при каждом касании экрана.
Имя проекта, сцены и переменной можно задать ключами `name`, `scene` и
`variable`. Например, готовый кликер можно создать одной командой:

```bash
echo '{"action":"create_clicker","path":"clicker.newtrobat"}' \
  | python3 copilot/newtrobat_editor.py --json
```

Для старых проектов с плоским `objectList` без сцен `inspect` сообщает
`layout: "legacy_flat"` и возвращает объекты отдельно в
`objects_without_scenes`.

## Каталог

`catalog.json` — переносимый каталог блоков, функций, датчиков и логики.
Он включает типы блоков, категории, подписи, параметры и описания; функции
с аргументами и подсказками; датчики с группой, типом и булевым признаком;
операторы с символами и приоритетами; управляющие блоки и типы скриптов.

Каталог генерируется из поддерживаемого источника
`python/newtrobat_catalog.py`:

```bash
python3 copilot/build_catalog.py
```

Описание формата и версии лежит в `spec/`, подробное поведение блоков —
в `blocks/newtrobat_blocks_reference_2.2.0.md`. При расхождениях полей XML
используйте исходник и спецификацию; справочные описания параметров могут быть
неполными.
