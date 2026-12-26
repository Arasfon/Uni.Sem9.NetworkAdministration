local dashboard = import '../src/overview.jsonnet';
local checks = [{ id: 6, labels: '{}' }, { id: 27, labels: '{route="api"}' }, { id: 18, labels: '{client="partner"}' }];
local expression(id) = std.foldl(
  function(expr, pair) std.strReplace(expr, pair[0], pair[1]),
  [['$__range', '5m'], ['$env', '.*'], ['$host', '.*'], ['$route', '.*'], ['$client', '.*']],
  [p.targets[0].expr for p in dashboard.panels if p.id == id][0]);
{
  rule_files: [], evaluation_interval: '1m',
  tests: [
    { name: test.name, interval: '1m',
      input_series: [
        { series: 'nginx_http_response_count_total{job="nginx-log",env="lab",host="api.lab",route="api",client="partner",layer="front",status="' + entry[0] + '"}',
          values: '0+' + std.toString(entry[1]) + 'x5' }
        for entry in [['200', test.success], ['400', test.errors], ['500', test.errors]] if entry[1] != null
      ] + (if test.success != null && test.success > 0 then [
        { series: 'nginx_http_response_count_total{job="nginx-log",env="lab",host="api.lab",route="api",client="partner",layer="back",status="500"}', values: '0+100x5' },
      ] else []),
      promql_expr_test: [
        { expr: expression(check.id), eval_time: '5m',
          exp_samples: if test.percent == null then [] else [{ labels: check.labels, value: test.percent }] }
        for check in checks
      ],
    }
    for test in [
      { name: 'traffic', success: 16, errors: 2, percent: 10 },
      { name: 'no errors', success: 20, errors: null, percent: 0 },
      { name: 'no traffic', success: 0, errors: null, percent: null },
      { name: 'missing metric', success: null, errors: null, percent: null },
    ]
  ],
}
