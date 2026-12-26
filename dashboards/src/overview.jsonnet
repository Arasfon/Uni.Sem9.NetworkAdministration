local p = import 'panels.libsonnet';

local count = 'nginx_http_response_count_total';
local timeSum = 'nginx_http_response_time_seconds_sum';
local timeCount = 'nginx_http_response_time_seconds_count';
local histBucket = 'nginx_http_response_time_seconds_hist_bucket';

local layerFilter = 'job="nginx-log", env=~"$env", host=~"$host", route=~"$route", client=~"$client"';
local baseFilter = layerFilter + ', layer="front"';
local availFilter = 'job="nginx", env=~"$env"';
local availability(filter) =
  '(nginx_up{' + filter + '} * on(instance) up{' + filter + '} or on(instance) (up{' + filter + '} * 0))';
local frontAvail = availability(availFilter + ', layer="front"');
local backAvail = availability(availFilter + ', layer="back"');
local probeAvail = availability(availFilter);
local groupRatio(label, pattern, window='$__range') =
  local fn = if window == '$__range' then 'increase' else 'rate';
  local filter = if label == 'layer' then layerFilter else baseFilter;
  local den = 'sum by (' + label + ') (' + fn + '(' + count + '{' + filter + '}[' + window + ']))';
  local num = 'sum by (' + label + ') (' + fn + '(' + count + '{' + filter + ', status=~"' + pattern + '"}[' + window + ']))';
  '100 * (' + num + ' or (' + den + ' * 0)) / (' + den + ' > 0)';
local countStatus(pattern, window, fn) =
  local den = 'sum(' + fn + '(' + count + '{' + baseFilter + '}[' + window + ']))';
  local num = 'sum(' + fn + '(' + count + '{' + baseFilter + ', status=~"' + pattern + '"}[' + window + ']))';
  '(' + num + ' or (' + den + ' * 0)) and (' + den + ' > 0)';

local allRate = 'sum(rate(' + count + '{' + baseFilter + '}[$__rate_interval]))';
local allRange = 'sum(increase(' + count + '{' + baseFilter + '}[$__range]))';

local statusRatio(pattern) =
  '100 * (sum(rate(' + count + '{' + baseFilter + ', status=~"' + pattern + '"}[$__rate_interval])) or vector(0)) / (' + allRate + ' > 0)';

local statusRangeRatio(pattern) =
  '100 * (sum(increase(' + count + '{' + baseFilter + ', status=~"' + pattern + '"}[$__range])) or vector(0)) / (' + allRange + ' > 0)';

local routeTableExpr =
  local raw = 'round(sum by (client, host, route, origin, status) (increase(' + count + '{' + baseFilter + '}[$__range]))) > 0';
  local withPath =
    'label_replace(' +
    'label_replace(' +
    'label_replace(' + raw + ', "path", "Фронт → Внутренний NGINX → Python API", "origin", "python-api"), ' +
    '"path", "Фронт → Внутренний NGINX", "origin", "nginx-back"), ' +
    '"path", "Фронт", "origin", "nginx-front")';
  local withHintBase = 'label_join(' + withPath + ', "origin_status", ":", "origin", "status")';
  // Later matching rules override earlier hints, so apply the 5xx fallback first.
  local hints = [
    { pattern: '.*:2..', text: 'Успешный ответ' },
    { pattern: '.*:(401|403)', text: 'Проверить авторизацию / доступ' },
    { pattern: '.*:(400|404|405)', text: 'Маршрут или запрос клиента' },
    { pattern: '.*:429', text: 'Проверить лимит запросов' },
    { pattern: '.*:5..', text: 'Проверить журналы NGINX и upstream' },
    { pattern: 'python-api:5..', text: 'Ответ приложения' },
    { pattern: 'nginx-front:502', text: 'Проверить соединение с внутренним NGINX' },
    { pattern: 'nginx-back:504', text: 'Проверить время ответа API' },
  ];
  std.foldl(
    function(expr, hint)
      'label_replace(%s, "hint", "%s", "origin_status", "%s")' % [expr, hint.text, hint.pattern],
    hints,
    withHintBase,
  );

