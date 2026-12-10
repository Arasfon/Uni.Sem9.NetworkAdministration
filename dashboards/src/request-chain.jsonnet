local p = import 'panels.libsonnet';
local loki = {type: 'loki', uid: 'loki'};
local query = '{node=~"${node:regex}",role=~"${role:regex}"} | json | request_id = ${request_id:doublequote}';
p.dashboard(
  uid='nginx-request-chain', title='NGINX Request Chain', tags=['nginx', 'logs', 'chain'],
  templating=[
    {name: 'request_id', label: 'Request ID', type: 'textbox', current: {text: '', value: ''}},
    {name: 'node', label: 'Node', type: 'query', datasource: loki,
     query: {type: 1, label: 'node'}, includeAll: true, multi: true,
     allValue: '.+', current: {text: 'All', value: '$__all'}, refresh: 1},
    {name: 'role', label: 'Role', type: 'custom', query: 'front,back,app',
     includeAll: true, multi: true, allValue: '.+', current: {text: 'All', value: '$__all'}},
  ],
  panels=[
    {id: 1, type: 'text', title: 'Request path', gridPos: {x: 0, y: 0, w: 24, h: 4},
     options: {mode: 'markdown', content: 'client-B → nginx-front :80 → nginx-back :8081 → Python :8080\n\napp.lab / ends at back (HTML). api.lab /api and /fault reach Python. Paste a request ID from the client. Access logs record completion: app can appear before front. Missing hops during an upstream failure are expected; this is log correlation, not distributed tracing.'}},
    {id: 2, type: 'table', title: 'Observed hops for request ID', datasource: loki,
     gridPos: {x: 0, y: 4, w: 24, h: 11},
     targets: [{refId: 'A', expr: query, queryType: 'range', maxLines: 500}],
     transformations: [
       {id: 'extractFields', options: {source: 'labels', format: 'json', jsonPaths: [{path: 'node'}, {path: 'role'}], replace: false}},
       {id: 'extractFields', options: {source: 'Line', format: 'json', replace: false}},
       {id: 'organize', options: {indexByName: {Time: 0, node: 1, role: 2, host: 3, server: 4, uri_path: 5, http_method: 6, http_status: 7, upstream_addr: 8, upstream_status: 9, upstream_response_time: 10, reason: 11, src: 12, request_id: 13}, excludeByName: {Line: true, labels: true, id: true, timestamp: true, service_name: true,
         service: true, route: true, client_ip: true, duration_seconds: true,
         "Request chain": true,
         tsNs: true, labelTypes: true, request_method: true, request_time: true,
         status: true, body_bytes_sent: true, detected_level: true}}},
     ]},
    {id: 3, type: 'logs', title: 'Original events for request ID', datasource: loki,
     gridPos: {x: 0, y: 15, w: 24, h: 10},
     targets: [{refId: 'A', expr: query, queryType: 'range', maxLines: 500}],
     options: {showTime: true, showLabels: true, wrapLogMessage: true, sortOrder: 'Ascending'}},
    {id: 4, type: 'logs', title: 'Recent requests — select an ID', datasource: loki,
     gridPos: {x: 0, y: 25, w: 24, h: 10},
     targets: [{refId: 'A', expr: '{node=~"${node:regex}",role="front"} | json', queryType: 'range', maxLines: 100}],
     options: {showTime: true, wrapLogMessage: true, enableLogDetails: true}},
  ],
)
