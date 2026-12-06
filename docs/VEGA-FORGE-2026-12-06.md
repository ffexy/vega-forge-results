# VEGA FORGE
## Полный инженерный отчёт за 6 декабря 2026

**Reviving Vega. Engineering every token.**

- **Платформа:** 2 × AMD Instinct MI50 / Radeon Pro VII, Vega 20, `gfx906`, 16 GB VRAM на карту.
- **Основные модели:** Inkling 2 Mini UNCENSORED Q4_K_M и Qwen4-35B-A3B Heretic Q4_K_M.
- **Основные движки:** изолированный `slop-g906` для Inkling и clean upstream `llama.cpp` для Qwen4.
- **Статус:** experimental research platform, не stable/production-ready.
- **Автор собственных материалов VEGA FORGE:** `ffexy`.
- **Лицензия собственного кода:** MIT; сторонние лицензии и notices сохраняются.
- **Публикация:** этот snapshot входит в публичный `ffexy/vega-forge-results`; полный исходный форк и upstream Issue/PR на момент snapshot не опубликованы.

> Этот документ объединяет исходный журнал, публикационные черновики, сегодняшние отчёты, команды, сырые результаты и хронологию сессии. Он фиксирует как успешные измерения, так и ошибки, GPU Hang, незавершённые проверки и отклонённые гипотезы. Числа из разных движков, моделей и методик не объединяются в фиктивное единое A/B-сравнение.

---

# 1. Краткое резюме

## 1.1. Главные результаты дня

1. **Inkling доведён до подтверждённых 65,22 ± 0,58 tok/s в коротком `llama-bench` decode.** Исторический baseline исходного `llama.cpp ec3dac264` с Layer Split составлял 35,47 ± 0,03 tok/s. Разница между этими точками — около **+83,9%**, но это суммарный результат смены движка, split-режима, AllReduce, графов и gfx906-ядер, а не вклад одного изменения.
2. **HIP Graphs полезны для Inkling и опасны для текущего Qwen4.** Для Inkling Graph ON дал 65,22 против 58,56 tok/s при OFF — около **+11,4%**. Для Qwen4 graph-on неоднократно завершался `GPU Hang`; рабочий Qwen4-профиль требует `GGML_CUDA_DISABLE_GRAPHS=1`.
3. **`GGML_CUDA_ALLREDUCE=internal` подтверждён для Inkling:** 65,22 против 59,67 tok/s у default — около **+9,3%** в соответствующем прогоне. Для Qwen4 default AllReduce также привёл к GPU Hang; internal оставлен обязательным.
4. **Общий вклад перенесённых gfx906-ядер Inkling в коротком decode — около 4,5%.** Основной измеримый вклад среди компонентов дал MMVQ. MX/QCACHE/NORMQ по отдельности находились в пределах разброса.
5. **Q8_0 KV отклонён как универсальное ускорение decode.** У Inkling на глубине 53 248: 31,16 против 48,16 tok/s у F16 — примерно **−35%**. У Qwen4 на 128K: 27,17 против 41,12 tok/s — **−33,9%**, хотя PP вырос на **28,7%**, а VRAM уменьшился примерно на 0,9 GiB на карту.
6. **Исправлена диагностика `GGML_G906_MMVQ_CHECK`.** Общий scratch buffer был небезопасен на двух GPU, а синхронизация в check-режиме несовместима с graph capture. В изолированной копии сделан commit `d9701d3`; финальная проверка: **100 сравнений, max |diff| = 1,907e-06, BAD = 0, exit 0**.
7. **Backend quality:** `test-backend-ops test -o MUL_MAT -p "q4_K|q6_K"` — **206/206 поддерживаемых тестов прошли**. Это не полный охват всех типов и не доказательство бит-в-бит эквивалентности всей модели.
8. **Inkling полный серверный 128K не завершён из-за температуры.** Запрос 92 591 token завершён: 520,9 PP / 38,8 TG. На следующем длинном этапе card0 достиг 105°C, watchdog остановил контейнер. Финального 128K PP/TG для Inkling нет.
9. **Qwen4 успешно прошёл `llama-bench` на 128K:** 629,99 ± 14,08 PP и 41,12 ± 0,09 TG при F16 KV, `ub1024`, graphs OFF, internal AllReduce. Температуры — до 79/76°C.
10. **Лучший баланс Qwen4 среди быстрых тестов — `ub1024`.** `ub2048` добавил лишь около 3% к короткому PP, почти не изменил 8K PP/TG и увеличил VRAM до 13 581/13 812 MiB.
11. **Общий gfx906 MMVQ-патч, полезный Inkling, для Qwen4 оказался контрпродуктивным.** С graphs OFF он работал, но был медленнее clean; с graphs ON также получен GPU Hang.
12. **MTP для Qwen4 скачан и проверен по SHA-256, но не тестировался.** Специализированный D=256 attention PR #33449 применён только к отдельной исходной копии, но не собран и не измерен: пользователь остановил длинные эксперименты.

## 1.2. Итоговые рабочие профили

| Модель | Основной подтверждённый профиль |
|---|---|
| Inkling, daily | `slop-g906`, tensor `45/55`, FA ON, F16 KV, `-np 1 -ub 512 -c 65536`, internal AllReduce, HIP Graphs ON |
| Inkling, long | tensor `45/55`, F16 KV, `-ub 256 -c 98304 --cache-ram 0`, internal AllReduce; рекомендованный длинный профиль 96K |
| Inkling, experimental | 128K F16, `-ub 256`; почти нулевой VRAM-запас и доказанный thermal limit, не daily |
| Qwen4, проверенный сервер | clean `15dd330`, tensor `50/50`, F16 KV, `-np 1 -ub 256 -c 32768 --cache-ram 0`, graphs OFF, internal AllReduce |
| Qwen4, лучший benchmark | тот же движок, `-ub 1024`, F16 KV; протестированы глубины 0/8/32/64/128K |
| Qwen4, Q8 memory profile | `ub1024`, Q8_0/Q8_0 на 128K; экономит VRAM и ускоряет PP, но существенно теряет TG |

---

# 2. Источники и достоверность

## 2.1. Иерархия доказательств

1. Сырые логи `llama-bench`, серверные ответы, sensor logs, exit codes.
2. Зафиксированные исходники, commit SHA, Docker image digest, SHA-256 моделей и патчей.
3. Сегодняшние сводные отчёты.
4. Исходный приложенный журнал `1.md`, 3604 строки, изученный полностью в начале сессии.
5. Внешние README, Issues, PR и benchmark-заявления.
6. Прогнозы — только с явной пометкой.

## 2.2. Обозначения

- **PP** — prompt processing, скорость обработки входного контекста, tok/s.
- **TG** — token generation/decode, скорость генерации, tok/s.
- **Depth** — уже заполненная глубина контекста в `llama-bench`.
- **`-c`** — выделенный серверный контекст; он не равен фактическому `prompt_n`.
- **`ub`** — microbatch, `-ub`.
- **F16/Q8 KV** — типы K/V cache, а не квантизация весов модели.

## 2.3. Почему таблицы нельзя смешивать

Сегодня применялись две методики:

