# -*- coding: utf-8 -*-
import numpy as np
import pandas as pd
import copy
import talib as ta

from common import database as db
from common import helper
from common import portfolio as pf
from strategy import strategy as stg
"""
# 策略模块包，负责策略具体逻辑实现。
# 策略实现逻辑是按日进行的，同一日的逻辑都在这里处理
# 类名与文件名有密切关系，将文件名的各个首字母大写，并去掉下划线就得到类名
"""
"""
# DMA（双均线）策略逻辑
......
"""
class IBarDma(stg.Strategy):
    #-----------------------------------------------------------------------------------
    def __init__(self, portfolio, signal, leverage, mode, **strategy_arguments):
        stg.Strategy.__init__(self, portfolio, signal, leverage, mode, **strategy_arguments)
        self.indicator = self._get_indicator()
        
    #----------------------------------------------------------------------------------------------- 
    def open_logic(self, bar):
        self.future_code = self.signal.get_main_code(self.portfolio.trading_date)
        self.cover_date = helper.get_cover_date(self.future_code)   
        sma = self.indicator.loc[bar.end_datetime,'sma']
        lma = self.indicator.loc[bar.end_datetime,'lma']

        # 开多仓
        if sma > lma:
            memo = 'Open Long, sma='+ str(sma) + ', lma='+ str(lma)
            self.to_open(self.future_code, self.future_name, 'BUY', memo, bar)
        # 开空仓
        elif sma < lma:
            memo = 'Open Short, sma='+ str(sma) + ', lma='+ str(lma)
            self.to_open(self.future_code, self.future_name, 'SELL', memo, bar) 
        
    #-----------------------------------------------------------------------------------------------
    def cover_logic(self, position, bar):
        sma = self.indicator.loc[bar.end_datetime,'sma']
        lma = self.indicator.loc[bar.end_datetime,'lma']       
        
        # 平多头
        if position.long_short == 'LONG':
            if sma < lma:
                memo = 'Cover Long, sma='+ str(sma) + ', lma='+ str(lma)
                self.to_cover(position, position.volume, memo, bar)
        # 平空头
        elif position.long_short == 'SHORT':   
            if sma > lma:
                memo = 'Cover Short, sma='+ str(sma) + ', lma='+ str(lma)
                self.to_cover(position, position.volume, memo, bar)
                
    #-----------------------------------------------------------------------------------    
    # 指标信号数据
    def _get_indicator(self):
        """
        一次性计算策略中用到的指标数据
        """
        indicator = self.signal.signal_data.loc[:,['end_datetime','close_price']]
        indicator = indicator.set_index(['end_datetime'])
        indicator = indicator.sort_index()
        indicator['sma'] = ta.MA(indicator['close_price'], self.strategy_arguments.get('s_ma'))
        indicator['sma'] = np.round(indicator['sma'], 1)
        indicator['lma'] = ta.MA(indicator['close_price'], self.strategy_arguments.get('l_ma'))
        indicator['lma'] = np.round(indicator['lma'], 1)
        return indicator 
    
#-----------------------------------------------------------------------------------------