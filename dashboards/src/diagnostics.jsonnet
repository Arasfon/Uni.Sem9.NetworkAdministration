local p = import 'panels.libsonnet';

p.dashboard(
  uid='nginx-diagnostics',
  title='NGINX HTTP Diagnostics',
  tags=['nginx', 'diagnostics'],
  templating=[
    p.queryVar('role', 'Proxy Role', 'label_values(nginx_http_response_count_total, role)'),
    p.queryVar('host', 'Virtual Host', 'label_values(nginx_http_response_count_total, host)'),
    p.queryVar('route', 'Route', 'label_values(nginx_http_response_count_total{role=~"$role",host=~"$host"}, route)'),
  ],
  panels=[
    p.timeseriesPanel(
      id=1,
      title='RPS by Route & Status',
      expr='sum by (role, host, route, status) (rate(nginx_http_response_count_total{role=~"$role",host=~"$host", route=~"$route"}[1m]))',
      legendFormat='{{role}} {{host}}{{route}} [{{status}}]',
      gridPos={ h: 8, w: 12, x: 0, y: 0 },
      unit='reqps',
    ),
    p.timeseriesPanel(
      id=2,
      title='p95 Latency by Route',
      expr='histogram_quantile(0.95, sum by (role, host, route, le) (rate(nginx_http_response_time_seconds_hist_bucket{role=~"$role",host=~"$host", route=~"$route"}[1m])))',
      legendFormat='{{role}} {{host}}{{route}}',
      gridPos={ h: 8, w: 12, x: 12, y: 0 },
      unit='s',
    ),
    p.tablePanel(
      id=3,
      title='Requests by Host, Route, Method, Status (last 5m)',
      expr='round(sum by (role, host, route, method, status) (increase(nginx_http_response_count_total{role=~"$role",host=~"$host", route=~"$route"}[5m])))',
      gridPos={ h: 9, w: 14, x: 0, y: 8 },
    ),
    p.tablePanel(
      id=4,
      title='Top Error Routes (4xx & 5xx, last 5m)',
      expr='topk(10, round(sum by (role, host, route, status) (increase(nginx_http_response_count_total{role=~"$role",host=~"$host", route=~"$route", status=~"4..|5.."}[5m]))))',
      gridPos={ h: 9, w: 10, x: 14, y: 8 },
    ),
  ],
)