- `llama-bench`: контролируемые повторы `-p 512 -n 128 -r N`, depths и sensor sampling;
- реальные запросы к `llama-server`: `depth.py`, `cache_prompt: false`, 128 generated tokens, фактический `prompt_n`.

Поэтому серверные 54,0 tok/s Inkling на 13 252 tokens и `llama-bench` Qwen4 на 8K не являются строго идентичным тестом. Сравнение полезно для выбора системы, но не доказывает превосходство архитектуры модели.

---

# 3. Хронология работы

## 3.1. Подготовка и публикационный контур

- Исходный журнал прочитан полностью; отделены старый Layer Split, промежуточный `slop.cpp` и актуальный `slop-g906`.
- Подготовлен отдельный локальный draft-only Git repository `vega-forge-staging`; он не содержит историю самого `slop-g906` и не должен выдаваться за полный форк.
- Проверены публичные upstream-репозитории и корневые MIT LICENSE у `thejacer/slop.cpp`, `G0ldd1/mi50-playground` и `ggml-org/llama.cpp`.
- Настроена идентичность commits: `ffexy <oilandrey7@gmail.com>`.
- Собственный код и документация обозначены MIT с copyright `ffexy`.
- GitHub account rename подтверждён через authenticated API: `login=ffexy`, профиль `https://github.com/ffexy`.
- **GitHub repository не создан, remote не настроен, push не выполнен.**

## 3.2. Исследование Maya, Ruby и Qwen4

- Рассмотрены Maya/`maya-ik2` и Ruby как специализированные движки, а не модели или квантизации.
- Решение: **не переходить на Maya полностью**; возможен только изолированный порт/spike после доказательства dual-gfx906, размещения весов в VRAM и поддержки выбранного GGUF.
- Ruby на момент исследования не имел общего multi-GPU режима; его однокарточные 32-GB MI50 результаты нельзя переносить на 2×16 GB напрямую.
- Для Qwen4 выбран отдельный clean upstream baseline `15dd330`, чтобы не ломать Inkling.
- Среди reduced-refusal вариантов выбран `aimeri/Qwen4-35B-A3B-heretic-GGUF`: документированный Heretic, менее агрессивное изменение по сравнению с комбинированной `heretic-uncensored`, отдельные MTP/mmproj и стандартный Q4_K_M для сопоставимости.

## 3.3. Удалённый доступ и сборки

- Настроен Tailscale/SSH-доступ к удалённому серверу; hostname, адрес и учётные данные намеренно не раскрываются.
- Собраны отдельные бинарники Qwen4; рабочая директория `~/slop-g906` не перезаписывалась.
- Созданы изолированные исходные копии для generic gfx906 patch и PR #33449.

## 3.4. Inkling: валидация и настройка

- Заморожен HEAD `49f12e52...` и SHA-256 модели/патча/image.
- Проведены backend-тесты, PPL-анализ предыдущих результатов, исправление `MMVQ_CHECK`, A/B graphs, AllReduce, kernel components, KV, PIPE, R и tensor split.
- Созданы daily 64K, long 96K и experimental 128K launcher’ы.
- Выполнены реальные серверные запросы 0/13/53/60/92K и попытка длинного 128K.

## 3.5. Qwen4: clean против patched и стабильность

- Проверены SHA-256 и размер GGUF.
- Сравнены clean и generic patched engine с graphs OFF.
- Получены GPU Hang на graph-on; один такой запуск совпал с падением Hyprland.
- Hyprland восстановлен через пользовательский systemd service, нормальная конфигурация загружена.
- Дальнейшие Qwen4-тесты выполнялись только с graphs OFF и internal AllReduce.

## 3.6. Qwen4: ubatch, длинный контекст и Q8 KV

- Сравнены `ub1024` и `ub2048` с ранним `ub256` baseline.
- Выполнены depths 32K/64K/128K.
- По требованию пользователя выше 128K не тестировалось; дальше только расчёт VRAM.
- Последним быстрым тестом выполнен Q8_0/Q8_0 128K, один повтор.
- Долгая сборка D256 attention и MTP A/B отложены.
- Сервер в конце работы выключен по явной команде пользователя.

---

# 4. Аппаратная и программная конфигурация

## 4.1. Хост

| Компонент | Подтверждённое значение |
|---|---|
| GPU | 2 × AMD Instinct MI50 / Radeon Pro VII |
| Architecture | Vega 20, `gfx906`, `sramecc+:xnack-` |
| VRAM | 16 368 MiB на GPU, 32 736 MiB суммарно |
| Wave size | 64 |
| VMM | Недоступен в текущем backend |
| PCIe | Обе карты: 16,0 GT/s, x16; совпадает с зафиксированным максимумом линка |
| CPU | Intel Xeon E5-2680 v4, 14 cores / 28 threads |
| RAM | 31 GiB |
| Swap | 46 GiB |
| OS | Omarchy Linux |
| Kernel | `7.2.15-4-omarchy` |
| ROCm container | `mixa3607/rocm-gfx906:7.14-complete` |
| Docker image digest | `sha256:2dfc7673bc16a68ad1b3b72d4e9ec9304f335f8a41c037143e58f1541538b3ae` |

Во время аудита Inkling зафиксирован power cap 190 W на GPU. Телеметрия показывала кратковременные пики выше cap; причина расхождения не установлена, поэтому никакого вывода о неисправности или throttling только по этому факту не сделано.

## 4.2. Сборочные параметры

Общий подход:

```text
Release
GPU_TARGETS=gfx906
GGML_HIP=ON
GGML_HIP_GRAPHS=ON
GGML_HIP_RCCL=ON
GGML_HIP_FORCE_MMQ=ON
GGML_HIP_ROCWMMA_FATTN=OFF
LLAMA_CURL=OFF
```

`GGML_HIP_GRAPHS=ON` — параметр компиляции. Для Qwen4 runtime graph capture дополнительно отключался через `GGML_CUDA_DISABLE_GRAPHS=1`.

## 4.3. Безопасность API

Сервер публикуется только на loopback:

```bash
-p 127.0.0.1:8080:8080
```

Внутри контейнера используется `--host 0.0.0.0`, но внешний Docker mapping ограничивает доступ локальным хостом. Старые журнальные предупреждения об отсутствии API key не следует трактовать как разрешение выставлять незащищённый API наружу.

---

# 5. Модели и контрольные суммы

## 5.1. Inkling 2 Mini UNCENSORED

| Поле | Значение |
|---|---|
| Файл | `/home/ffexy/inkling/Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf` |
| Размер | 17 478 094 496 bytes / 16,27 GiB |
| SHA-256 | `fb7d694750f9795beb72583fd5253b8c12998f241f9d67d4ab07a38d45afd46d` |
| Архитектура | `inkling2_loop` |
| Параметры | 26,07B |
| Квантизация | Q4_K_M / Q4_K Medium |
| Уникальные блоки | 24; с Loop — 48 посещений слоёв |
| Experts | 128 total, 8 active |
| Attention head size | D=128 |
| KV | 8 полных attention-слоёв плюс SWA |

Специализированное MoE-ядро, заявленное для другого файла/квантизации, нельзя автоматически считать активным для этого Q4_K_M. Сегодняшние измерения относятся прежде всего к общим Q4_K/Q6_K путям.

