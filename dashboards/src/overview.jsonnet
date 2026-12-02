local p = import 'panels.libsonnet';

p.dashboard(
  uid='nginx-overview',
  title='NGINX Overview (RED)',
  tags=['nginx', 'overview'],
  panels=[
    p.statPanel(
      id=1,
      title='Exporters UP',
      expr='sum(up{job=~"nginx|nginx-log"})',
      gridPos={ h: 6, w: 6, x: 0, y: 0 },
    ),
    p.timeseriesPanel(
      id=2,
      title='Total Requests / sec',
      expr='sum(rate(nginx_http_response_count_total[1m])) by (status)',
      legendFormat='{{status}}',
      gridPos={ h: 8, w: 18, x: 6, y: 0 },
      unit='reqps',
    ),
  ],
)
