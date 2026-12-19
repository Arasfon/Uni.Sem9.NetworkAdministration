// Reusable Grafana dashboard helper library for Jsonnet.
{
  datasource:: {
    type: 'prometheus',
    uid: 'prometheus',
  },

  dashboard(uid, title, tags=[], panels=[], templating=[]):: {
    uid: uid,
    title: title,
    tags: tags,
    schemaVersion: 39,
    version: 1,
    editable: true,
    refresh: '5s',
    time: { from: 'now-15m', to: 'now' },
    templating: { list: templating },
    panels: panels,
  },

  queryVar(name, label, query):: {
    name: name,
    label: label,
    type: 'query',
    datasource: $.datasource,
    query: query,
    refresh: 2,
    includeAll: true,
    multi: true,
    current: { text: 'All', value: '$__all' },
  },

  target(refId, expr, legendFormat=''):: {
    refId: refId,
    expr: expr,
    legendFormat: legendFormat,
  },

  statPanel(id, title, expr, gridPos, unit='short', thresholds=null, decimals=null):: {
    id: id,
    type: 'stat',
    title: title,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: [
      {
        refId: 'A',
        expr: expr,
        instant: true,
      },
    ],
    fieldConfig: {
      defaults: {
        unit: unit,
        [if thresholds != null then 'thresholds']: thresholds,
        [if decimals != null then 'decimals']: decimals,
      },
      overrides: [],
    },
  },

  timeseriesPanel(id, title, expr, legendFormat, gridPos, unit='reqps')::
    $.multiTimeseriesPanel(
      id=id,
      title=title,
      targets=[$.target('A', expr, legendFormat)],
      gridPos=gridPos,
      unit=unit,
    ),

  multiTimeseriesPanel(id, title, targets, gridPos, unit='reqps'):: {
    id: id,
    type: 'timeseries',
    title: title,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: targets,
    fieldConfig: {
      defaults: {
        unit: unit,
        custom: {
          drawStyle: 'line',
          lineWidth: 2,
          fillOpacity: 12,
        },
      },
      overrides: [],
    },
  },

  tablePanel(id, title, expr, gridPos, sortDesc=true):: {
    id: id,
    type: 'table',
    title: title,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: [
      {
        refId: 'A',
        expr: expr,
        format: 'table',
        instant: true,
      },
    ],
    transformations: [
      {
        id: 'organize',
        options: {
          excludeByName: { Time: true },
        },
      },
      {
        id: 'sortBy',
        options: {
          sort: [{ field: 'Value', desc: sortDesc }],
        },
      },
    ],
  },
}