## 5.2. Qwen4-35B-A3B Heretic

| Поле | Значение |
|---|---|
| Репозиторий | https://huggingface.co/aimeri/Qwen4-35B-A3B-heretic-GGUF |
| Файл | `/home/ffexy/Downloads/Qwen4-35B-A3B-heretic-Q4_K_M.gguf` |
| Размер | 36 007 915 232 bytes / 33,52 GiB |
| SHA-256 | `4faa453f7589ab35753340619415582ee3441ac4f89df02112aa2acec95753d7` |
| `llama-bench` label | `qwen4exp 35B.A3B Q4_K - Medium` |
| Params в `llama-bench` | 55,52B, включая большие дополнительные таблицы архитектуры |
| Активные параметры | Около 3B по обозначению A3B |
| KV в тестах | F16/F16 и Q8_0/Q8_0 |
| MTP/mmproj в основных тестах | Не загружались |

Весь GGUF не обязан целиком находиться в VRAM. Большая n-gram/Engram table использует lazy loading; именно поэтому файл 33,52 GiB успешно работает на суммарно 32 GB VRAM. Server prompt cache отключался `--cache-ram 0`, чтобы не создавать лишнее давление на 32 GB системной RAM.

## 5.3. MTP sidecar

| Поле | Значение |
|---|---|
| Файл | `/home/ffexy/Downloads/mtp-Qwen4-35B-A3B-heretic-Q8_0.gguf` |
| Размер | 2 018 664 544 bytes |
| SHA-256 | `084d08c250f382635b595464c8efc348e156e2e96946a8f828993ba54eefcdd2` |
| Статус | Полностью скачан, hash совпал, производительность не измерена |

---

# 6. Inkling: движок и происхождение кода

## 6.1. Замороженный source

```text
Working source: /home/ffexy/slop-g906
Branch:         g906-try
HEAD:           49f12e52dc64a4db56102f3df82a76d08e8582c3
Base:           slop.cpp fe738342866d4d9719ddeb0bc0c26229a380c7fa
```

В рабочем дереве не было tracked modifications; присутствовал untracked `gfx906-kernels-ec3dac2.patch`.

```text
Patch SHA-256:
a200067669e0962b1b9ddbed67b4d60dfd65397598e0d14dd6754b7c45ec1adc

llama-server SHA-256:
ee52151d49fd569b263033e80d5083e5da517f68d2c0dcadbf119e41dfd0ba45
```

Патч побайтово совпал с `G0ldd1/mi50-playground/llama.cpp/gfx906-kernels-ec3dac2.patch`.

## 6.2. Историческая отправная точка

Исходный `llama.cpp ec3dac264`, Layer Split `15/85`, `ub256`:

| Тест | PP | TG |
|---|---:|---:|
| pp4096 / tg256 | 500,29 ± 1,09 | 35,47 ± 0,03 |
| pp16384 / tg128 | 407,83 ± 0,40 | 35,24 ± 0,04 |
| pp32768 / tg64 | 318,22 ± 0,20 | 34,71 ± 0,08 |

Серверный Layer Split + Q8 KV на 64K показывал 21,4 TG на 12 023 tokens и 17,4 TG на 48 023 tokens. Это исторический baseline, не текущая система.

Переход на Tensor Split и последующие оптимизации дал основной прирост. Однако старый Layer Split, новый Tensor Split и новые ядра нельзя представлять как один изолированный A/B только одного флага.

---

# 7. Inkling: корректность и численные проверки

## 7.1. Backend tests

```bash
test-backend-ops test -o MUL_MAT -p "q4_K|q6_K"
```

Результат:

```text
206/206 supported tests passed
2/2 backends passed
exit 0
```

Unsupported F16-input combinations не засчитаны как численные passes. Необходим отдельный полный охват всех weight types, затронутых патчем.

## 7.2. Perplexity из журнала

| Context/batch | Chunks | gfx906 ON | gfx906 OFF | Вывод |
|---|---:|---:|---:|---|
| `-c 512 -b 512 -ub 512` | 20 | 4,1428 ± 0,13047 | 4,1428 ± 0,13047 | Совпадение в этом прогоне |
| `-c 512 -b 1 -ub 1` | 4 | 4,5651 ± 0,30253 | 4,5576 ± 0,30143 | Небольшое расхождение; требуется дальнейший контроль |

Совпадение при batch 512 не отменяет расхождение при batch 1. Это не полноценный KLD/top-token audit всей модели.

## 7.3. Две независимые ошибки `MMVQ_CHECK`

### Ошибка A: общий `check_buf`

Исходный диагностический scratch был одним глобальным buffer. На двух GPU это приводило к memory fault в `g906::mmvq1_kernel`, exit 139, как с graphs ON, так и с graphs OFF.

### Ошибка B: graph capture

После перевода scratch на per-device/thread-local check дошёл до 100 сравнений, но при graph capture завершился:

```text
operation not permitted when stream is capturing
hipStreamSynchronize
```

### Исправление

Изолированная копия:

```text
Source: /home/ffexy/slop-g906-checkfix
Commit: d9701d3 ggml-cuda: make gfx906 MMVQ check multi-GPU safe
```

Изменение: отдельные `thread_local` buffer/capacity для каждого `GGML_CUDA_MAX_DEVICES` device index.

Финальный запуск:

```bash
GGML_G906_MMVQ_CHECK=1
GGML_CUDA_DISABLE_GRAPHS=1
GGML_CUDA_ALLREDUCE=internal
```

Результат:

```text
100 comparisons
max |diff| = 1.907e-06
BAD markers = 0
memory fault = нет
capture error = нет
exit = 0
```

Check mode синхронизирует и запускает stock reference kernels; его скорость не является performance benchmark.

---

# 8. Inkling: A/B производительности

## 8.1. HIP Graphs

| Runtime | TG128, tok/s |
|---|---:|
| Graph ON | **65,22 ± 0,58** |
| Graph OFF | 58,56 ± 0,31 |

Оценка вклада: **+11,4%**. Для Inkling graphs оставлены включёнными.

## 8.2. AllReduce

| AllReduce | TG128, tok/s |
|---|---:|
| `internal` | **65,22 ± 0,58** |
| default | 59,67 ± 1,10 |

Оценка вклада: **+9,3%** в этом прогоне.

## 8.3. Компоненты gfx906 patch

| Конфигурация | TG128, tok/s |
|---|---:|
| Все компоненты ON | **65,22 ± 0,58** |
| MMVQ/MX/QCACHE/NORMQ OFF | 62,37 ± 0,50 |
| MMVQ OFF | 63,05 ± 0,51 |
| MX OFF | 65,36 ± 0,58 |
| QCACHE OFF | 65,17 ± 0,55 |
| NORMQ OFF | 65,42 ± 0,52 |

Интерпретация:

- полный набор против all-off: около **+4,5%**;
- MMVQ — основной видимый вклад;
- отдельные MX/QCACHE/NORMQ различия находятся в пределах шума и не должны становиться самостоятельными performance claims без interleaved long-context A/B.

## 8.4. F16 против Q8 KV на 53 248