p.dashboard(
  uid='nginx-overview',
  title='NGINX Unified Dashboard',
  tags=['nginx', 'overview', 'unified'],
  templating=[
    { name: 'prom', label: 'Источник', type: 'datasource', query: 'prometheus',
      current: { text: 'Prometheus', value: 'prometheus' }, refresh: 1 },
    p.queryVar('env', 'Контур', 'label_values(' + count + '{job="nginx-log", layer="front"}, env)') + { allValue: '.*' },
    p.queryVar('host', 'Хост', 'label_values(' + count + '{job="nginx-log", layer="front", env=~"$env"}, host)') + { allValue: '.*' },
    p.queryVar('client', 'Клиент', 'label_values(' + count + '{job="nginx-log", layer="front", env=~"$env", host=~"$host"}, client)') + { allValue: '.*' },
    p.queryVar('route', 'Маршрут', 'label_values(' + count + '{job="nginx-log", layer="front", env=~"$env", host=~"$host", client=~"$client"}, route)') + { allValue: '.*' },
  ],
  panels=[
    // ===== Экран 1: Текущее состояние и локализация проблемы =====
    p.statPanel(
      id=1,
      title='Входной NGINX',
      expr=frontAvail,
      gridPos={ h: 4, w: 4, x: 0, y: 0 },
      thresholds=p.availThresholds,
      mappings=p.availMappings,
      noValue='Нет выборки',
      description='Текущая доступность входного NGINX (nginx_up * up).',
    ),
    p.statPanel(
      id=2,
      title='Внутренний NGINX',
      expr=backAvail,
      gridPos={ h: 4, w: 4, x: 4, y: 0 },
      thresholds=p.availThresholds,
      mappings=p.availMappings,
      noValue='Нет выборки',
      description='Текущая доступность внутреннего NGINX.',
    ),
    p.statPanel(
      id=3,
      title='Экспортер журналов',
      expr='up{job="nginx-log", env=~"$env"}',
      gridPos={ h: 4, w: 4, x: 8, y: 0 },
      thresholds=p.availThresholds,
      mappings=p.availMappings,
      noValue='Нет выборки',
      description='Текущая доступность prometheus-nginxlog-exporter (up{job="nginx-log"}).',
    ),
    p.statPanel(
      id=4,
      title='Входящий поток',
      expr=allRate,
      gridPos={ h: 4, w: 4, x: 12, y: 0 },
      unit='reqps',
      decimals=1,
      description='Текущая интенсивность запросов в секунду за $__rate_interval.',
    ),
    p.statPanel(
      id=5,
      title='Ошибки клиента · 4xx',
      expr=statusRatio('4..'),
      gridPos={ h: 4, w: 2, x: 16, y: 0 },
      unit='percent',
      decimals=1,
      thresholds=p.warnRatioThresholds,
      description='Текущая доля ответов 4xx относительно всего трафика.',
    ),
    p.statPanel(
      id=6,
      title='Ошибки сервера · 5xx',
      expr=statusRatio('5..'),
      gridPos={ h: 4, w: 2, x: 20, y: 0 },
      unit='percent',
      decimals=1,
      thresholds=p.warnRatioThresholds,
      description='Текущая доля ответов 5xx относительно всего трафика.',
    ),
    p.timeseriesPanel(
      id=7,
      title='Кто ответил клиенту · запросы/с',
      expr='sum by (origin) (rate(' + count + '{' + baseFilter + '}[$__rate_interval]))',
      legendFormat='{{origin}}',
      gridPos={ h: 8, w: 12, x: 0, y: 4 },
      unit='reqps',
      description='Интенсивность ответов по источнику (origin).',
    ),
    p.timeseriesPanel(
      id=8,
      title='Где возникли 5xx · запросы/с',
      expr='sum by (origin) (rate(' + count + '{' + baseFilter + ', status=~"5.."}[$__rate_interval]))',
      legendFormat='{{origin}}',
      gridPos={ h: 8, w: 12, x: 12, y: 4 },
      unit='reqps',
      description='Интенсивность серверных ошибок 5xx в разрезе источника ответа (origin).',
    ),
    p.tablePanel(
      id=9,
      title='Маршруты за выбранный период · по ответам фронта',
      expr=routeTableExpr,
      gridPos={ h: 9, w: 24, x: 0, y: 12 },
      sortField='HTTP',
      sortDesc=true,
      description='Оценка количества запросов (increase за $__range) с указанием источника ответа и подсказки, где проверять.',
      organize={
        excludeByName: {
          Time: true,
          origin: true,
          origin_status: true,
        },
        indexByName: {
          host: 0,
          route: 1,
          client: 2,
          path: 3,
          status: 4,
          hint: 5,
          Value: 6,
        },
        renameByName: {
          host: 'Хост',
          route: 'Маршрут',
          client: 'Клиент',
          path: 'Путь до источника ответа',
          status: 'HTTP',
          hint: 'Где проверять',
          Value: 'Запросы ≈',
        },
      },
      defaults={ decimals: 0 },
      overrides=[
        {
          matcher: { id: 'byName', options: 'HTTP' },
          properties: [
            { id: 'custom.cellOptions', value: { type: 'color-text' } },
            {
              id: 'thresholds',
              value: {
                mode: 'absolute',
                steps: [
                  { color: 'green', value: null },
                  { color: 'orange', value: 400 },
                  { color: 'red', value: 500 },
                ],
              },
            },
          ],
        },
      ],
    ),
    p.timeseriesPanel(
      id=10,
      title='Входящий поток по прокси · запросы/с',
      expr='sum by (layer) (rate(' + count + '{' + layerFilter + '}[$__rate_interval]))',
      legendFormat='{{layer}}',
      gridPos={ h: 8, w: 12, x: 0, y: 21 },
      unit='reqps',
      description='Входящий поток запросов на каждом экземпляре NGINX.',
    ),
    p.timeseriesPanel(
      id=11,
      title='Среднее время ответа · по маршрутам',
      expr='1000 * (sum by (route) (rate(' + timeSum + '{' + baseFilter + '}[$__rate_interval])) / (sum by (route) (rate(' + timeCount + '{' + baseFilter + '}[$__rate_interval])) > 0))',
      legendFormat='{{route}}',
      gridPos={ h: 8, w: 12, x: 12, y: 21 },
      unit='ms',
      description='Средняя задержка ответа (sum / count) по маршрутам.',
    ),

    p.statPanel(id=32, title='4xx · запросов/с', expr=countStatus('4..', '$__rate_interval', 'rate'),
      gridPos={h:4,w:2,x:18,y:0}, unit='reqps', decimals=1),
    p.statPanel(id=33, title='5xx · запросов/с', expr=countStatus('5..', '$__rate_interval', 'rate'),
      gridPos={h:4,w:2,x:22,y:0}, unit='reqps', decimals=1),
    // ===== Экран 2: Качество обслуживания =====
    p.gaugePanel(
      id=12,
      title='Успешные ответы · 2xx (за период)',
      expr=statusRangeRatio('2..'),
      gridPos={ h: 5, w: 3, x: 0, y: 29 },
      thresholds=p.okRatioThresholds,
      description='Доля ответов 2xx за выбранный период ($__range).',
    ),
    p.gaugePanel(
      id=13,
      title='Ответы ≤ 250 мс (за период)',
      expr='100 * (sum(increase(' + histBucket + '{' + baseFilter + ', le="0.25"}[$__range])) or vector(0)) / (sum(increase(' + timeCount + '{' + baseFilter + '}[$__range])) > 0)',
      gridPos={ h: 5, w: 3, x: 6, y: 29 },
      thresholds=p.okRatioThresholds,
      description='Доля ответов быстрее или равных 250 мс за выбранный период.',
    ),
    p.gaugePanel(
      id=14,
      title='Фронт · доступность (за период)',
      expr='100 * avg_over_time(' + frontAvail + '[$__range:3s])',
      gridPos={ h: 5, w: 6, x: 12, y: 29 },
      thresholds=p.okRatioThresholds,
      description='Средний процент успешных проверок nginx_up для входного NGINX за выбранный период.',
    ),
    p.gaugePanel(
      id=15,
      title='Внутренний NGINX · доступность',
      expr='100 * avg_over_time(' + backAvail + '[$__range:3s])',
      gridPos={ h: 5, w: 6, x: 18, y: 29 },
      thresholds=p.okRatioThresholds,
      description='Средний процент успешных проверок nginx_up для внутреннего NGINX.',
    ),
    p.pieChartPanel(
      id=16,
      title='Распределение HTTP-кодов (за период)',
      expr='round(sum by (status) (increase(' + count + '{' + baseFilter + '}[$__range]))) > 0',
      legendFormat='{{status}}',
      gridPos={ h: 8, w: 8, x: 0, y: 34 },
      description='Доли кодов ответа HTTP за выбранный период.',
    ),
    p.barGaugePanel(
      id=17,
      title='Ошибки 5xx · доля внутри хоста',
      expr=groupRatio('host', '5..'),
      legendFormat='{{host}}',
      gridPos={ h: 8, w: 8, x: 8, y: 34 },
      thresholds=p.warnRatioThresholds,
      description='Процент ответов 5xx внутри каждого виртуального хоста за выбранный период.',
    ),
    p.barGaugePanel(
      id=18,
      title='Ошибки 4xx · доля внутри группы клиентов',
      expr=groupRatio('client', '4..'),
      legendFormat='{{client}}',
      gridPos={ h: 8, w: 8, x: 16, y: 34 },
      thresholds=p.warnRatioThresholds,
      description='Процент ответов 4xx внутри каждой группы клиентов за выбранный период.',
    ),
    p.multiTimeseriesPanel(
      id=19,
      title='Доли ответов по классам HTTP',
      targets=[
        p.target('A', statusRatio('2..'), '2xx'),
        p.target('B', statusRatio('3..'), '3xx'),
        p.target('C', statusRatio('4..'), '4xx'),
        p.target('D', statusRatio('5..'), '5xx'),
      ],
      gridPos={ h: 7, w: 8, x: 0, y: 42 },
      unit='percent',
      description='Динамика процентных долей классов 2xx/3xx/4xx/5xx во времени.',
    ),
    p.timeseriesPanel(
      id=20,
      title='502 · кто сформировал ответ',
      expr='100 * (sum by (origin) (rate(' + count + '{' + baseFilter + ', status="502"}[$__rate_interval])) or (sum by (origin) (rate(' + count + '{' + baseFilter + '}[$__rate_interval])) * 0)) / scalar(' + allRate + ' > 0)',
      legendFormat='{{origin}}',
      gridPos={ h: 7, w: 8, x: 8, y: 42 },
      unit='percent',
      description='Доля ответов 502 от каждого источника (origin) в общем входящем потоке.',
    ),
    p.timeseriesPanel(
      id=21,
      title='Доля ответов дольше 250 мс',
      expr='100 - 100 * (sum(rate(' + histBucket + '{' + baseFilter + ', le="0.25"}[$__rate_interval])) / (sum(rate(' + timeCount + '{' + baseFilter + '}[$__rate_interval])) > 0))',
      legendFormat='Все маршруты',
      gridPos={ h: 7, w: 8, x: 16, y: 42 },
      unit='percent',
      description='Доля ответов медленнее 250 мс во времени.',
    ),

    p.statPanel(id=34, title='2xx · запросы за период', expr=countStatus('2..', '$__range', 'increase'),
      gridPos={h:5,w:3,x:3,y:29}, decimals=0),
    p.statPanel(id=35, title='≤ 250 мс · запросы за период',
      expr='sum(increase(' + histBucket + '{' + baseFilter + ', le="0.25"}[$__range]))',
      gridPos={h:5,w:3,x:9,y:29}, decimals=0),
    // ===== Экран 3: Задержки и нагрузка =====
    p.statPanel(
      id=22,
      title='P50 · время ответа',
      expr='1000 * (histogram_quantile(0.50, sum by (le) (rate(' + histBucket + '{' + baseFilter + '}[$__rate_interval]))))',
      gridPos={ h: 4, w: 6, x: 0, y: 49 },
      unit='ms',
      decimals=2,
      description='Медианное время ответа (P50) за $__rate_interval.',
    ),
    p.statPanel(
      id=23,
      title='P95 · время ответа',
      expr='1000 * (histogram_quantile(0.95, sum by (le) (rate(' + histBucket + '{' + baseFilter + '}[$__rate_interval]))))',
      gridPos={ h: 4, w: 6, x: 6, y: 49 },
      unit='ms',
      decimals=2,
      description='95-й перцентиль времени ответа (P95) за $__rate_interval.',
    ),
    p.statPanel(
      id=24,
      title='P99 · время ответа',
      expr='1000 * (histogram_quantile(0.99, sum by (le) (rate(' + histBucket + '{' + baseFilter + '}[$__rate_interval]))))',
      gridPos={ h: 4, w: 6, x: 12, y: 49 },
      unit='ms',
      decimals=2,
      description='99-й перцентиль времени ответа (P99) за $__rate_interval.',
    ),
    p.statPanel(
      id=25,
      title='Ответы дольше 1 секунды',
      expr='100 - 100 * (sum(increase(' + histBucket + '{' + baseFilter + ', le="1"}[$__range])) / (sum(increase(' + timeCount + '{' + baseFilter + '}[$__range])) > 0))',
      gridPos={ h: 4, w: 6, x: 18, y: 49 },
      unit='percent',
      decimals=1,
      thresholds=p.warnRatioThresholds,
      description='Доля ответов дольше 1 секунды за выбранный период.',
    ),
    p.barGaugePanel(
      id=26,
      title='Маршруты · доля трафика',
      expr='100 * sum by (route) (increase(' + count + '{' + baseFilter + '}[$__range])) / scalar(' + allRange + ' > 0)',
      legendFormat='{{route}}',
      gridPos={ h: 8, w: 8, x: 0, y: 53 },
      thresholds={ mode: 'absolute', steps: [{ color: 'blue', value: null }] },
      description='Доля каждого маршрута в общем входящем трафике за выбранный период.',
    ),
    p.barGaugePanel(
      id=27,
      title='Маршруты · доля 5xx',
      expr=groupRatio('route', '5..'),
      legendFormat='{{route}}',
      gridPos={ h: 8, w: 8, x: 8, y: 53 },
      thresholds=p.warnRatioThresholds,
      description='Процент ответов 5xx внутри каждого маршрута за выбранный период.',
    ),
    p.barGaugePanel(
      id=28,
      title='Маршруты · доля медленных ответов (> 250 мс)',
      expr='100 - 100 * (sum by (route) (increase(' + histBucket + '{' + baseFilter + ', le="0.25"}[$__range])) / (sum by (route) (increase(' + timeCount + '{' + baseFilter + '}[$__range])) > 0))',
      legendFormat='{{route}}',
      gridPos={ h: 8, w: 8, x: 16, y: 53 },
      thresholds=p.warnRatioThresholds,
      description='Процент ответов медленнее 250 мс внутри каждого маршрута.',
    ),
    p.timeseriesPanel(
      id=29,
      title='Доступность прокси · история',
      expr='100 * ' + probeAvail,
      legendFormat='{{layer}}',
      gridPos={ h: 8, w: 8, x: 0, y: 61 },
      unit='percent',
      description='История доступности NGINX (100% — доступен, 0% — отказ).',
    ),
    p.timeseriesPanel(
      id=30,
      title='5xx · доля на каждом прокси',
      expr=groupRatio('layer', '5..', '$__rate_interval'),
      legendFormat='{{layer}}',
      gridPos={ h: 8, w: 8, x: 8, y: 61 },
      unit='percent',
      description='Процент 5xx на каждом прокси относительно собственного трафика.',
    ),
    p.timeseriesPanel(
      id=31,
      title='Активные соединения · по прокси',
      expr='nginx_connections_active{' + availFilter + '}',
      legendFormat='{{layer}}',
      gridPos={ h: 8, w: 8, x: 16, y: 61 },
      unit='short',
      description='Число активных соединений NGINX из stub_status.',
    ),
    p.timeseriesPanel(id=36, title='Пропуски сбора · экспортёры',
      expr='1 - up{job=~"nginx|nginx-log", env=~"$env"}',
      legendFormat='{{job}} {{layer}}', gridPos={h:6,w:24,x:0,y:69}, unit='short',
      description='1 — ошибка опроса экспортёра; отсутствие серии означает отсутствие данных.'),
  ],
)
