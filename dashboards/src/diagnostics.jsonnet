local p = import 'panels.libsonnet';

local responseCount = 'nginx_http_response_count_total';
local logJob = 'job="nginx-log"';
local hostFilter = logJob + ', host=~"$host"';
local routeFilter = hostFilter + ', route=~"$route"';
local statusFilter = routeFilter + ', status=~"$status"';
local requestCounts(filter) =
  'round(sum by (host, route, method, status) (increase(' + responseCount + '{' + filter + '}[$__range]))) > 0';

p.dashboard(
  uid='nginx-diagnostics',
  title='NGINX HTTP Diagnostics',
  tags=['nginx', 'diagnostics'],
  templating=[
    p.queryVar('host', 'Virtual Host', 'label_values(' + responseCount + '{' + logJob + '}, host)'),
    p.queryVar('route', 'Route', 'label_values(' + responseCount + '{' + hostFilter + '}, route)'),
    p.queryVar('status', 'HTTP Status', 'label_values(' + responseCount + '{' + routeFilter + '}, status)') + {
      sort: 3,
    },
  ],
  panels=[
    p.timeseriesPanel(
      id=1,
      title='RPS by Route & Status',
      expr='sum by (host, route, status) (rate(' + responseCount + '{' + statusFilter + '}[$__rate_interval]))',
      legendFormat='{{host}}{{route}} [{{status}}]',
      gridPos={ h: 8, w: 12, x: 0, y: 0 },
      unit='reqps',
    ),
    p.timeseriesPanel(
      id=2,
      title='p95 Latency by Route',
      expr='histogram_quantile(0.95, sum by (host, route, le) (rate(nginx_http_response_time_seconds_hist_bucket{' + statusFilter + '}[$__rate_interval])))',
      legendFormat='{{host}}{{route}}',
      gridPos={ h: 8, w: 12, x: 12, y: 0 },
      unit='s',
    ),
    p.tablePanel(
      id=3,
      title='Requests by Host, Route, Method and Status',
      expr=requestCounts(statusFilter),
      gridPos={ h: 9, w: 14, x: 0, y: 8 },
    ) + {
      description: 'Estimated request counts over the selected dashboard time range.',
    },
    p.tablePanel(
      id=4,
      title='Top 10 Error Combinations (4xx & 5xx)',
      expr='topk(10, ' + requestCounts(statusFilter + ', status=~"4..|5.."') + ')',
      gridPos={ h: 9, w: 10, x: 14, y: 8 },
    ) + {
      description: 'Compare HTTP method and route to narrow down the cause. '
                   + 'In this lab, 400 on /api means an invalid request, 405 on /api means its method was rejected, '
                   + '401 on /login means a missing or invalid token, and 403 on /admin means access was denied. '
                   + 'A 404 can come from a missing page or an unknown route.',
    },
  ],
)