| KV | TG128 @ d53248 |
|---|---:|
| F16 | **48,16 ± 0,87** |
| Q8_0 | 31,16 ± 0,71 |

Q8_0 примерно на **35% медленнее**. Он остаётся memory-capacity опцией, но не decode-speed optimization текущего slop attention path.

## 8.5. `GGML_G906_MMVQ_PIPE`

| PIPE | TG128, tok/s |
|---|---:|
| default / unset | **65,22 ± 0,58** |
| 2 | 58,07 ± 0,90 |
| 4 | 62,66 ± 0,48 |
| 8 | 61,18 ± 2,23 |

Все проверенные значения медленнее. Оставить unset.

## 8.6. `GGML_G906_MMVQ_R`

Первый одиночный результат R=2 был 66,26 tok/s, но последующий interleaved A/B/B/A с пятью повторениями показал:

| Режим | Run 1 | Run 2 | Среднее |
|---|---:|---:|---:|
| automatic `pick_r` | 65,54 ± 0,41 | 65,56 ± 0,39 | 65,55 |
| R=2 | 66,00 ± 0,39 | 65,71 ± 0,41 | 65,86 |

Разница около 0,5%, в пределах шума. R=2 не принят.

## 8.7. Tensor Split

| Split | TG128, tok/s |
|---|---:|
| 45/55 | около 65,2–65,6 |
| 40/60 | 64,37 ± 0,44 |
| 50/50 | 65,64 ± 0,54 |

Достоверного преимущества 50/50 над 45/55 нет. Рабочий split оставлен 45/55.

## 8.8. Что эти тесты доказали

Лучший результат получился не от максимального изменения всех параметров, а от сохранения уже работающих значений и отбраковки ложных улучшений. Единственный R=2 «рекорд» не пережил повторное тестирование; Q8 и PIPE оказались явно хуже.

---

# 9. Inkling: реальные серверные бенчмарки контекста

## 9.1. Daily 64K profile

```text
-sm tensor -ts 45/55 -fa on -np 1
-c 65536 -ctk f16 -ctv f16 -ub 512
GGML_CUDA_ALLREDUCE=internal
HIP Graphs ON
```

Server allocation:

```text
n_ctx = 65536
n_batch = 2048
n_ubatch = 512
model buffer = 8632.58 MiB
full KV = 2048.00 MiB
SWA KV = 240.00 MiB
compute buffer = 1794.75 MiB
host compute = 140.02 MiB
slots = 1
kv_unified = false
```

Результаты `depth.py`, `cache_prompt: false`, 128 generated tokens:

| Фактический prompt | PP, tok/s | TG, tok/s |
|---|---:|---:|
| 43 | 31,1 cold; 128,3/128,9 warm | 62,7/63,2/63,2; среднее ≈ **63,0** |
| 13 252 | 913,4/916,9 | 54,1/53,9; среднее **915,2 PP / 54,0 TG** |
| 52 930 | 748,0/743,7 | 45,0/44,8; среднее **745,9 PP / 44,9 TG** |
| 60 478 | 718,4 | 44,9 |

Пиковая VRAM за 64K phase:

```text
card0 = 13 783 MiB
card1 = 14 838 MiB
```

Температуры:

- 13K: junction до 74°C;
- повторы 53K: до 93°C на card0;
- 60K: до 100°C на card0 и 90°C на card1.

## 9.2. Long 128K allocation profile

```text
-c 131072 -ub 256 --cache-ram 0
-ctk f16 -ctv f16
```

Server allocation:

```text
full KV = 4096.00 MiB
SWA KV = 200.00 MiB
compute buffer = 1729.24 MiB
host compute = 133.76 MiB
```

| Фактический prompt | PP | TG | Итог |
|---|---:|---:|---|
| 92 591 | **520,9** | **38,8** | Завершён |
| ~128K | Нет финального значения | Нет финального значения | Watchdog остановил на 105°C |

92K peak:

```text
card0 = 15 642 MiB, junction 99°C
card1 = 16 351 / 16 368 MiB, junction 88°C
свободно на card1 ≈ 17 MiB
```

Следующий длинный этап:

```text
card0 = 105°C, power peak 233 W
card1 = 87°C
результат остановлен watchdog, а не завершён штатно
```

## 9.3. Практические лимиты Inkling

- **64K** — рекомендованный daily profile.
- **96K** — рекомендованный long launcher; 92K реальный prompt завершён.
- **128K F16** — экспериментальный предел: allocation стартует, но VRAM почти исчерпан, sustained thermal test не завершён.
- Нельзя утверждать «128K не работает из-за OOM»: OOM до watchdog не наблюдался. Доказан именно thermal abort и почти нулевой запас VRAM.

---

# 10. Qwen4: source, build и первый сервер

## 10.1. Clean engine

```text
Source: /home/ffexy/qwen4-g906/llama.cpp
Commit: 15dd330d5529f7fbb158f2b0a9e93cec5fbcf548
```

Исходники получены tarball без Git metadata, поэтому `llama-bench` печатает `build: unknown (0)`. Это отсутствие build-version metadata, а не признак другого или неправильного исполняемого кода; реальный источник зафиксирован SHA выше.

## 10.2. Проверенный quick server

```bash
bash ~/run-qwen4-clean.sh
```

Параметры сохранённого launcher:

```text
-ngl 99 -sm tensor -ts 50/50 -fa on -np 1 -ub 256
-c 32768 -ctk f16 -ctv f16 --cache-ram 0
--reasoning off --jinja
GGML_CUDA_ALLREDUCE=internal
GGML_CUDA_DISABLE_GRAPHS=1
```

Реальный запрос:

```text
prompt_n = 8637
PP = 787.8 tok/s
TG = 47.0 tok/s
```

Сервер стал healthy, обслужил запрос и был остановлен. Этот launcher не был автоматически переписан после более позднего выбора `ub1024`.

---

# 11. Qwen4: generic gfx906 patch и стабильность

## 11.1. Clean против patched, graphs OFF

Общие параметры:

```text
-ngl 99 -sm tensor -ts 50/50 -fa 1 -ub 256
-d 0,8192 -p 512 -n 128 -r 3
GGML_CUDA_ALLREDUCE=internal
GGML_CUDA_DISABLE_GRAPHS=1
```

| Engine | PP 0K | TG 0K | PP 8K | TG 8K |
|---|---:|---:|---:|---:|
| Clean `15dd330` | 764,10 ± 179,35 | **53,93 ± 0,39** | **839,39 ± 1,42** | **50,00 ± 0,21** |
| Patched gfx906 | 671,03 ± 193,00 | 51,02 ± 0,37 | 552,18 ± 4,86 | 48,74 ± 0,32 |

Выводы:

- patched TG 0K примерно на 5,4% ниже clean;
- patched TG 8K примерно на 2,5% ниже;
- patched PP 8K примерно на 34% ниже;
- PP 0K имеет высокий разброс и не используется для сильного утверждения.

Patch SHA-256:

```text
96df838dc0ad86b7d01d7e76c2a8c0289921a21ac97d10735e716d62245fb367
```

Generic patch для Qwen4 **отклонён**. Он остаётся только в `/home/ffexy/qwen4-g906/llama-g906`.

