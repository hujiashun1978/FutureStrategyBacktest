# FRAS - 期货策略研究与分析系统

> Futures Research and Analysis System

一个基于 Python 的期货量化交易策略回测与模拟交易框架，支持多策略、动态参数优化、K线可视化等功能。

## 功能特性

### 回测功能
- **简单回测**：单策略单参数回测，用于验证策略逻辑正确性
- **动态参数回测**：支持参数定期优化与自动切换，适应市场变化
- **参数寻优回测**：批量遍历参数组合，寻找最优的【优化频率+检查频率】组合
- **动态策略回测**：多子策略动态切换，始终运行表现最优的子策略
- **多策略并行回测**：多策略组合回测，资金合并统计

### 模拟交易功能
- **实时行情抓取**：基于 Wind API 的分时段行情订阅与存储
- **模拟交易执行**：与实盘一致的交易逻辑，支持开仓、平仓、移仓
- **每日绩效统计**：自动记录资产净值、持仓、交易明细

### 绩效分析
- 年化收益率、夏普比率、最大回撤
- 胜率、盈亏比、累计收益
- Top-N 最大回撤周期分析
- 综合绩效评分机制

### 可视化
- K 线图 + 买卖点标注
- 技术指标叠加展示（MA、BOLL、CCI 等）

## 技术栈

- **语言**：Python 3.7+
- **数据处理**：pandas, numpy
- **技术指标**：TA-Lib
- **可视化**：matplotlib
- **数据库**：Oracle (cx_Oracle, SQLAlchemy)
- **行情源**：Wind API (可选，用于模拟交易)
- **配置管理**：Excel (config.xlsx)

## 项目结构

```
Fras_all/
├── common/                  # 核心公共模块
│   ├── __init__.py
│   ├── factory.py           # 工厂调度：回测/模拟交易入口
│   ├── backtest.py          # 回测引擎：5种回测模式
│   ├── paper_trading.py     # 模拟交易：行情抓取+交易执行
│   ├── strategy.py          # (在strategy目录下)
│   ├── portfolio.py         # 组合管理：资产、持仓、交易
│   ├── signal.py            # 信号与行情数据
│   ├── helper.py            # 辅助函数：交易日、数据格式化等
│   ├── database.py          # Oracle 数据库封装
│   ├── performance_statistics.py  # 绩效统计
│   ├── candlestick.py       # K线可视化
│   ├── candlestick_indicator.py   # K线指标定义
│   ├── bar_generator.py     # Bar 数据生成
│   ├── trading_argument.py  # 交易参数（合约乘数等）
│   └── wind.py              # Wind API 封装
├── strategy/                # 策略实现
│   ├── __init__.py
│   ├── strategy.py          # 策略基类
│   ├── i_day_dma.py         # 示例：国债指数日级别双均线策略
│   ├── i_bar_dma.py         # 示例：国债指数Bar级别双均线策略
│   ├── i_day_boll.py        # 示例：国债指数日级别布林带策略
│   └── ...
├── file/                    # 策略回测/模拟结果输出
│   ├── <strategy_name>/
│   │   ├── bt_asset.csv         # 资产净值
│   │   ├── bt_position.csv      # 持仓明细
│   │   ├── bt_trading.csv       # 交易明细
│   │   ├── bt_formated_trading.csv  # 配对交易记录
│   │   ├── bt_strategy_argument.csv  # 策略参数变更记录
│   │   └── bt_loop_performance.csv   # 参数遍历结果
│   └── quotation/           # 实时行情存储
├── bt_main.py               # 回测主入口
├── pt_quotation.py          # 模拟交易：行情抓取入口
├── pt_trading.py            # 模拟交易：交易执行入口
└── config.xlsx              # 策略配置文件
```

## 快速开始

### 环境准备

1. **安装 Python 依赖**：
```bash
pip install pandas numpy matplotlib cx_Oracle sqlalchemy TA-Lib openpyxl
```

2. **配置 Oracle 数据库**（必需，用于读取交易日历、历史行情等）：

编辑 [common/database.py](common/database.py) 中的数据库连接信息：
```python
USER_NAME = 'your_username'
USER_PASSWORD = 'your_password'
DB_NAME = 'your_db_name'
DB_SERVER = 'host:port'
```

数据库中需要至少包含以下表：
- `trading_calendar`：交易日历（trading_date 字段）
- `future_info`：期货合约信息（code, last_trading_date 等）
- `future_daily_quotation`：期货日线行情（code, trading_date, open/high/low/close_price）
- `future_minute_quotation_<品种名>`：期货分钟线行情

3. **配置 Wind API**（可选，仅模拟交易需要）：
   安装 Wind 终端并确保 Python 接口可用。

### 策略配置

编辑 `config.xlsx`，包含两个 Sheet：

**Sheet 1: strategy**（策略列表）

| 字段 | 说明 | 示例 |
|------|------|------|
| strategy_name | 策略组名 | m01_02 |
| sub_strategy_name | 子策略名（多个用 `,` 分隔，串行动态用 `^`） | i_day_dma^i_bar_dma |
| start_date | 回测开始日期 | 2016-01-01 |
| end_date | 回测结束日期 | 2019-06-30 |
| backtest | 是否参与回测（Y/N） | Y |
| paper_trading | 是否参与模拟交易（Y/N） | N |

**Sheet 2: strategy_config**（子策略参数配置）

| 字段 | 说明 | 示例 |
|------|------|------|
| strategy_name | 子策略名 | i_day_dma |
| future_name | 期货品种代码 | I |
| gap | 复权跳空处理 | 0 |
| leverage | 杠杆倍数 | 0 |
| arguments | 策略参数范围（格式：`name:[[start,end,step],...]` 多个用 `&` 分隔） | `s_ma:[[5,30,5]]&l_ma:[[30,120,10]]` |
| optimise_days_list | 优化周期列表（Python list 格式） | `[60,120,180]` |
| check_days | 参数检查/切换周期（交易日） | 60 |

