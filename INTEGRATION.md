# Интеграция лабораторного стенда

## Что объединено

Базовая версия общего репозитория: upstream main, коммит `171c0a9`.
Интеграция использует наработки одногруппников: PR #30 (AlexeyMunicin, две инстанции),
#39 и #40 (zakamichail, источник ответа и точные маршруты), #41 (TheVectorGC,
два stub-экспортера), #42 (sychnico, дополнительный профиль нагрузки).
PR #37 и #38 были изучены по диффам, но загрузить их полные ветки не удалось;
соответствующие требования к меткам и расчетам адаптированы в интеграционной версии.
Это объединение и согласование группового кода, а не заявление об авторстве всех компонентов.
Перед публикацией следует сверить актуальные PR с main.

## Топология и точные маршруты

- Внешний NGINX: systemd `nginx.service`, порт 80, PID /run/nginx-front.pid.
- Внутренний NGINX: `nginx-back.service`, 127.0.0.1:8081, отдельный PID,
  каталоги временных файлов и журналы.
- Python: `lab-backend.service`, 127.0.0.1:8080.
- Front/back stub_status: 7443/7444; exporters 9113/9114; общий log exporter 4040.
- Prometheus: 9090, интервал 3 секунды, env=lab; Grafana: 3000.
- JSON-логи front/back: /var/log/nginx/requests.json.log и back-requests.json.log.
  Короткие логи: access.log и back-access.log. Метрики обоих слоев имеют одинаковое
  имя после relabel, различаются по layer. Общий поток только layer=front.

| Host | Path | Результат | Источник |
| --- | --- | --- | --- |
| app.lab | / | 200 HTML | nginx-back |
| app.lab | /health | 200 | nginx-front |
| api.lab | /api GET/POST | 200 | python-api |
| api.lab | /api DELETE/PUT | 405 | nginx-front |
| api.lab | /admin | 403 | nginx-front |
| api.lab | /fault?code=500 или 502 | 500/502 | python-api |
| api.lab | /slow?delay=0.3 | 200 | python-api |
| api.lab | /slow?delay=3 | 504 | nginx-back |
| api.lab | /api (back остановлен) | 502 | nginx-front |
| Другой host или путь, например /api-test | / | 404 | nginx-front |

Уже добавленные дополнительные маршруты api.lab /login и /limited сохранены
для совместимости; в ограниченном наборе route они маркируются unknown.
Вариант использует исходную область сети лаборатории, адреса и порты можно
согласованно изменить в Ansible и профилях.

## Проверка перед объединением

Из корня проекта (WSL2/Linux с инструментами проекта):

```bash
make test
make dashboards-check
make molecule
```

Molecule содержит запросы к обоим хостам и неизвестному хосту, проверку
сквозного ID и обоих журналов, проверку обеих групп метрик, а также остановку
только внутреннего NGINX с восстановлением сервиса в always.

После развертывания на server-A:
```bash
curl -i -H 'Host: app.lab' http://127.0.0.1/health
curl -i -H 'Host: api.lab' -H 'X-Lab-Client: partner' -H 'X-Request-ID: check-502' 'http://127.0.0.1/fault?code=502'
curl -i -H 'Host: api.lab' 'http://127.0.0.1/slow?delay=3'
sudo grep check-502 /var/log/nginx/{requests,back-requests}.json.log
sudo journalctl -u lab-backend -o cat | grep check-502
```

На client-B:
```bash
traffic-simulator run /opt/traffic-simulator/profiles/proxy_chain.yaml --jsonl ~/chain.jsonl
traffic-simulator run /opt/traffic-simulator/profiles/demo_full.yaml --jsonl ~/demo.jsonl
```

В Grafana откройте NGINX Unified Dashboard, выберите env=lab и нужные
host, client, route. Дайте Prometheus собрать несколько отсчетов до начала
и после завершения нагрузки. Сравните ошибки 502/504 по origin.

## Проверено при подготовке

- pytest: 71 тест пройден локально (Python 3.12, установленные зависимости).
- Ruff: без ошибок в traffic/src и traffic/tests.
- Jsonnet: успешная генерация, синтаксическая проверка PromQL.
- Ansible: syntax-check converge.yml и verify.yml, чтение YAML/HCL.
- Полный запуск Docker/Molecule, реальных NGINX, Prometheus и Grafana
  в этом окружении не проводился; окончательное подтверждение после CI.