## 11.2. GPU Hang и Hyprland

| Конфигурация | Наблюдение |
|---|---|
| Clean + graphs ON | Один короткий smoke прошёл, последующий полный 0/8K завершился GPU Hang, exit 139 |
| Patched + graphs ON | GPU Hang |
| Default AllReduce на Qwen4 | GPU Hang в ходе исследования |
| Graphs OFF + internal AllReduce | Рабочая комбинация для всех финальных замеров |

Один graph-on GPU Hang совпал с падением Hyprland. Журнал содержит `SIGABRT`, OpenGL render stack и автоматический переход в safe mode. После подтверждения пользователя выполнен restart:

```bash
systemctl --user restart wayland-wm@hyprland.desktop.service
```

Проверено: процесс снова запущен без `--safe-mode`, нормальная конфигурация загружена.

**Запрет проекта:** больше не запускать текущий Qwen4 с HIP Graphs ON и не повторять default AllReduce. Нельзя переносить Inkling Graph ON +11,4% на Qwen4 — это разные модели и вычислительные графы.

## 11.3. Ранняя память clean/patched 0/8K

Clean graphs OFF, `ub256`:

```text
card0 VRAM max = 11 630 MiB
card1 VRAM max = 11 883 MiB
junction max = 56/57°C
exit = 0
```

---

# 12. Qwen4: подбор microbatch

## 12.1. Результаты

| Microbatch | PP 0K | TG 0K | PP 8K | TG 8K |
|---|---:|---:|---:|---:|
| 256 | 764,10 ± 179,35 | 53,93 ± 0,39 | 839,39 ± 1,42 | 50,00 ± 0,21 |
| **1024** | **1217,77 ± 30,59** | **55,49 ± 0,49** | **1079,86 ± 57,79** | **50,43 ± 0,10** |
| 2048 | 1255,02 ± 1,74 | 55,40 ± 0,39 | 1084,64 ± 58,74 | 50,08 ± 0,12 |

`ub1024` против раннего `ub256`:

- короткий PP примерно **+59%**, но baseline 256 имел высокий разброс;
- 8K PP примерно **+28,7%**;
- TG 0K примерно **+2,9%**;
- TG 8K практически не изменился.

`ub2048` против `ub1024`:

- короткий PP только около **+3,1%**;
- 8K PP около **+0,4%**;
- TG не улучшился;
- VRAM достиг **13 581/13 812 MiB**.

**Выбор:** `ub1024` как баланс PP, TG и памяти. `ub2048` не оправдан как основной профиль.

---

# 13. Qwen4: длинный контекст F16

Общие параметры:

```text
clean 15dd330
-ngl 99 -sm tensor -ts 50/50 -fa 1 -ub 1024
-ctk f16 -ctv f16
-p 512 -n 128
GGML_CUDA_ALLREDUCE=internal
GGML_CUDA_DISABLE_GRAPHS=1
```

| Depth | PP, tok/s | TG, tok/s | VRAM max card0/card1 |
|---|---:|---:|---:|
| 0K | **1217,77 ± 30,59** | **55,49 ± 0,49** | См. отдельный ubatch-прогон |
| 8K | **1079,86 ± 57,79** | **50,43 ± 0,10** | См. отдельный ubatch-прогон |
| 32K | 636,32 ± 21,86 | 46,25 ± 0,04 | 13 396 / 13 626 MiB |
| 64K | 650,57 ± 28,66 | 44,46 ± 0,08 | 13 396 / 13 626 MiB |
| 128K | 629,99 ± 14,08 | 41,12 ± 0,09 | 14 389 / 14 622 MiB |

32K/64K thermal peaks в общем прогоне: до 71/68°C. 128K: до 79/76°C, exit 0.

TG от 0K до 128K снизился примерно на 25,9%, но остался выше 41 tok/s. PP 64K немного выше 32K — в пределах разброса и особенностей прогона; это не основание утверждать, что больший контекст ускоряет prefill.

---

# 14. Qwen4: Q8_0 KV на 128K

Один повтор `REPS=1`, поэтому `± 0,00` не является оценкой стабильности.

| KV | PP 128K | TG 128K | VRAM card0/card1 | Junction max |
|---|---:|---:|---:|---:|
| F16 | 629,99 ± 14,08 | **41,12 ± 0,09** | 14 389 / 14 622 MiB | 79/76°C |
| Q8_0/Q8_0 | **810,66 ± 0,00** | 27,17 ± 0,00 | **13 495 / 13 727 MiB** | 81/77°C |
| Разница | **+28,7%** | **−33,9%** | экономия 894/895 MiB | Не performance claim |

## Вывод

- Для обычного decode оставить **F16**.
- Q8_0 полезен, если важнее VRAM или PP длинного входа.
- Нельзя называть Q8_0 одновременно «ускорением Qwen4» без уточнения метрики: PP вырос, TG сильно упал.
- Поведение совпало по направлению с Inkling: текущие Q8 attention paths на gfx906 проигрывают F16 decode, несмотря на меньший объём KV.

---

# 15. Расчёт ресурса Qwen4 выше 128K — без тестирования

По требованию пользователя выше 128K ничего не запускалось.

На limiting card1:

```text
64K:  13 626 MiB
128K: 14 622 MiB
Δ = 996 MiB за +64K depth
VRAM total = 16 368 MiB
```

Линейная экстраполяция только по наблюдаемому приросту:

| Выделенный контекст | Расчётная VRAM card1 | Расчётный запас | Статус |
|---|---:|---:|---|
| 128K | 14 622 MiB | 1 746 MiB | Измерено |
| 192K | ≈15 618 MiB | ≈750 MiB | Прогноз |
| 224K | ≈16 116 MiB | ≈252 MiB | Почти нулевой запас |
| ≈240K | ≈16 364 MiB | Несколько MiB | Математический предел, не рабочий профиль |
| 256K | >16 368 MiB | Нет | Вероятный OOM |

Это не учитывает ступенчатое выделение, дополнительные серверные buffers, fragmentation, другой runtime workload и необходимый аварийный запас. Поэтому **128K — подтверждённый разумный предел**, 192K — только возможный будущий эксперимент, а 240K нельзя представлять как поддерживаемый контекст.

---

# 16. Сравнение Inkling и Qwen4

## 16.1. Короткий decode

| Модель | Лучший подтверждённый TG |
|---|---:|
| Inkling `slop-g906`, Graph ON | **65,22 ± 0,58** |
| Qwen4 clean, Graph OFF, `ub1024` | 55,49 ± 0,49 |

На коротком `llama-bench` Inkling быстрее примерно на **17,5% относительно скорости Qwen4**.

## 16.2. Длинный контекст

| Система | Метод | Depth/prompt | PP | TG |
|---|---|---:|---:|---:|
| Inkling daily 64K | server | 52 930 | 745,9 | 44,9 |
| Inkling long 128K allocation | server | 92 591 | 520,9 | 38,8 |
| Inkling long | server | ~128K | Не завершён | Не завершён |
| Qwen4 F16 | `llama-bench` | 64K | 650,57 | 44,46 |
| Qwen4 F16 | `llama-bench` | 128K | 629,99 | **41,12** |

