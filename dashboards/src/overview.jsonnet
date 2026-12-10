local p = import 'panels.libsonnet';

local exporterThresholds = {
  mode: 'absolute',
  steps: [
    { color: 'red', value: null },
    { color: 'yellow', value: 1 },
    { color: 'green', value: 3 },
  ],
};

local errorRatioThresholds = {
  mode: 'absolute',
  steps: [
    { color: 'green', value: null },
    { color: 'yellow', value: 5 },
    { color: 'red', value: 15 },
  ],
};

p.dashboard(
  uid='nginx-overview',
  title='NGINX Overview (RED)',
  tags=['nginx', 'overview'],
  panels=[
    p.statPanel(
      id=1,
      title='Exporters UP / 3',
      expr='sum(up{job=~"nginx|nginx-log"})',
      gridPos={ h: 4, w: 4, x: 0, y: 0 },
      thresholds=exporterThresholds,
    ),
    p.statPanel(
      id=2,
      title='Total RPS',
      expr='sum(rate(nginx_http_response_count_total{role="front"}[1m]))',
      gridPos={ h: 4, w: 5, x: 4, y: 0 },
      unit='reqps',
    ),
    p.statPanel(
      id=3,
      title='5xx Error Ratio',
      expr='100 * sum(rate(nginx_http_response_count_total{role="front",status=~"5.."}[1m])) / clamp_min(sum(rate(nginx_http_response_count_total{role="front"}[1m])), 0.001)',
      gridPos={ h: 4, w: 5, x: 9, y: 0 },
      unit='percent',
      thresholds=errorRatioThresholds,
    ),
    p.statPanel(
      id=4,
      title='4xx Error Ratio',
      expr='100 * sum(rate(nginx_http_response_count_total{role="front",status=~"4.."}[1m])) / clamp_min(sum(rate(nginx_http_response_count_total{role="front"}[1m])), 0.001)',
      gridPos={ h: 4, w: 5, x: 14, y: 0 },
      unit='percent',
      thresholds=errorRatioThresholds,
    ),
    p.statPanel(
      id=5,
      title='Active Connections',
      expr='nginx_connections_active{role="front"}',
      gridPos={ h: 4, w: 5, x: 19, y: 0 },
    ),
    p.multiTimeseriesPanel(
      id=6,
      title='Requests / sec by Status Class',
      targets=[
        p.target('A', 'sum(rate(nginx_http_response_count_total{role="front",status=~"2.."}[1m]))', '2xx'),
        p.target('B', 'sum(rate(nginx_http_response_count_total{role="front",status=~"4.."}[1m]))', '4xx'),
        p.target('C', 'sum(rate(nginx_http_response_count_total{role="front",status=~"5.."}[1m]))', '5xx'),
      ],
      gridPos={ h: 8, w: 12, x: 0, y: 4 },
      unit='reqps',
    ),
    p.multiTimeseriesPanel(
      id=7,
      title='Response Latency (p50 / p95 / p99)',
      targets=[
        p.target('A', 'histogram_quantile(0.50, sum by (le) (rate(nginx_http_response_time_seconds_hist_bucket{role="front"}[1m])))', 'p50'),
        p.target('B', 'histogram_quantile(0.95, sum by (le) (rate(nginx_http_response_time_seconds_hist_bucket{role="front"}[1m])))', 'p95'),
        p.target('C', 'histogram_quantile(0.99, sum by (le) (rate(nginx_http_response_time_seconds_hist_bucket{role="front"}[1m])))', 'p99'),
      ],
      gridPos={ h: 8, w: 12, x: 12, y: 4 },
      unit='s',
    ),
    p.multiTimeseriesPanel(
      id=8,
      title='NGINX Connections (stub_status)',
      targets=[
        p.target('A', 'nginx_connections_active{role="front"}', 'active'),
        p.target('B', 'nginx_connections_reading{role="front"}', 'reading'),
        p.target('C', 'nginx_connections_writing{role="front"}', 'writing'),
        p.target('D', 'nginx_connections_waiting{role="front"}', 'waiting'),
      ],
      gridPos={ h: 7, w: 12, x: 0, y: 12 },
      unit='short',
    ),
    p.timeseriesPanel(
      id=9,
      title='Requests / sec by Virtual Host',
      expr='sum by (host) (rate(nginx_http_response_count_total{role="front"}[1m]))',
      legendFormat='{{host}}',
      gridPos={ h: 7, w: 12, x: 12, y: 12 },
      unit='reqps',
    ),
    p.timeseriesPanel(id=10, title='RPS by Proxy Role',
      expr='sum by (role) (rate(nginx_http_response_count_total[1m]))',
      legendFormat='{{role}}', gridPos={h: 7, w: 12, x: 0, y: 19}),
    p.timeseriesPanel(id=11, title='NGINX Availability by Role',
      expr='nginx_up', legendFormat='{{role}}',
      gridPos={h: 7, w: 12, x: 12, y: 19}, unit='short'),
  ],
)