### 运行回测

编辑 [bt_main.py](bt_main.py) 选择回测模式：

```python
# 取消注释对应模式即可
# factory.run_simple_backtest(strategy, strategy_configs)          # 1. 简单回测
# factory.run_dynamic_argument_backtest(strategy, strategy_configs) # 2. 动态参数回测
# factory.run_loop_dynamic_argument_backtest(strategy, strategy_configs) # 3. 参数寻优
factory.run_dynamic_strategy_backtest(strategy, strategy_configs)   # 4. 动态策略回测
# factory.run_multi_strategy_backtest(strategy, strategy_configs)  # 5. 多策略并行
```

执行回测：
```bash
python bt_main.py
```

回测结果将输出到 `./file/<strategy_name>/` 目录下。

### 运行模拟交易

1. 先抓取行情：
```bash
python pt_quotation.py
```

2. 再执行交易：
```bash
python pt_trading.py
```

## 策略开发指南

### 创建新策略

1. 在 `strategy/` 目录下创建新文件，命名格式：`<品种>_<周期>_<策略名>.py`
   - 示例：`m_day_dma.py`（豆粕-日线-双均线）
   - 类名自动由文件名推导：文件名各部分首字母大写去下划线 → `MDayDma`

2. 继承 `Strategy` 基类，实现两个核心方法：

```python
# -*- coding: utf-8 -*-
import talib as ta
from strategy import strategy as stg
from common import helper

class YourStrategyName(stg.Strategy):
    
    def __init__(self, portfolio, signal, leverage, mode, **strategy_arguments):
        stg.Strategy.__init__(self, portfolio, signal, leverage, mode, **strategy_arguments)
        self.indicator = self._get_indicator()  # 预计算指标
    
    def open_logic(self, bar=None):
        """开仓逻辑：无持仓时调用"""
        # 获取当前交易日期
        date = self.portfolio.pre_trading_date
        # 根据指标判断开仓信号
        if 买入条件:
            self.to_open(self.future_code, self.future_name, 'BUY', '开多理由')
        elif 卖出条件:
            self.to_open(self.future_code, self.future_name, 'SELL', '开空理由')
    
    def cover_logic(self, position, bar=None):
        """平仓逻辑：有持仓时调用"""
        if position.long_short == 'LONG' and 平多条件:
            self.to_cover(position, position.volume, '平多理由')
        elif position.long_short == 'SHORT' and 平空条件:
            self.to_cover(position, position.volume, '平空理由')
    
    def _get_indicator(self):
        """预计算策略用到的所有技术指标"""
        indicator = self.signal.signal_data.loc[:, ['trading_date', 'close_price']]
        indicator = indicator.set_index('trading_date').sort_index()
        indicator['ma10'] = ta.MA(indicator['close_price'], 10)
        return indicator
```

### 策略参数

- 通过 `self.strategy_arguments['参数名']` 访问配置的参数
- `bar=None` 参数：日策略忽略，Bar 策略通过 `bar` 访问当前K线数据

### 内置交易动作

- `to_open(future_code, future_name, buy_sell, memo, bar)`：开仓
- `to_cover(position, volume, memo, bar)`：平仓
- `move_logic(bar)`：移仓（平仓日自动调用，可重写）

## 回测模式详解

### 1. Simple Backtest（简单回测）
取参数范围的第一个值，单参数运行整个回测期间，用于快速验证策略逻辑。输出 K 线图 + 买卖点。

### 2. Dynamic Argument Backtest（动态参数回测）
将回测期间按 `check_days` 划分为多个子区间，每个子区间开始时：
- 用过去 `optimise_days_list` 的数据做参数遍历
- 选取得分最高的参数作为本区间参数
- 运行结束后若绩效不佳，下一区间重新寻优

### 3. Loop Dynamic Argument Backtest（参数寻优）
批量测试多种【优化频率 + 检查频率】组合，筛选连续多年绩效稳定的组合：
- 筛选标准：连续 3 年得分 ≥ 50，或连续 2 年得分 ≥ 50
- 输出：各组合的综合绩效对比表

### 4. Dynamic Strategy Backtest（动态策略）
同一策略组内多个子策略（用 `^` 连接），每个检查周期重新选择表现最优的子策略运行。适合策略组合。

### 5. Multi Strategy Backtest（多策略并行）
多个独立策略（用 `,` 分隔）并行运行，资金合并统计，最终输出组合绩效。适合资金管理与分散化。

## 绩效评分规则

参数寻优的综合得分（`score`）按权重计算（高到低排序）：
1. 综合得分（score）
2. 年化收益率
3. 夏普比率
4. 最大回撤（绝对值小优先）
5. 胜率
6. 今年以来收益率

## 注意事项

- 本项目依赖 Oracle 数据库存储行情数据，首次使用需完成数据库初始化
- `config.xlsx` 中的参数范围需要根据具体品种合理设置
- 模拟交易功能需要 Wind 终端支持，且需在交易时段运行
- 回测结果文件采用 GB2312 编码（兼容 Excel 中文）

## License

MIT License - 详见 [LICENSE](LICENSE) 文件。

## 免责声明

本项目仅用于量化策略研究与学习，不构成任何投资建议。基于本系统进行的任何实盘交易，风险由使用者自行承担。

## 联系方式

如有问题或合作意向，欢迎联系：

- **📧 邮箱**：hu18929301517@qq.com
- **📱 电话**：18929301517
- **💬 微信**：18929301517