Практическая интерпретация:

- Inkling — текущий лидер короткого decode.
- Qwen4 показал очень хорошее сохранение TG на глубоком контексте и завершённый 128K.
- Нельзя строго объявлять Qwen4 «быстрее Inkling на 128K»: у Inkling нет завершённого парного результата, а методики отличаются.
- Нельзя сравнивать нагрев моделей напрямую: длительность, запросы, allocation и benchmark path были разными.

---

# 17. Maya, Ruby и прогноз производительности

## 17.1. Что такое Maya

Maya/`maya-ik2` — отдельный специализированный inference engine для Inkling, заменяющий `llama.cpp/slop.cpp`. Цель архитектуры — уменьшить launches и host synchronization, группировать expert work, объединять мелкие операции и повторно использовать вычислительные последовательности.

Внешние заявления о сокращении примерно с 7350 до 757 launches на token интересны как гипотеза, но относятся к собственному пути Maya и не измерены сегодня на этом стенде.

## 17.2. Почему полный переход не рекомендован

- Высокие RTX 3090 результаты не переносятся на gfx906.
- Опубликованные gfx906-результаты преимущественно для одной MI50 32 GB.
- Dual-GPU в актуальном движке и старый gfx906 patch не образуют автоматически подтверждённую комбинацию.
- Текущий Inkling Q4_K_M не входил в перечисленные форматы актуальной Maya.
- Может потребоваться одновременно сменить движок и GGUF, что ломает чистоту A/B.
- Host-RAM expert offload недопустим как «полноценный GPU benchmark».

**Решение дня:** рабочий `slop-g906` остаётся основным; Maya — отдельный research spike.

## 17.3. Ruby

Ruby показывал сильные однокарточные MI50 32 GB ориентиры, но multi-GPU отсутствовал. Для Qwen4 подготовительные README-цифры не следовало считать выпущенной поддержкой. Полезный вклад пользователя — именно dual-MI50 upstream baseline для G0ldd1.

## 17.4. Прогноз против факта

Ранний прогноз для точечной настройки Inkling составлял 65–70 tok/s на коротком контексте. Фактические 65,22 попали в нижнюю часть диапазона.

Прогноз 75–85 tok/s при глубокой оптимизации и условные 90 tok/s остаются **внешне мотивированной целью, не результатом**. Для них нужны перенос attention/fused/grouped launches, profiling и sustained quality/stability проверки.

Гипотеза «Q8 KV ускорит длинный Inkling за счёт меньшего трафика» была проверена и **опровергнута текущим kernel path**: получено −35%. Это важный отрицательный результат, который сохраняется в истории.

---

# 18. Отклонённые и отложенные оптимизации

## 18.1. Отклонено измерениями

| Изменение | Модель | Причина отклонения |
|---|---|---|
| Q8_0 KV ради decode speed | Inkling | −35% TG на d53248 |
| Q8_0 KV ради decode speed | Qwen4 | −33,9% TG на 128K |
| MMVQ_PIPE=2/4/8 | Inkling | Все медленнее default |
| MMVQ_R=2 | Inkling | +0,5% после A/B/B/A, в пределах шума |
| Tensor split 40/60 | Inkling | 64,37 против ~65,2–65,6 |
| Tensor split 50/50 | Inkling | Нет устойчивого преимущества над 45/55 |
| Generic gfx906 patch | Qwen4 | Медленнее clean graphs OFF |
| HIP Graphs ON | Qwen4 | GPU Hang; риск стабильности системы |
| Default AllReduce | Qwen4 | GPU Hang |
| `ub2048` как daily default | Qwen4 | Минимальный прирост против `ub1024`, больше VRAM |

## 18.2. Подготовлено, но не измерено

### PR #33449 — gfx906 D=256 split-KV flash decoding

```text
Patch: /home/ffexy/qwen4-g906/pr33449.patch
SHA-256: 38739b495fcc27c8d84457fd9799284beeb2854e5bf027fea8cf9b47844ea4a0
Source copy: /home/ffexy/qwen4-g906/llama-fa-gcn
```

Целевые условия: D=256, GQA 4/6/8, Q8_0 K, Q8_0/Q4_0 V, `nq=1..16`. Dry-run и фактическое применение к отдельной копии прошли. **Сборка, backend quality и benchmark не выполнялись.**

Правильный будущий A/B: clean Q8 → PR Q8 при одинаковом KV, а не PR Q8 против clean F16. Q4_0 V — только после Q8_0 V и отдельной качественной проверки.

### MTP

Официальный Q8 sidecar скачан. Внешние H100 measurements автора модели показывают потенциал MTP, но не являются MI50-результатом. Будущий тест должен измерять и PP, и TG: известный HIP issue #31495 описывает возможную сильную PP-деградацию.

Начальная будущая гипотеза:

```text
-np 1
GGML_CUDA_DISABLE_GRAPHS=1
GGML_CUDA_ALLREDUCE=internal
--spec-type draft-mtp --spec-draft-n-max 1
```

Если стабильно — отдельно depth 2. Не смешивать MTP TG с plain decode.

### Свежие upstream-кандидаты

- PR #33448: Vega20 MMVQ-to-MMQ crossover для speculative verify, не plain decode.
- PR #33507 и #33504: соответствующие depth_mix/short-conv оптимизации уже присутствуют в форке; не применять повторно вслепую.
- PR #30344: D64/D256 FATTN tile changes, не доказанный вклад для Inkling D128.
- PR #31625: HIP fast-math только после numerical regression coverage.
- Issue #33762: ROCm H2D state-restore failure mode для будущего checkpoint/restore теста.

---

# 19. Готовые команды

## 19.1. Inkling daily 64K

```bash
bash ~/run-vega-forge-best.sh
```

## 19.2. Inkling long 96K

```bash
bash ~/run-vega-forge-long96k.sh
```

## 19.3. Inkling experimental 128K

```bash
bash ~/run-vega-forge-max128k.sh
```

Launcher печатает VRAM/thermal warning. Не использовать как default production profile.

## 19.4. Qwen4 проверенный сервер 32K

```bash
bash ~/run-qwen4-clean.sh
```

## 19.5. Qwen4 benchmark helper

```bash
CTK=f16 CTV=f16 UB=1024 DEPTHS=0,8192 REPS=3 \
  bash "$HOME/qwen4-g906/qwen4-bench.sh" \
  "$HOME/qwen4-g906/llama.cpp" qwen4-f16-short
```

Пример уже выполненного Q8 128K:

```bash
CTK=q8_0 CTV=q8_0 UB=1024 DEPTHS=131072 REPS=1 \
  bash "$HOME/qwen4-g906/qwen4-bench.sh" \
  "$HOME/qwen4-g906/llama.cpp" clean-q8kv-128k
```

Benchmark helper автоматически:

- задаёт internal AllReduce;
- отключает graphs;
- собирает VRAM/junction/power/sclk;
- останавливает контейнер при junction ≥105°C;
- удаляет benchmark container по exit trap.

---

# 20. Карта файлов и артефактов

## 20.1. Локальные файлы управляющего компьютера

