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
# 双均线策略逻辑
# 短均线向上突破长均线，平空头，买入多头
# 短均线向下突破长均线，平多头，买入空头
# 第一天入场时的特殊情况：如果短均线在上，买入多头；如果短均线在下，买入空头；
"""
class IDayDma(stg.Strategy):
    #-----------------------------------------------------------------------------------
    def __init__(self, portfolio, signal, leverage, mode, **strategy_arguments):
        stg.Strategy.__init__(self, portfolio, signal, leverage, mode, **strategy_arguments)
        self.indicator = self._get_indicator()
        
    #-----------------------------------------------------------------------------------
    # 开仓逻辑
    def open_logic(self):
        self.future_code = self.signal.get_main_code(self.portfolio.trading_date)
        self.cover_date = helper.get_cover_date(self.future_code)
        sma = self.indicator.loc[self.portfolio.pre_trading_date,'sma']
        lma = self.indicator.loc[self.portfolio.pre_trading_date,'lma']
        
        # 买入开仓
        if sma > lma:
            memo = 'Buy Open，sma='+ str(sma) + ', lma='+ str(lma)
            self.to_open(self.future_code, self.future_name, 'BUY', memo)
        # 卖出开仓
        elif sma < lma:
            memo = 'Sell Open，sma='+ str(sma) + ', lma='+ str(lma)
            self.to_open(self.future_code, self.future_name, 'SELL', memo) 
                
    #----------------------------------------------------------------------------------- 
    # 平仓逻辑
    def cover_logic(self, position):       
        sma = self.indicator.loc[self.portfolio.pre_trading_date,'sma']
        lma = self.indicator.loc[self.portfolio.pre_trading_date,'lma']
        
        # 卖出平仓
        if position.long_short == 'LONG':
            if sma < lma:
                memo = 'Sell Cover，sma='+ str(sma) + ', lma='+ str(lma)
                self.to_cover(position, position.volume, memo)
        # 买入平仓
        elif position.long_short == 'SHORT':   
            if sma > lma:
                memo = 'Buy Cover，sma='+ str(sma) + ', lma='+ str(lma)
                self.to_cover(position, position.volume, memo)    
    
    #-----------------------------------------------------------------------------------    
    # 指标数据
    def _get_indicator(self):
        """
        一次性计算策略中用到的指标数据
        """
        indicator = self.signal.signal_data.loc[:,['trading_date','close_price']]
        indicator = indicator.set_index(['trading_date'])
        indicator = indicator.sort_index()
        indicator['sma'] = ta.MA(indicator['close_price'], self.strategy_arguments.get('s_ma'))
        indicator['sma'] = np.round(indicator['sma'], 1)
        indicator['lma'] = ta.MA(indicator['close_price'], self.strategy_arguments.get('l_ma'))
        indicator['lma'] = np.round(indicator['lma'], 1)
        return indicator
       
    #-----------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------