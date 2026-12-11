local p = import 'panels.libsonnet';

local alertThresholds = {
  mode: 'absolute',
  steps: [
    { color: 'green', value: null },
    { color: 'yellow', value: 1 },
    { color: 'red', value: 10 },
  ],
};

p.dashboard(
  uid='nginx-security',
  title='NGINX Security & Anomalies',
  tags=['nginx', 'security'],
  templating=[
    p.queryVar('host', 'Virtual Host', 'label_values(nginx_http_response_count_total, host)'),
  ],
  panels=[
    p.statPanel(
      id=1,
      title='Auth Failures (401/403, 5m)',
      expr='round(sum(increase(nginx_http_response_count_total{host=~"$host", status=~"401|403"}[5m])))',
      gridPos={ h: 4, w: 8, x: 0, y: 0 },
      thresholds=alertThresholds,
    ),
    p.statPanel(
      id=2,
      title='Not Found (404, 5m)',
      expr='round(sum(increase(nginx_http_response_count_total{host=~"$host", status="404"}[5m])))',
      gridPos={ h: 4, w: 8, x: 8, y: 0 },
      thresholds=alertThresholds,
    ) + {
      description: 'Missing pages, broken links and probing can all return 404. Compare the route and request log to investigate.',
    },
    p.statPanel(
      id=3,
      title='Server Errors (5xx, 5m)',
      expr='round(sum(increase(nginx_http_response_count_total{host=~"$host", status=~"5.."}[5m])))',
      gridPos={ h: 4, w: 8, x: 16, y: 0 },
      thresholds=alertThresholds,
    ),
    p.multiTimeseriesPanel(
      id=4,
      title='Auth Failures (401/403) vs Not Found (404)',
      targets=[
        p.target('A', 'sum by (host, route, status) (rate(nginx_http_response_count_total{host=~"$host", status=~"401|403"}[1m]))', '{{host}}{{route}} [{{status}}]'),
        p.target('B', 'sum by (host, route) (rate(nginx_http_response_count_total{host=~"$host", status="404"}[1m]))', '{{host}}{{route}} [404]'),
      ],
      gridPos={ h: 8, w: 12, x: 0, y: 4 },
      unit='reqps',
    ),
    p.timeseriesPanel(
      id=5,
      title='Client Misconfiguration (400/405) & Rate-Limit (429)',
      expr='sum by (host, route, method, status) (rate(nginx_http_response_count_total{host=~"$host", status=~"400|405|429"}[1m]))',
      legendFormat='{{method}} {{host}}{{route}} [{{status}}]',
      gridPos={ h: 8, w: 12, x: 12, y: 4 },
      unit='reqps',
    ),
    p.tablePanel(
      id=6,
      title='Anomalous Requests Breakdown (4xx & 5xx, last 5m)',
      expr='round(sum by (host, route, method, status) (increase(nginx_http_response_count_total{host=~"$host", status=~"4..|5.."}[5m])))',
      gridPos={ h: 8, w: 24, x: 0, y: 12 },
    ),
  ],
)