| Файл | Назначение |
|---|---|
| `docs/VEGA-FORGE-2026-12-06.md` | Этот объединённый финальный отчёт |
| `.superpowers/qwen4-g906/inkling-validation-2026-12-06.md` | Детальный Inkling quality/performance report |
| `.superpowers/qwen4-g906/VEGA-FORGE-CONFIG.md` | Inkling exact config и server context report |
| `.superpowers/qwen4-g906/QWEN4-TEST-RESULT.md` | Ранний Qwen4 snapshot; не содержит поздних ub1024/long/Q8 результатов |
| `.superpowers/qwen4-g906/check-buf-per-device.patch` | Per-device/thread-local MMVQ check fix |
| `.superpowers/qwen4-g906/build-qwen4.sh` | Изолированная Qwen4 build helper |
| `.superpowers/qwen4-g906/qwen4-bench.sh` | Qwen4 benchmark + sensors + watchdog |
| `.superpowers/qwen4-g906/context-bench.sh` | Inkling real-server context benchmark |
| `.superpowers/qwen4-g906/run-vega-forge-*.sh` | Inkling launchers |
| `.superpowers/qwen4-g906/run-qwen4-clean.sh` | Проверенный Qwen4 32K server launcher |
| `vega-forge-staging/` | Draft-only publication docs, не полный source fork |
| `docs/superpowers/specs/2026-12-05-vega-forge-publication-design.md` | Публикационный план и ограничения |
| `huggingface-mi50-audit-validated.md` | Более ранний model/hardware audit, не сегодняшний performance result |

## 20.2. Серверные source/model paths

```text
/home/ffexy/slop-g906
/home/ffexy/slop-g906-checkfix
/home/ffexy/qwen4-g906/llama.cpp
/home/ffexy/qwen4-g906/llama-g906
/home/ffexy/qwen4-g906/llama-fa-gcn
/home/ffexy/qwen4-g906/pr33449.patch
/home/ffexy/inkling/Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf
/home/ffexy/Downloads/Qwen4-35B-A3B-heretic-Q4_K_M.gguf
/home/ffexy/Downloads/mtp-Qwen4-35B-A3B-heretic-Q8_0.gguf
```

## 20.3. Серверные результаты

```text
/home/ffexy/vega-forge-results/slop-g906-49f12e5/
/home/ffexy/vega-forge-results/slop-g906-49f12e5/full-context/
/home/ffexy/vega-forge-results/qwen4-15dd330/
```

Основные Inkling logs:

```text
backend-ops-q4k-q6k.log
mmvq-check.log
mmvq-check-original-nograph.log
mmvq-check-per-device.log
mmvq-check-final.log
hip-graph-on-tg128.log
hip-graph-off-tg128.log
allreduce_default-tg128.log
component-*.log
kv-f16-depth53248.log
kv-q8_0-depth53248.log
r2-abba-*.log
ts-*.log
```

Qwen4 latest logs:

```text
clean-q8kv-128k-bench.log
clean-q8kv-128k-sensors.log
clean-q8kv-128k-bench.exit.txt
```

---

# 21. GitHub и лицензии

## 21.1. Подтверждённое состояние

Локальный `vega-forge-staging`:

```text
Branch: vega-forge-drafts
Commits:
0314221 docs: set ffexy authorship and MIT license
e4b7054 docs: draft profiles and benchmark results
5e7a107 docs: audit public upstream sources
cff8b8b chore: initialize offline publication drafts
```

Все четыре commits имеют author/committer `ffexy <oilandrey7@gmail.com>`. Worktree чистый, remotes отсутствуют.

## 21.2. Что ещё нужно перед публикацией полного форка

1. Включить сервер и выполнить read-only audit реального `~/slop-g906`.
2. Создать отдельный чистый clone; не публиковать рабочую директорию напрямую.
3. Сохранить базовую историю `slop.cpp`, commit `49f12e52...`, patch provenance и все notices.
4. Просмотреть tracked/untracked files; модели, binaries, secrets и большие raw logs не включать.
5. Обновить старые draft profiles: сегодняшний Inkling 96K/128K использует F16 и internal AllReduce, а не старый предварительный 128K Q8/`40/60` профиль.
6. Обновить draft benchmarks сегодняшними результатами; удалить пометки «MMVQ_CHECK не завершён», заменив их точной историей двух ошибок и passing control.
7. Выполнить clean build из нового clone.
8. Проверить отсутствие Tailscale IP, паролей, tokens, SSH keys и персональных путей в публичной версии.
9. Создание даже private repository, push и visibility change требуют отдельного подтверждения пользователя.
10. Issue/PR для `slop.cpp`, `mi50-playground` или `llama.cpp` готовить только после review текста и адресата.

## 21.3. Кандидат на upstream contribution

Самый самостоятельный и полезный сегодняшний code contribution — не общий performance patch, а изолированный:

```text
d9701d3 ggml-cuda: make gfx906 MMVQ check multi-GPU safe
```

У него есть воспроизводимые failure modes, узкий diff и passing control. Для performance claims всё ещё нужны clean clone, расширенные backend tests и interleaved A/B.

---

# 22. Оставшиеся инженерные задачи

## Приоритет 1 — воспроизводимость

- Чистая сборка из обычного non-shared clone.
- Устранение `.git/objects/info/alternates` ошибок в isolated check build.
- Фиксация всех binary hashes и source hashes в публикационном snapshot.
- Обновление старых публикационных черновиков сегодняшними данными.

## Приоритет 2 — качество

- Полный backend coverage всех затронутых типов, не только Q4_K/Q6_K.
- Повтор PPL/KLD/top-token на exact `49f12e52` и long context.
- Batch 1 и long-context numerical checks.
- Для любого Ruby/Maya attention port — обязательный quality gate.

## Приоритет 3 — производительность

- Interleaved A/B/B/A full kernels против all-off на 0/13/53K.
- Kernel profiling: launches, host sync, AllReduce и PCIe traffic.
- Изолированный D256 PR #33449 Q8 A/B.
- MTP depth 1/2 с PP/TG и acceptance rate.
- DSpark code/prose отдельно от plain decode.
- Power cap 170/190 W только с watchdog и отдельным согласованием.

## Приоритет 4 — sustained stability

- Длительный server run и prompt-cache/checkpoint restore.
- Мониторинг обеих карт, VRAM, temperatures, power и sclk.
- Не использовать 128K Inkling как production до решения thermal/VRAM limits.
- Для Qwen4 строго сохранять graphs OFF/internal AllReduce до нового отдельного исследования причины hangs.

---

# 23. Финальный вывод

Сегодня VEGA FORGE перешёл от набора разрозненных журнальных экспериментов к двум зафиксированным и воспроизводимым направлениям:

1. **Inkling/`slop-g906`** — быстрый короткий decode, тщательно проверенные runtime optimizations, узкий numerical diagnostic fix и реальные серверные длинноконтекстные границы.
2. **Qwen4/clean upstream** — работающая новая модель на двух MI50, сильный PP, завершённый 128K F16, количественно измеренный ubatch и честно отклонённые нестабильные либо медленные варианты.

