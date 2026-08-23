# -*- coding: utf-8 -*-
import pandas as pd

from common import database as db
from common import backtest
from common import portfolio as pf
from common import helper
#from common import paper_trading as pt
from common import performance_statistics as ps

"""
# 程序模块测试包
# 用于程序模块的单元测试
"""
#----------------------------------------------------------------------------
#trading_df = pd.read_csv('./file/M/pt_trading.csv', encoding = 'gb2312')
#df = helper.format_trading_for_performance(trading_df)

#print(df)
#----------------------------------------------------------------------------
#nav_df = pd.read_csv('./nav.csv', encoding = 'gb2312')
#nav_df = nav_df.loc[:,['trading_date','避险']]
#nav_df.columns = ['trading_date','nav']
#p = ps.PerformanceStatistics(nav_df)
#p.to_console()
#----------------------------------------------------------------------------
#codes = ['IH1905.CFE','IF1905.CFE','IC1905.CFE'] 
#fields =  ['RT_ASK1','RT_ASIZE1','RT_BID1','RT_BSIZE1']
#quotation = pt.Quotation('2019-04-30', codes, fields)
#quotation.run()
#----------------------------------------------------------------------------
#helper.get_main_code('M', '2019-03-28', '2019-04-15')
#helper.get_main_code('IF', '2019-04-15', '2019-04-25')


d = helper.get_backward_trading_date('2019-07-25', 0)
