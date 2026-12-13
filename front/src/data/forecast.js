export const sources = [
  { id: 'ecmwf', name: 'ECMWF IFS', short: '欧洲中期天气预报中心', resolutions: ['0p25', '0p1'] },
  { id: 'gfs', name: 'NCEP GFS', short: '美国全球预报系统', resolutions: ['0p25'] },
]

export const areas = [
  { id: 'china', name: '中国', transform: 'translate(0 0) scale(1)' },
  { id: 'eastasia', name: '东亚', transform: 'translate(-70 -12) scale(1.14)' },
  { id: 'south', name: '华南-西太平洋', transform: 'translate(-120 18) scale(1.22)' },
  { id: 'nwpacific', name: '西北太平洋', transform: 'translate(-190 5) scale(1.16)' },
  { id: 'guangdong', name: '广东省', transform: 'translate(-1182 -1020) scale(2.85)' },
]

export const initTimes = [
  { value: '2026-12-05T00:00:00Z', label: '2026-12-05 00Z（北京 08:00）' },
  { value: '2026-12-04T18:00:00Z', label: '2026-12-04 18Z（北京 02:00）' },
  { value: '2026-12-04T12:00:00Z', label: '2026-12-04 12Z（北京 20:00）' },
  { value: '2026-12-04T06:00:00Z', label: '2026-12-04 06Z（北京 14:00）' },
]

export const steps = Array.from({ length: 57 }, (_, i) => i * 3)

const p = (id, name, family, description) => ({ id, name, family, description })