Главный методический результат: **ни один параметр не считается улучшением только потому, что он должен помочь теоретически.** Q8 KV уменьшил трафик и память, но замедлил decode; R=2 один раз показал рекорд, но не прошёл повтор; gfx906 patch помог Inkling и навредил Qwen4; graphs ускорили Inkling и уронили стабильность Qwen4.

Текущее состояние следует сохранить как есть. Следующий большой шаг — не случайная смена всех компонентов, а чистый публикационный snapshot и отдельные, узкие эксперименты с D256 attention, MTP и профилированием kernel launches.

**Reviving Vega. Engineering every token.**


---

# Приложение A. Дополнительные исторические измерения из публикационного черновика

Эти данные найдены в сохранённом `vega-forge-staging/docs/benchmarks.md`. Они предшествуют финальному замороженному `slop-g906` и не должны заменять более поздние A/B и серверные таблицы.

## A.1. `slop.cpp fe73834`, `llama-bench`

| Split | Тест | PP | TG |
|---|---|---:|---:|
| tensor `15/85` | pp4096 / tg128 | 645,14 ± 1,87 | 53,66 ± 0,53 |
| tensor `40/60` | pp32768 / tg64 | 634,96 ± 1,85 | 55,11 ± 0,75 |

Попытка tensor `20/80`, `-p 16384,32768`, `-ub 256` завершилась OOM после неполного `pp16384 = 606,93 ± 1,69`. Это неполный прогон, а не парный PP/TG результат.

## A.2. Ранние серверные результаты `slop.cpp fe73834`

| Split | Context | KV | `ub` | AllReduce | `prompt_n` | PP | TG |
|---|---:|---|---:|---|---:|---:|---:|
| tensor `45/55` | 65536 | F16 | 256 | Не зафиксирован | 13252 | 677,1 | 48,7 |
| tensor `45/55` | 65536 | F16 | 256 | Не зафиксирован | 52930 | 598,0 | 41,4 |
| tensor `45/55` | 65536 | F16 | 256 | internal | 13252 | 660,8 | 52,4 |
| tensor `45/55` | 65536 | F16 | 256 | internal | 52930 | 582,2 | 43,9 |
| tensor `45/55` | 65536 | F16 | 512 | internal | 52930 | 698,8 | 43,8 |
| tensor `45/55` | 98304 | F16 | 256 | Не зафиксирован | 92591 | 507,7 | 35,6 |
| tensor `40/60` | 131072 | Q8_0 | 256 | Не зафиксирован | 13252 | 674,1 | 40,2 |
| tensor `40/60` | 131072 | Q8_0 | 256 | Не зафиксирован | 52930 | 568,5 | 28,3 |
| tensor `40/60` | 131072 | Q8_0 | 256 | Не зафиксирован | 117139 | 446,8 | 19,1 |

Эти строки объясняют, откуда появились ранние профили и предположение о пользе internal AllReduce/`ub512`. Финальные сегодняшние результаты на замороженном `slop-g906` приведены в разделах 8–9.

## A.3. Ранние повторы `slop-g906` до финальной заморозки

| Режим | `prompt_n` | PP | TG |
|---|---:|---:|---:|
| gfx906 OFF, точный состав env требовал сверки | 52930 | 696,9 | 43,5 |
| gfx906 ON | 52930 | 695,7 | 44,9 |
| gfx906 ON | 13252 | 826,5 | 53,8 |
| gfx906 ON | 52930 | 705,1 | 44,9 |
| gfx906 ON | 13252 | 847,4 | 53,6 |
| gfx906 ON | 52930 | 701,0 | 44,5 |

Повторы не свёрнуты в среднее и не используются как самостоятельное доказательство прироста. Более поздние controlled tests дали полный набор 65,22 против all-off 62,37 tok/s в коротком decode.

# Приложение B. Дополнительные исследовательские данные

## B.1. Почему выбран именно Heretic

В сохранённом model research есть следующие авторские измерения `aimeri/Qwen4-35B-A3B-heretic`:

| Метрика автора | Heretic | Исходный Qwen4 |
|---|---:|---:|
| Refusals на 100 held-out prompts | 2/100 | 89/100 |
| KL divergence на 100 harmless prompts | 0,0450 | 0 по определению |

Это **не независимые измерения VEGA FORGE** и не оценка качества русского языка/coding. Выбор был сделан для performance baseline потому, что модель документирована, менее агрессивно изменена относительно комбинированной `heretic-uncensored`, имеет стандартный Q4_K_M и отдельные MTP/mmproj.

Рассматривались также `mradermacher/...heretic-uncensored-i1-GGUF`, `OpenUncensored/Qwen4-35B-A3B-Uncensored-GGUF` и другие свежие кванты. Популярность или более сильное снижение refusals не приравнивались к лучшему сохранению качества.

## B.2. Внешние MTP-измерения автора GGUF

На H100 NVL, Q4_K_M main + Q8_0 draft, greedy, thinking off, 400 generated tokens для трёх типов prompts:

| Draft depth | Story | Code | Technical explanation |
|---|---:|---:|---:|
| 1 | 1,20× | 1,44× | 1,31× |
| 2 | 1,14× | 1,54× | 1,38× |

Baseline без MTP на H100: 140/151/144 tok/s соответственно. Автор сообщает среднее ускорение около 1,35× для depth 2. **Это не результат MI50 и не основание обещать такой прирост на VEGA FORGE.**

## B.3. PR #33449 — внешний ориентир

В описании PR для MI50/Qwen3.8 заявлено около **+28,6% на 16K** и существенный прирост на 65K для специализированного D=256 split-KV decode. PR был закрыт из-за нежелания мейнтейнера сопровождать новый kernel, а не из-за задокументированного провала тестов. Это чужой результат на другой модели; собственный Qwen4 A/B ещё не выполнен.

## B.4. Свежие upstream commits для отдельного этапа

```text
fda623ac3 — Vega20 verify crossover
a105b1924 — MTP eh_proj одним matmul
0a069810e — MTP hidden normalization fix
```

Они не включались в сегодняшний clean `15dd330` A/B. Смешивать их с первым attention или MTP baseline нельзя.

# Приложение C. Дополнительное локальное хранилище сессии

Помимо Markdown-отчётов сохранились:

- полный `agents/main/wire.jsonl` текущей сессии;
- `agents/agent-0/wire.jsonl` … `agents/agent-4/wire.jsonl` с publication planning, upstream audit и независимыми review;
- `agents/main/file-history/` — предыдущие версии локальных файлов;
- `agents/main/tasks/*/output.log` — raw build/benchmark/download outputs;
- `agents/main/tool-results/` — большие поисковые выдачи, не поместившиеся непосредственно в контекст.

Пять agent logs относятся к publication workflow: два implementation, два review и один planning review. Они подтверждают, что ранние drafts были проверены на spec compliance и отсутствие секретов **на тот момент**, но не содержат новых производительных результатов.

**Важно для публикации:** директорию `.kimi-code/sessions/` целиком публиковать запрещено. В raw session history и metadata могут присутствовать Tailscale address, credentials и другие чувствительные входные данные, даже если итоговый Markdown их не содержит. На GitHub переносить только специально отобранные и повторно проверенные документы, patches и sanitized logs.
