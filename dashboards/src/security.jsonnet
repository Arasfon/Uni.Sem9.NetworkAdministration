local p = import 'panels.libsonnet';

p.dashboard(
  uid='nginx-security',
  title='NGINX Security & Anomalies',
  tags=['nginx', 'security'],
  panels=[
    p.timeseriesPanel(
      id=1,
      title='4xx Error Spikes (401/403/404/429)',
      expr='sum by (host, route, status) (rate(nginx_http_response_count_total{status=~"401|403|404|429"}[1m]))',
      legendFormat='{{host}}{{route}} ({{status}})',
      gridPos={ h: 8, w: 24, x: 0, y: 0 },
      unit='reqps',
    ),
  ],
)
