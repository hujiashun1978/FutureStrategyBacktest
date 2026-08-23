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
# 布林线策略逻辑：
（1）价格在上轨道做多，价格在下轨道做空
（2）上轨道运行忽然逆转破位中轨道，则多单全部平仓；下轨道运行忽然逆转破位中轨道，则空单全部平仓！
（3）布林带口子缩合为震荡行情，口子一旦撕开，马上走单边，即盘整结束进入单边行情。（暂时无法量化）
"""
class IDayBoll(stg.Strategy):
    #-----------------------------------------------------------------------------------
    def __init__(self, signal, leverage, mode, **strategy_arguments):
        stg.Strategy.__init__(self, signal, leverage, mode, **strategy_arguments)
    
    #-----------------------------------------------------------------------------------
    # 开仓逻辑
    def goto_open(self, portfolio):
        self.future_code = self.signal.get_main_code(portfolio.trading_date)
        self.cover_date = helper.get_cover_date(self.future_code)
        upper_list, middle_list, lower_list, close_list = self._get_signal_data(portfolio.pre_trading_date)

        # 开多仓
        if close_list[-1] > upper_list[-1]:
            memo = 'Open Long, close='+ str(close_list[-1]) + ', upper='+ str(upper_list[-1])
            self.open(portfolio, self.future_code, self.future_name, 'LONG', memo)
        # 开空仓
        elif close_list[-1] < lower_list[-1]:
            memo = 'Open Short, close='+ str(close_list[-1]) + ', lower='+ str(lower_list[-1])
            self.open(portfolio, self.future_code, self.future_name, 'SHORT', memo)          
                
    #----------------------------------------------------------------------------------- 
    # 平仓逻辑
    def goto_cover(self, portfolio, position):       
        upper_list, middle_list, lower_list, close_list = self._get_signal_data(portfolio.pre_trading_date)
        
        # 平多头
        if position.long_short == 'LONG':
            if close_list[-2] >= middle_list[-2] and close_list[-1] < middle_list[-1]:
                memo = 'Cover Long, close_2='+ str(close_list[-2]) +', middle_2='+ str(middle_list[-2])
                memo = memo +', close_1='+ str(close_list[-1]) +', middle_1='+ str(middle_list[-1])
                self.cover(portfolio, position, position.volume, memo)
        # 平空头
        elif position.long_short == 'SHORT':   
            if close_list[-2] <= middle_list[-2] and close_list[-1] > middle_list[-1]:
                memo = 'Cover Short, close_2='+ str(close_list[-2]) +', middle_2='+ str(middle_list[-2]) 
                memo = memo +', close_1='+ str(close_list[-1]) +', middle_1='+ str(middle_list[-1])
                self.cover(portfolio, position, position.volume, memo)    
    
    #-----------------------------------------------------------------------------------    
    # 指标信号数据
    def _get_signal_data(self, pre_trading_date):
        n_ma = self.strategy_arguments.get('n_ma')
        n_std = self.strategy_arguments.get('n_std') /10
        close = self.signal.get_close_price(end_date = pre_trading_date)
        close = close.sort_index().astype(np.float)       
        upper_list, middle_list, lower_list = ta.BBANDS(close, n_ma, n_std, n_std)
        return np.round(upper_list,2), np.round(middle_list,2), np.round(lower_list,2), close
       
    #-----------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------