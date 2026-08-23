# -*- coding: utf-8 -*-
import pandas as pd
import datetime as dt

from common import factory
from common import helper

"""
回测模块入口
"""
strategy_df = pd.read_excel('config.xlsx', sheet_name = 'strategy')
strategy_configs = pd.read_excel('config.xlsx', sheet_name = 'strategy_config')
strategy_df = strategy_df[strategy_df['backtest'] == 'Y']
for i in strategy_df.index:
    strategy = strategy_df.loc[i]
    #factory.run_simple_backtest(strategy, strategy_configs)
    #factory.run_dynamic_argument_backtest(strategy, strategy_configs)
    #factory.run_loop_dynamic_argument_backtest(strategy, strategy_configs)
    factory.run_dynamic_strategy_backtest(strategy, strategy_configs)
    #factory.run_multi_strategy_backtest(strategy, strategy_configs)