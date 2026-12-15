# Amnesty IOCs — единый список для AdGuard Home, Pi-hole, AdAway и /etc/hosts

Все доменные индикаторы компрометации из [AmnestyTech/investigations](https://github.com/AmnestyTech/investigations),
собранные в один набор доменов и выпускаемые двумя файлами в разных форматах из одного источника:
`amnesty.txt` для AdGuard Home / AdGuard DNS (правила `||domain^`) и `amnesty-hosts.txt`
для Pi-hole, AdAway и `/etc/hosts` (строки `0.0.0.0 <домен>`).
IP-адреса отбрасываются в обоих файлах: туда попадают только домены.

## Адрес для AdGuard Home (один, постоянный)

```
https://raw.githubusercontent.com/lazyeel/amnesty-agh-filter/main/amnesty.txt
```

Добавление в AdGuard Home: **Фильтры → Добавить фильтр → Добавить собственный фильтр** → вставить URL выше.
Адрес всегда указывает на актуальную версию в ветке `main`; сам AdGuard Home периодически
перечитывает фильтр по этому URL в соответствии со своим интервалом обновления фильтров.

## Pi-hole, AdAway и /etc/hosts

```
https://raw.githubusercontent.com/lazyeel/amnesty-agh-filter/main/amnesty-hosts.txt
```

- **Pi-hole:** добавить URL как adlist (**Adlist settings**), затем обновить gravity.
- **AdAway:** добавить URL как источник hosts в настройках AdAway.
- **/etc/hosts:** скачать файл и дописать его в `/etc/hosts` один раз (при повторном запуске строки задублируются):

  ```bash
  curl -fsSL https://raw.githubusercontent.com/lazyeel/amnesty-agh-filter/main/amnesty-hosts.txt -o /tmp/amnesty-hosts.txt
  sudo sh -c 'cat /tmp/amnesty-hosts.txt >> /etc/hosts'
  ```

## Что внутри

- Все файлы `*domain*.txt` из всех расследований Amnesty (включая `v2_domains.txt`, `v3_domains.txt` и т.д.).
- Колонка `domain_name` из `2018-08-01_nso/indicators.csv` (там домены идут в паре с IP — берётся только домен).
- Индикаторы `domain-name` из `*.stix2` (на сегодня полностью дублируют доменные txt, но подстрахуют,
  если будущие расследования опубликуют только STIX).
- Дубликаты (в том числе между файлами одного расследования) удалены, список отсортирован.
  Оба файла содержат один и тот же набор доменов; текущее число правил указано в заголовке
  каждого файла (`! Number of rules: ...` в `amnesty.txt`, `# Number of rules: ...` в hosts-версии).
- **Отброшены:** все IP-адреса (IPv4/IPv6), включая те, что лежат в файле с именем `domains.txt`
  у `2024-12-16_serbia_novispy` (там доменов нет — только IP, поэтому это расследование даёт 0 правил),
  а также e-mail, хэши, имена процессов/файлов и всё прочее, что не является доменным именем:
  оно не имеет смысла как DNS-правило AdGuard Home.

Правило `||domain^` блокирует домен и все его поддомены. Если в источнике есть и родительский домен,
и его поддомены по отдельности — оба остаются в списке (дублирование безвредно).
В hosts-версии каждая строка блокирует только точное имя без поддоменов — это ограничение самого формата.

> ⚠️ Индикаторы Amnesty — исторические IOC многолетней давности. Домен из списка мог
> истечь и быть перерегистрирован кем-то посторонним; правило блокирует только DNS-обращения
> к этому имени. Взвешивайте это при включении фильтра на всех клиентах сети.

## Автообновление (раз в месяц)

GitHub Actions (`.github/workflows/update.yml`) по расписанию `17 4 1 * *` (1-е число месяца, 04:17 UTC)
заново собирает списки из upstream и коммитит обновление в `main` **только если файлы изменились**.
Если upstream не менялся — коммитов нет, а адреса фильтров продолжают отдавать прежние актуальные версии.

## Локальная пересборка

Нужен только Python ≥ 3.9 (стандартная библиотека, без зависимостей):

```bash
git clone https://github.com/lazyeel/amnesty-agh-filter.git
cd amnesty-agh-filter
python3 build.py            # клонирует upstream в temp-каталог и пересобирает оба файла
```

Уже есть локальный клон upstream? Передайте `--src-dir`:

```bash
python3 build.py --src-dir /path/to/investigations
```

`build.py` печатает статистику по каждому источнику: сколько валидных доменов,
сколько отброшено IP и невалидных строк. Если валидных доменов не нашлось,
скрипт падает с ошибкой вместо публикации пустого фильтра.
Hosts-версию можно отключить ключом `--hosts-output ""` или записать по другому пути
через `--hosts-output <путь>`.

## Источник и лицензия

- Upstream: [AmnestyTech/investigations](https://github.com/AmnestyTech/investigations)
  (Amnesty International Security Lab), индикаторы опубликованы под лицензией CC BY 2.0 —
  см. README upstream.
- Скрипт сборки в этом репозитории: MIT (см. [LICENSE](LICENSE)); лицензия MIT не распространяется
  на сами индикаторы.
- Коммит upstream, из которого собраны текущие `amnesty.txt` и `amnesty-hosts.txt`,
  указан в заголовках обоих файлов (`Upstream commit: ...`).
