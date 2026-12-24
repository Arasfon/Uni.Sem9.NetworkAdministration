// Reusable Grafana dashboard helper library for Jsonnet.
{
  datasource:: {
    type: 'prometheus',
    uid: 'prometheus',
  },

  noSampleMappings:: [
    { type: 'special', options: { match: 'null', result: { text: 'Нет выборки', color: 'gray' } } },
    { type: 'special', options: { match: 'nan', result: { text: 'Нет выборки', color: 'gray' } } },
  ],

  countPercentagePair(panel, expr, color)::
    local width = panel.gridPos.w / 2;
    local paint(value) = value + { fieldConfig+: { defaults+: { color: { mode: 'fixed', fixedColor: color } } } };
    [
      paint($.statPanel(panel.id + 100, panel.title + ' · количество', expr, panel.gridPos + { w: width }, decimals=0)),
      paint(panel + { gridPos+: { x: panel.gridPos.x + width, w: width } }),
    ],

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

  availMappings:: [
    {
      type: 'value',
      options: {
        '0': { text: 'НЕДОСТУПЕН', color: 'red' },
        '1': { text: 'ДОСТУПЕН', color: 'green' },
      },
    },
  ],

  availThresholds:: {
    mode: 'absolute',
    steps: [
      { color: 'red', value: null },
      { color: 'green', value: 1 },
    ],
  },

  okRatioThresholds:: {
    mode: 'absolute',
    steps: [
      { color: 'red', value: null },
      { color: 'yellow', value: 90 },
      { color: 'green', value: 99 },
    ],
  },

  warnRatioThresholds:: {
    mode: 'absolute',
    steps: [
      { color: 'green', value: null },
      { color: 'orange', value: 5 },
      { color: 'red', value: 15 },
    ],
  },

  statPanel(id, title, expr, gridPos, unit='short', thresholds=null, decimals=null, mappings=[], noValue='Нет выборки', description=''):: {
    id: id,
    type: 'stat',
    title: title,
    [if description != '' then 'description']: description,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: [
      {
        refId: 'A',
        expr: expr,
        instant: true,
      },
    ],
    options: {
      reduceOptions: { calcs: ['lastNotNull'], fields: '', values: false },
      orientation: 'auto',
      textMode: 'value',
      colorMode: 'value',
      graphMode: 'none',
      justifyMode: 'center',
    },
    fieldConfig: {
      defaults: {
        unit: unit,
        noValue: noValue,
        mappings: mappings + $.noSampleMappings,
        [if thresholds != null then 'thresholds']: thresholds,
        [if decimals != null then 'decimals']: decimals,
      },
      overrides: [],
    },
  },

  gaugePanel(id, title, expr, gridPos, thresholds, description='', unit='percent', min=0, max=100, decimals=1, noValue='Нет выборки'):: {
    id: id,
    type: 'gauge',
    title: title,
    [if description != '' then 'description']: description,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: [{ refId: 'A', expr: expr, instant: true }],
    options: {
      reduceOptions: { calcs: ['lastNotNull'], fields: '', values: false },
      showThresholdLabels: false,
      showThresholdMarkers: true,
    },
    fieldConfig: {
      defaults: {
        unit: unit,
        min: min,
        max: max,
        decimals: decimals,
        noValue: noValue,
        mappings: $.noSampleMappings,
        thresholds: thresholds,
      },
      overrides: [],
    },
  },

  barGaugePanel(id, title, expr, legendFormat, gridPos, thresholds, description='', unit='percent', min=0, max=100, decimals=1, noValue='Нет выборки'):: {
    id: id,
    type: 'bargauge',
    title: title,
    [if description != '' then 'description']: description,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: [{ refId: 'A', expr: expr, legendFormat: legendFormat, instant: true }],
    options: {
      reduceOptions: { calcs: ['lastNotNull'], fields: '', values: false },
      orientation: 'horizontal',
      displayMode: 'basic',
      showUnfilled: true,
      valueMode: 'color',
    },
    fieldConfig: {
      defaults: {
        unit: unit,
        min: min,
        max: max,
        decimals: decimals,
        noValue: noValue,
        mappings: $.noSampleMappings,
        thresholds: thresholds,
      },
      overrides: [],
    },
  },

  pieChartPanel(id, title, expr, legendFormat, gridPos, description='', pieType='donut', decimals=1):: {
    id: id,
    type: 'piechart',
    title: title,
    [if description != '' then 'description']: description,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: [
      {
        refId: 'A',
        expr: expr,
        legendFormat: legendFormat,
        instant: true,
      },
    ],
    options: {
      pieType: pieType,
      legend: {
        displayMode: 'table',
        placement: 'right',
        values: ['percent'],
      },
      tooltip: { mode: 'single' },
    },
    fieldConfig: { defaults: { decimals: decimals, noValue: 'Нет выборки', mappings: $.noSampleMappings }, overrides: [] },
  },

  timeseriesPanel(id, title, expr, legendFormat, gridPos, unit='reqps', description='')::
    $.multiTimeseriesPanel(
      id=id,
      title=title,
      targets=[$.target('A', expr, legendFormat)],
      gridPos=gridPos,
      unit=unit,
      description=description,
    ),

  multiTimeseriesPanel(id, title, targets, gridPos, unit='reqps', description=''):: {
    id: id,
    type: 'timeseries',
    title: title,
    [if description != '' then 'description']: description,
    datasource: $.datasource,
    gridPos: gridPos,
    targets: targets,
    options: {
      tooltip: { mode: 'multi', sort: 'desc' },
      legend: { showLegend: true, displayMode: 'list', placement: 'bottom' },
    },
    fieldConfig: {
      defaults: {
        unit: unit,
        noValue: 'Нет выборки',
        mappings: $.noSampleMappings,
        [if unit == 'percent' || unit == 'ms' then 'decimals']: 1,
        [if unit == 'percent' then 'min']: 0,
        [if unit == 'percent' then 'max']: 100,
        custom: {
          drawStyle: 'line',
          lineWidth: 2,
          fillOpacity: 12,
          spanNulls: false,
        },
      },
      overrides: [],
    },
  },

  tablePanel(id, title, expr, gridPos, sortDesc=true, description='', sortField='Value', organize={}, overrides=[], defaults={}):: {
    id: id,
    type: 'table',
    title: title,
    [if description != '' then 'description']: description,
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
        } + organize,
      },
      {
        id: 'sortBy',
        options: {
          sort: [{ field: sortField, desc: sortDesc }],
        },
      },
    ],
    fieldConfig: {
      defaults: defaults,
      overrides: overrides,
    },
  },
}