export const productGroups = {
  ecmwf: [
    {
      name: '温度与露点',
      products: [
        p('t2m', '2米温度', 'temperature', '温度填色 + 关键等温线'),
        p('dpt', '2米露点', 'temperature', '露点填色，与温度同色阶'),
        p('dt850', '850hPa 24小时变温', 'anomaly', '暖橙冷蓝发散色阶'),
      ],
    },
    {
      name: '风场与高度场',
      products: [
        p('wind10', '10米风场与海平面气压', 'wind', '风速填色 + 等压线 + 风羽'),
        p('wind925', '925hPa 风场与高度场', 'wind', '风速填色 + 位势高度线 + 风羽'),
        p('wind850', '850hPa 风场与高度场', 'wind', '风速填色 + 位势高度线 + 风羽'),
        p('wind700', '700hPa 风场与高度场', 'wind', '风速填色 + 位势高度线 + 风羽'),
        p('wind500', '500hPa 风场与高度场', 'wind', '风速填色 + 位势高度线 + 风羽'),
        p('wind200', '200hPa 风场与高度场', 'wind', '高空急流分析'),
        p('gust', '10米阵风', 'wind', '阵风极值填色 + 平均风羽'),
      ],
    },
    {
      name: '降水与相态',
      products: [
        p('rain_3h', '最近3小时降水', 'precip', '累积量差分，短时强降水分析'),
        p('rain_accum', '累积降水', 'precip', '起报至时效的累积降水'),
        p('snow_3h', '最近3小时降雪量', 'snowfall', '雪水当量差分'),
        p('snow_accum', '累积降雪', 'snowfall', '起报至时效的累积降雪'),
        p('ptype', '降水相态', 'phase', '雨 / 冻雨 / 冰粒 / 雪分类填色'),
      ],
    },
    {
      name: '气压与湿度',
      products: [
        p('sp', '海平面气压', 'pressure', '气压填色 + 等压线 + 高低中心'),
        p('rh850', '850hPa 相对湿度', 'humidity', '湿度填色 + 风羽'),
        p('rh700', '700hPa 相对湿度', 'humidity', '湿度填色 + 风羽'),
        p('rh500', '500hPa 相对湿度', 'humidity', '湿度填色 + 风羽'),
        p('pwat', '整层可降水量', 'humidity', '整柱水汽含量'),
      ],
    },
    {
      name: '对流与诊断',
      products: [
        p('cape', 'MUCAPE 对流有效位能', 'cape', '开放数据用 MUCAPE 替代'),
        p('shear06', '0-6km 深层风切变', 'diagnostic', '深对流组织度指标'),
        p('hzero', '0°C 层高度', 'temperature', '冻结高度插值派生'),
        p('omega500', '500hPa 垂直速度', 'anomaly', '负值为上升运动'),
        p('qflux850', '850hPa 水汽通量', 'humidity', '通量模填色 + 水汽风矢'),
        p('tc_track', '热带气旋集合轨迹', 'track', 'enfo BUFR 集合路径'),
      ],
    },
  ],
  gfs: [
    {
      name: '温度与露点',
      products: [
        p('t2m', '2米温度', 'temperature', '温度填色 + 关键等温线'),
        p('dpt', '2米露点', 'temperature', '露点填色，与温度同色阶'),
        p('dt850', '850hPa 24小时变温', 'anomaly', '暖橙冷蓝发散色阶'),
      ],
    },
    {
      name: '风场与气压',
      products: [
        p('wind10', '10米风场与海平面气压', 'wind', '风速填色 + 等压线 + 风羽'),
        p('wind850', '850hPa 风场与高度场', 'wind', '风速填色 + 位势高度线 + 风羽'),
        p('wind500', '500hPa 风场与高度场', 'wind', '风速填色 + 位势高度线 + 风羽'),
        p('gust', '10米阵风', 'wind', '阵风极值填色 + 平均风羽'),
        p('msl', '海平面气压', 'pressure', 'GFS 独有：纯等压线'),
        p('sp', '海平面气压填色', 'pressure', '气压填色 + 等压线 + 高低中心'),
      ],
    },
    {
      name: '降水与相态',
      products: [
        p('rain24', '24小时累积降水', 'precip', 'APCP 时段累积量'),
        p('rain6h', '最近6小时降水', 'precip', 'APCP 18-24h 时段量'),
        p('snow_3h', '最近3小时降雪量', 'snowfall', 'WEASD 差分'),
        p('snow_accum', '累积降雪', 'snowfall', '起报至时效的雪水当量'),
        p('snow_depth', '积雪深度', 'snowfall', 'SNOD 真实深度口径'),
        p('ptype', '降水相态', 'phase', '四类相态标识合成'),
      ],
    },
    {
      name: '强天气诊断',
      products: [
        p('cape', 'CAPE 对流有效位能', 'cape', '官方地面 CAPE 成品量'),
        p('cin', '对流抑制能量', 'anomaly', '负值越低调色越深'),
        p('lftx', '最佳抬升指数', 'anomaly', '负值表示不稳定'),
        p('hlcy', '0-3km 风暴相对螺旋度', 'cape', '超级单体分析指标'),
        p('refc', '组合反射率', 'radar', '雷达色阶 5~70 dBZ'),
        p('shear06', '0-6km 深层风切变', 'diagnostic', '深对流组织度指标'),
      ],
    },
    {
      name: '水汽与湿度',
      products: [
        p('rh850', '850hPa 相对湿度', 'humidity', '湿度填色 + 风羽'),
        p('rh700', '700hPa 相对湿度', 'humidity', '湿度填色 + 风羽'),
        p('pwat', '整层可降水量', 'humidity', '整柱水汽含量'),
        p('qflux850', '850hPa 水汽通量', 'humidity', '通量模填色 + 水汽风矢'),
        p('qdiv850', '850hPa 水汽通量散度', 'anomaly', '蓝色辐合 / 橙色辐散'),
      ],
    },
  ],
}

