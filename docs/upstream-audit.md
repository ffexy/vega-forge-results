# Публичный аудит upstream-источников

Дата получения данных: **2026-12-05 (Europe/Moscow)**. Использовались только публичные GitHub REST API через доступный аутентифицированный `gh api` в read-only режиме. Удалённый `ffexyPC` и локальная история `slop-g906` не использовались.

`default_branch` и поле `license` взяты из метаданных репозитория. HEAD определён отдельным запросом `commits/<default_branch>`; `sha` ниже зафиксированы на дату проверки. Тексты лицензий декодированы локально из base64-поля `content` ответа Contents API. Ссылки на коммиты и файлы закрепляют проверенные версии, но не останавливают движение веток.

## Сводка

| Upstream | Default branch | HEAD / базовый SHA на 2026-12-05 | Лицензия корневого `LICENSE` |
|---|---|---|---|
| [thejacer/slop.cpp](https://github.com/thejacer/slop.cpp) | `main` | [`fe738342866d4d9719ddeb0bc0c26229a380c7fa`](https://github.com/thejacer/slop.cpp/commit/fe738342866d4d9719ddeb0bc0c26229a380c7fa) — HEAD `main` и полный SHA заданного базового `fe73834` | **MIT** (`MIT License`), [LICENSE на этом коммите](https://github.com/thejacer/slop.cpp/blob/fe738342866d4d9719ddeb0bc0c26229a380c7fa/LICENSE) |
| [G0ldd1/mi50-playground](https://github.com/G0ldd1/mi50-playground) | `main` | [`4dcb02f48b374eddba4efe3b86e37a8d1fedcd78`](https://github.com/G0ldd1/mi50-playground/commit/4dcb02f48b374eddba4efe3b86e37a8d1fedcd78) — HEAD `main`; базовый коммит брифом не задан | **MIT** (`MIT License`), [LICENSE на этом коммите](https://github.com/G0ldd1/mi50-playground/blob/4dcb02f48b374eddba4efe3b86e37a8d1fedcd78/LICENSE) |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | `master` | [`489b7443e8611f256bef3bdd0d3344ec4510060d`](https://github.com/ggml-org/llama.cpp/commit/489b7443e8611f256bef3bdd0d3344ec4510060d) — HEAD `master`; это не установленный базовый коммит `slop-g906` | **MIT** (`MIT License`), [LICENSE на этом коммите](https://github.com/ggml-org/llama.cpp/blob/489b7443e8611f256bef3bdd0d3344ec4510060d/LICENSE) |

## Подтверждения по репозиториям

### `thejacer/slop.cpp`

- [Метаданные репозитория](https://api.github.com/repos/thejacer/slop.cpp) вернули `default_branch=main`, `license.spdx_id=MIT`, `license.name=MIT License`, `archived=false`, `disabled=false` и `has_issues=true`.
- [Коммит `fe73834`](https://github.com/thejacer/slop.cpp/commit/fe738342866d4d9719ddeb0bc0c26229a380c7fa) разрешился в полный SHA `fe738342866d4d9719ddeb0bc0c26229a380c7fa`; отдельный запрос HEAD `main` вернул тот же SHA. Его родитель по API — [`edf69dee0f15d32e3eac8e6fc4968bc204cf9a36`](https://github.com/thejacer/slop.cpp/commit/edf69dee0f15d32e3eac8e6fc4968bc204cf9a36).
- Корневой `LICENSE` существует; blob SHA — `e7dca554bcb802f98408383a864404e3aa4eacca`. Декодированный текст начинается с `MIT License` и содержит уведомление `Copyright (c) 2023-2026 The ggml authors`: [источник](https://github.com/thejacer/slop.cpp/blob/fe738342866d4d9719ddeb0bc0c26229a380c7fa/LICENSE).
- Описание репозитория в API называет проект форком `llama.cpp` для 2× AMD MI50/gfx906. Это заявление автора в публичных метаданных, а не доказанная этим аудитом связь с локальной историей `slop-g906`.

### `G0ldd1/mi50-playground`

- [Метаданные репозитория](https://api.github.com/repos/G0ldd1/mi50-playground) вернули `default_branch=main`, `license.spdx_id=MIT`, `license.name=MIT License`, `archived=false`, `disabled=false` и `has_issues=true`.
- HEAD `main` — [`4dcb02f48b374eddba4efe3b86e37a8d1fedcd78`](https://github.com/G0ldd1/mi50-playground/commit/4dcb02f48b374eddba4efe3b86e37a8d1fedcd78).
- Запрошенный корневой список `contents` содержит `LICENSE`; последующий запрос `contents/LICENSE` завершился успешно (HTTP 200), **не 404**. Blob SHA — `7cf2d3348c3497096833b428a09ce9da608b19dc`.
- Декодированный [LICENSE](https://github.com/G0ldd1/mi50-playground/blob/4dcb02f48b374eddba4efe3b86e37a8d1fedcd78/LICENSE) начинается с `MIT License` и содержит два уведомления: `Copyright (c) 2026 Peasant Smith and the Project Maya contributors` и `Copyright (c) 2026 Niko1221 and the Strata contributors`.

### `ggml-org/llama.cpp`

- [Метаданные репозитория](https://api.github.com/repos/ggml-org/llama.cpp) вернули `default_branch=master`, `license.spdx_id=MIT`, `license.name=MIT License`, `archived=false`, `disabled=false` и `has_issues=true`.
- HEAD `master` на момент проверки — [`489b7443e8611f256bef3bdd0d3344ec4510060d`](https://github.com/ggml-org/llama.cpp/commit/489b7443e8611f256bef3bdd0d3344ec4510060d). Этот SHA фиксирует состояние публичного upstream для аудита, но не назначается базой локального форка.
- Корневой [LICENSE](https://github.com/ggml-org/llama.cpp/blob/489b7443e8611f256bef3bdd0d3344ec4510060d/LICENSE) существует; blob SHA — `e7dca554bcb802f98408383a864404e3aa4eacca`. Декодированный текст — `MIT License` с уведомлением `Copyright (c) 2023-2026 The ggml authors`.

## Ограничения публичной проверки

- Это снимок публичных ответов API на указанную дату. Ветки могут измениться; выводы о HEAD относятся только к перечисленным SHA.
- Лицензионный вывод ограничен полем GitHub `license` и корневым файлом `LICENSE` на указанных коммитах. Он не является аудитом всех вложенных компонентов, зависимостей или дополнительных уведомлений и не доказывает отсутствие других лицензионных файлов.
- Ни один из проверенных путей `LICENSE` не вернул 404. Если такой ответ появится при последующей проверке, он будет фактом только для конкретного репозитория, пути и ref, а не доказательством отсутствия лицензии в другом месте.
- Публичные API не могут подтвердить состав, авторство, неопубликованные изменения или фактическую родословную локального `slop-g906`. Данные draft-репозитория также не являются его исходной историей.

## Вопросы для Task 3 / локального серверного аудита

1. Совпадает ли локальный `slop-g906` с публичным `fe738342866d4d9719ddeb0bc0c26229a380c7fa`; если нет, какие локальные коммиты, ветки и незакоммиченные изменения отличаются?
2. Какой коммит `ggml-org/llama.cpp` является фактическим базовым/merge-base локальной истории? Наблюдаемый HEAD `489b7443e8611f256bef3bdd0d3344ec4510060d` нельзя подставлять вместо результата локальной проверки.
3. Какие конкретные файлы и коммиты `G0ldd1/mi50-playground` вошли в `slop-g906`, и совпадают ли они с проверенным HEAD `4dcb02f48b374eddba4efe3b86e37a8d1fedcd78` либо требуют отдельных исторических SHA?
4. Сохранены ли в публикуемом дереве тексты MIT, все относящиеся к заимствованиям copyright/permission notices и возможные дополнительные notices вложенных компонентов?
5. Есть ли на сервере неопубликованные или иные upstream-источники, которые невозможно обнаружить по этим трём публичным репозиториям?
