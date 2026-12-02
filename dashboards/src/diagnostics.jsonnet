local p = import 'panels.libsonnet';

p.dashboard(
  uid='nginx-diagnostics',
  title='NGINX HTTP Diagnostics',
  tags=['nginx', 'diagnostics'],
  panels=[
    p.tablePanel(
      id=1,
      title='Requests by Host, Route, Method, Status',
      expr='sum by (host, route, method, status) (increase(nginx_http_response_count_total[5m]))',
      gridPos={ h: 10, w: 24, x: 0, y: 0 },
    ),
  ],
)