export const palettes = {
  temperature: {
    unit: '°C',
    colors: ['#781c7e', '#4337a4', '#2c68c0', '#4bb5d6', '#8fd8c4', '#8fd05c', '#efd94c', '#faa13b', '#f05a37', '#d62a58', '#982878'],
    ticks: [-40, -20, -10, 0, 10, 20, 28, 36, 44],
  },
  wind: {
    unit: 'm/s',
    colors: ['#f4f9fd', '#c6dbef', '#8fbddc', '#4f91c7', '#2166ac', '#fdae61', '#f46d43', '#d73027', '#7b1b6f'],
    ticks: [0, 5, 10, 20, 30, 40, 50, 60],
  },
  precip: {
    unit: 'mm',
    colors: ['#f5f5f5', '#b8e0ff', '#66b8e8', '#4caf50', '#f3e04a', '#f39c2b', '#e74c3c', '#8e3b8e'],
    ticks: [0.1, 2, 5, 10, 25, 50, 100, 250],
  },
  snowfall: {
    unit: 'mm',
    colors: ['#8a8f94', '#b8bcc2', '#dde0e4', '#ffffff', '#fce3ee', '#f9c2d8', '#f385b2', '#e0478e', '#b31e63'],
    ticks: [0.1, 0.5, 1, 2.5, 5, 10, 15, 20, 30],
  },
  pressure: {
    unit: 'hPa',
    colors: ['#3b6fb6', '#78a9d2', '#cfe3ef', '#f7f7f7', '#f7d3a8', '#ed9a5c', '#cf4b3e'],
    ticks: [980, 995, 1000, 1005, 1015, 1025, 1040],
  },
  humidity: {
    unit: '%',
    colors: ['#6b4a2f', '#a07a50', '#d3b98c', '#edf0d2', '#b8dca8', '#6fb9a8', '#3a7fb5', '#3b3f8f'],
    ticks: [0, 20, 40, 60, 70, 80, 90, 100],
  },
  cape: {
    unit: 'J/kg',
    colors: ['#f7fbff', '#c6dbef', '#6baed6', '#3182bd', '#08519c', '#7fcdbb', '#a1d99b', '#feeda8', '#fdae61', '#d53e4f'],
    ticks: [0, 250, 500, 1000, 1500, 2000, 3000, 4000, 5000],
  },
  anomaly: {
    unit: '',
    colors: ['#2b6cb0', '#78a9d2', '#e8f1f7', '#f7f7f7', '#fde3c4', '#f6a35c', '#d94841'],
    ticks: [-12, -8, -4, 0, 4, 8, 12],
  },
  radar: {
    unit: 'dBZ',
    colors: ['#e8f5e9', '#81c784', '#4caf50', '#cddc39', '#ffeb3b', '#ffb300', '#f57c00', '#e53935', '#8e24aa', '#4a148c'],
    ticks: [5, 15, 20, 25, 30, 35, 40, 45, 50, 60],
  },
  phase: {
    unit: '',
    colors: ['#f5f5f5', '#4caf50', '#f06292', '#50c8f0', '#b0bec5', '#7b1fa2'],
    ticks: ['无', '雨', '冻雨', '冰粒', '雪', '未知'],
  },
  diagnostic: {
    unit: '',
    colors: ['#f7fbff', '#dbe9f4', '#a9c9de', '#75a6c6', '#457da5', '#275d94', '#9b6bb5', '#e6b3d1'],
    ticks: [0, 5, 10, 15, 20, 25, 30, 40],
  },
  track: {
    unit: '',
    colors: ['#4285f4', '#fbbc05', '#ea4335', '#34a853', '#8e24aa', '#00acc1'],
    ticks: ['成员轨迹'],
  },
}

export function findProduct(sourceId, productId) {
  const groups = productGroups[sourceId] || []
  for (const group of groups) {
    const found = group.products.find((item) => item.id === productId)
    if (found) return found
  }
  return groups[0]?.products[0] || p('t2m', '2米温度', 'temperature', '')
}

export function formatForecastTime(initValue, step) {
  const init = new Date(initValue)
  const forecast = new Date(init.getTime() + step * 3600 * 1000 + 8 * 3600 * 1000)
  const month = String(forecast.getUTCMonth() + 1).padStart(2, '0')
  const day = String(forecast.getUTCDate()).padStart(2, '0')
  const hour = String(forecast.getUTCHours()).padStart(2, '0')
  return `${month}-${day} ${hour}:00（北京）`
}

export function shortForecastTime(initValue, step) {
  const init = new Date(initValue)
  const forecast = new Date(init.getTime() + step * 3600 * 1000 + 8 * 3600 * 1000)
  const month = String(forecast.getUTCMonth() + 1).padStart(2, '0')
  const day = String(forecast.getUTCDate()).padStart(2, '0')
  const hour = String(forecast.getUTCHours()).padStart(2, '0')
  return `${month}/${day} ${hour}时`
}
