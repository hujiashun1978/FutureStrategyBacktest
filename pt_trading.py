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
    
    # 模拟交易日期
    asset_file = './file/'+ strategy_df.loc[strategy_df.index[0]]['strategy_name'] +'/pt_asset.csv'
    if os.path.exists(asset_file):
        df = pd.read_csv(asset_file, encoding = 'gb2312')
        trading_date = df['trading_date'].max()
        trading_date = helper.get_backward_trading_date(trading_date, 1)
    else:
        trading_date = dt.datetime.now().strftime('%Y-%m-%d')
    trading_date = '2019-09-02' # 手工修复某日的模拟交易
    
    # 模拟交易过程：
    for i in strategy_df.index:    
        factory.run_paper_trading(trading_date, strategy_df.loc[i], strategy_configs)
        
#-------------------------------------------------        
if __name__=='__main__':
    run()
