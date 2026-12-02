// Thin Grafana dashboard helper library for Jsonnet.
{
  datasource:: {
    type: 'prometheus',
    uid: 'prometheus',
  },

  dashboard(uid, title, tags=[], panels=[]):: {
    uid: uid,
    title: title,
    tags: tags,
    schemaVersion: 39,
    version: 1,
    editable: true,
    refresh: '5s',
    time: { from: 'now-15m', to: 'now' },
    panels: panels,
  },

  statPanel(id, title, expr, gridPos, unit='short'):: {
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
      },
      overrides: [],
    },
  },

  timeseriesPanel(id, title, expr, legendFormat, gridPos, unit='reqps'):: {
    id: id,
    type: 'timeseries',
    title: title,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: [
      {
        refId: 'A',
        expr: expr,
        legendFormat: legendFormat,
      },
    ],
    fieldConfig: {
      defaults: {
        unit: unit,
      },
      overrides: [],
    },
  },

  tablePanel(id, title, expr, gridPos):: {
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
  },
}
