# -*- coding: utf-8 -*-
import os
import pandas as pd
import datetime as dt

from common import factory
from common import helper

"""
模拟交易模块入口
"""
def run():
    # 读入有效的模拟交易策略
    strategy_df = pd.read_excel('config.xlsx', sheet_name = 'strategy')
    strategy_configs = pd.read_excel('config.xlsx', sheet_name = 'strategy_config')
    strategy_df = strategy_df[strategy_df['paper_trading'] == 'Y']
    
    # 抓取行情
    current_time = dt.datetime.now().strftime('%H:%M:%S')
    current_date = dt.datetime.now().strftime('%Y-%m-%d')
    if current_time < '15:00:00':
        trading_date = helper.get_forward_trading_date(current_date, 0)
    else:
        trading_date = helper.get_backward_trading_date(current_date, 1)
    factory.run_quotation(trading_date, strategy_df)
    
#-------------------------------------------------        
if __name__=='__main__':
    run()