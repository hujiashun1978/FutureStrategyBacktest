# -*- coding: utf-8 -*-
import datetime as dt
import pandas as pd
import numpy as np
import copy

from common import database as db
from common import portfolio as pf
from common import backtest
from common import trading_argument as ta
from common import candlestick_indicator as ci

"""
# 辅助程序包
"""
#--------------------------------------------------------------
# 获取 start_end、end_date 之间排序后的交易日list
def get_trading_dates(start_date, end_date): 
    """
    # start_date: 格式YYYY-MM-DD，可以是交易日，也可以是自然日
    # end_date: 格式YYYY-MM-DD，可以是交易日，也可以是自然日
    # 返回排序后交易日的list，包括 start_date、end_date（如果 start_date、end_date 是交易日）
    """   
    sql = '''
    select trading_date
    from trading_calendar
    where trading_date >= '%s'
    and trading_date <= '%s'
    '''%(start_date, end_date)
    df = db.query(sql)
    return sorted(list(df['trading_date'])) 

#--------------------------------------------------------------
# 获取 date 前第 n 个交易日
def get_forward_trading_date(date, n):
    """
    # date: 格式YYYY-MM-DD，可以是交易日，也可以是自然日
    # n: >=0，往前 n 个交易日。
    #   当 date 不是交易日时，n=0与n=1的返回值时一样的，都是 date 前 1 个交易日
    #   当 date 是交易日时，n=0 返回 date 本身，n=1返回 date 前 1 个交易日
    # 返回交易日，格式YYYY-MM-DD
    """
    sql = '''
    select trading_date
    from trading_calendar
    where trading_date <= '%s'
    order by trading_date desc
    '''%(date)
    df = db.query(sql)
    # date 不是交易日
    if date > df['trading_date'][0]:
        if n == 0:
            return df['trading_date'][0]
        else:
            return df['trading_date'][n-1]
    else:
        return df['trading_date'][n]
    
#--------------------------------------------------------------
# 获取 date 后第 n 个交易日
def get_backward_trading_date(date, n):
    """
    # date: 格式YYYY-MM-DD，可以是交易日，也可以是自然日
    # n: >=0，往后 n 个交易日。
    #   当 date 不是交易日时，n=0与n=1的返回值时一样的，都是 date 后 1 个交易日
    #   当 date 是交易日时，n=0 返回 date 本身，n=1返回 date 后 1 个交易日
    # 返回交易日，格式YYYY-MM-DD
    """
    sql = '''
    select trading_date
    from trading_calendar
    where trading_date >= '%s'
    order by trading_date
    '''%(date)
    df = db.query(sql)
    # date 不是交易日
    if date < df['trading_date'][0]:
        if n == 0:
            return df['trading_date'][0]
        else:
            return df['trading_date'][n-1]
    else:
        return df['trading_date'][n]

#--------------------------------------------------------------
# 将原始交易数据进行格式化，用于计算策略绩效
def format_trading_for_performance(trading_df):
    """
    # 处理交易记录，生成特定需要的交易记录    
    # 开仓平仓作为一组交易信息输出，同时计算交易利润
    # 一对交易包括开仓记录和平仓记录：
    # （1）一次开仓，分多次平仓，则会根据平仓数据拆分为多次交易
    # （2）多次开仓，一次平仓，则会根据开仓数据拆分为多次交易
    # （3）根据时间顺序原则，先开仓与先平仓进行匹配，得到开平仓交易对
    # （4）如果剩余单独的开仓或者平仓记录，则不匹配
    """
    trading_list = []
    trading_df = copy.deepcopy(trading_df)
    trading_df = trading_df[trading_df['volume'] > 0] # 排除异常交易记录
    # 开平仓匹配
    while len(trading_df) > 0:       
        trading_df = trading_df.sort_values(by = ['trading_date', 'finished_date', 'finished_time'])
        trading_df.index = range(len(trading_df))
        first_index = 0
        # 第 1 笔是平仓记录，直接输出
        if trading_df.loc[first_index,'open_cover'] == 'COVER':
            row = trading_df.loc[first_index]
            trading = [row['code'],row['name'],row['multiplier'],row['volume'],
                       None,None,None,None,None,None,None,None, 
                       row['trading_date'],row['finished_date'],row['finished_time'],row['buy_sell'],row['price'],row['fee'],row['memo']]   
            trading_list.append(trading)
            # 更新数量
            trading_df.loc[first_index,'volume'] = 0
        # 第 1 笔是开仓记录，则匹配平仓记录
        else:
            cover_df = trading_df[ (trading_df['code'] == trading_df.loc[first_index,'code'])
                                 & (trading_df['open_cover'] == 'COVER') 
                                 & (trading_df['buy_sell'] != trading_df.loc[first_index,'buy_sell'])
                                 ]
            # 只有开仓，没有平仓，直接输出
            if cover_df.empty:
                row = trading_df.loc[first_index]
                trading = [row['code'],row['name'],row['multiplier'],row['volume'],
                           row['trading_date'],row['finished_date'],row['finished_time'],row['buy_sell'],row['price'],row['fee'],row['memo'],
                           None,None,None,None,None,None,None]
                trading_list.append(trading)
                # 更新数量
                trading_df.loc[first_index,'volume'] = 0
            # 与平仓记录逐笔匹配
            else:
                cover_df = cover_df.sort_values(by = ['trading_date', 'finished_date', 'finished_time'])            
                for cover_index in cover_df.index:
                    # 一次开仓，多次平仓
                    if trading_df.loc[first_index,'volume'] > trading_df.loc[cover_index,'volume']:
                        open_fee = trading_df.loc[first_index,'fee'] * (trading_df.loc[cover_index,'volume'] / trading_df.loc[first_index,'volume'])
                        open_fee = round(open_fee, 1)
                        trading_df.loc[first_index,'fee'] = trading_df.loc[first_index,'fee'] - open_fee # 更新开仓费用
                        
                        volume = trading_df.loc[cover_index,'volume'] # 交易数量
                        trading_df.loc[first_index,'volume'] = trading_df.loc[first_index,'volume'] - volume # 更新开仓数量
                        trading_df.loc[cover_index,'volume'] = 0 # 更新平仓数量
                        
                        cover_fee = round(trading_df.loc[cover_index,'fee'], 1)  
                    # 多次开仓，一次平仓
                    else:
                        open_fee = round(trading_df.loc[first_index,'fee'], 1)
                        
                        cover_fee = trading_df.loc[cover_index,'fee'] * (trading_df.loc[first_index,'volume'] / trading_df.loc[cover_index,'volume'])
                        cover_fee = round(cover_fee, 1)
                        trading_df.loc[cover_index,'fee'] = trading_df.loc[cover_index,'fee'] - cover_fee # 更新平仓费用
                        
                        volume = trading_df.loc[first_index,'volume'] # 交易数量
                        trading_df.loc[first_index,'volume'] = 0 # 更新开仓数量
                        trading_df.loc[cover_index,'volume'] = trading_df.loc[cover_index,'volume'] - volume # 更新平仓数量
                    ###################################    
                    trading = [
                        # 公共
                        trading_df.loc[first_index,'code'],trading_df.loc[first_index,'name'],
                        trading_df.loc[first_index,'multiplier'],volume,
                        # 开仓
                        trading_df.loc[first_index,'trading_date'],trading_df.loc[first_index,'finished_date'],
                        trading_df.loc[first_index,'finished_time'],trading_df.loc[first_index,'buy_sell'],
                        trading_df.loc[first_index,'price'],open_fee,
                        trading_df.loc[first_index,'memo'],
                        # 平仓
                        trading_df.loc[cover_index,'trading_date'],trading_df.loc[cover_index,'finished_date'],
                        trading_df.loc[cover_index,'finished_time'],trading_df.loc[cover_index,'buy_sell'],
                        trading_df.loc[cover_index,'price'],cover_fee,
                        trading_df.loc[cover_index,'memo']
                    ]
                    trading_list.append(trading)
                    # 本次开仓记录处理完成，退出当前匹配
                    if trading_df.loc[first_index,'volume'] == 0:
                        break
        # 排除已经处理的交易
        trading_df = trading_df[trading_df['volume'] > 0]
    trading_df = pd.DataFrame(trading_list)
    trading_df.columns = ['code', 'name', 'multiplier', 'volume', 
                          'open_trading_date', 'open_finished_date', 'open_finished_time', 'open_buy_sell', 'open_price', 'open_fee', 'open_memo',
                          'cover_trading_date', 'cover_finished_date', 'cover_finished_time', 'cover_buy_sell', 'cover_price', 'cover_fee', 'cover_memo']
    
    ############################################
    # 计算交易利润
    def compute_profit(row):
        profit = -row['open_fee']
        if row['cover_trading_date'] is not None:
            profit = profit - row['cover_fee']
            if row['open_buy_sell'] == 'BUY':
                profit = profit + (row['cover_price'] - row['open_price']) * row['volume'] * row['multiplier']
            elif row['open_buy_sell'] == 'SELL':
                profit = profit + (row['open_price'] - row['cover_price']) * row['volume'] * row['multiplier']
        return profit
    ############################################
    trading_df['profit'] = trading_df.apply(compute_profit, axis = 1)
    return trading_df      

#--------------------------------------------------------------
# 将原始交易数据进行格式化，用于K线画图
def format_trading_for_chart(trading_df, minute):
    """
    # 处理交易记录，生成特定需要的交易记录    
    # 同一个时间（如同一天、同一K线）有多条开仓或平仓记录，则将所有开仓或平仓记录合并
    # 
    """
    trading_list = []
    trading_df = copy.deepcopy(trading_df)
    trading_df = trading_df[trading_df['volume'] > 0] # 排除异常交易记录
    if minute:
        trading_df['datetime'] = trading_df['finished_date'] +' '+ trading_df['finished_time']
    else:
        trading_df['datetime'] = trading_df['finished_date']
        
    trading_df = trading_df.loc[:,['datetime','code','buy_sell','open_cover','price','volume']] 
    for datetime in sorted(set(trading_df['datetime'])):
        cover_code = None
        cover_buy_sell = None
        cover_volume = None
        cover_price = None
        open_code = None
        open_buy_sell = None
        open_volume = None
        open_price = None        
        cover_df = trading_df[(trading_df['datetime'] == datetime)&(trading_df['open_cover'] == 'COVER')]
        open_df = trading_df[(trading_df['datetime'] == datetime)&(trading_df['open_cover'] == 'OPEN')]
        if not cover_df.empty:
            cover_code = list(cover_df['code'])[0]
            cover_buy_sell = list(cover_df['buy_sell'])[0]
            cover_volume = np.sum(cover_df['volume'])
            cover_price = np.average(cover_df['price'])
        if not open_df.empty:
            open_code = list(open_df['code'])[0]
            open_buy_sell = list(open_df['buy_sell'])[0]
            open_volume = np.sum(open_df['volume'])
            open_price = np.average(open_df['price'])
            
        trading_list.append([datetime,
                          cover_code,cover_buy_sell,cover_volume,cover_price, 
                          open_code,open_buy_sell,open_volume,open_price])
    trading_df = pd.DataFrame(trading_list)
    trading_df.columns = ['datetime',
                          'cover_code','cover_buy_sell','cover_volume','cover_price', 
                          'open_code','open_buy_sell','open_volume','open_price']
    return trading_df    
#--------------------------------------------------------------
# 将组合数据转换为DF格式，并返回
def format_portfolio_data(portfolios):
    """
    将回测/模拟交易结果，包括资产、持仓和交易数据由List转化为DF，方便输出
    # portfolios: List[Portfolio]
    """
    asset_list = []
    position_list = []
    trading_list = []
    for portfolio in portfolios:
        trading_date = portfolio.trading_date
        alist = portfolio.asset.to_list()
        alist.insert(0, trading_date)
        asset_list.append(alist)
        for position in portfolio.position_box.get_all_positions():
            plist = position.to_list()
            plist.insert(0, trading_date)            
            position_list.append(plist)
        for trading in portfolio.tradings:
            tlist = trading.to_list()
            tlist.insert(0, trading_date)            
            trading_list.append(tlist)
           
    # 资产
    asset_columns = ['trading_date', 'init_asset', 'total_asset', 'nav', 'profit'] 
    asset_df = pd.DataFrame(asset_list, columns = asset_columns)       
    asset_df = asset_df.sort_values(by = ['trading_date'])
    # 持仓
    position_columns = ['trading_date', 'code', 'name', 'multiplier', 'long_short', 'pre_price', 'price', 
                        'volume', 'profit', 'memo']
    position_df = pd.DataFrame(position_list, columns = position_columns)
    position_df = position_df.sort_values(by = ['trading_date', 'code'])
    # 交易
    trading_columns = ['trading_date', 'finished_date', 'finished_time', 'code', 'name', 'multiplier',
                       'buy_sell', 'open_cover', 'price', 'volume', 'fee', 'memo']        
    trading_df = pd.DataFrame(trading_list, columns = trading_columns)
    trading_df = trading_df.sort_values(by = ['trading_date', 'finished_date', 'finished_time'])

    return asset_df, position_df, trading_df

#--------------------------------------------------------------   
# 进行遍历回测，并返回最优参数和参数得分
def get_best_strategy_arguments(strategy_path, signal, end_date, optimise_days_list, leverage, loopers): 
    """
    # end_date: 回测结束日期
    # optimise_days_list：回测前推日期列表，end_date - optimise_days = start_date
    # 返回策略的最优参数及评分
    """
    perf = None
    for optimise_days in optimise_days_list:
        start_date = get_forward_trading_date(end_date, optimise_days)
        portfolio = pf.Portfolio(get_forward_trading_date(start_date, 1), pf.Asset())
        bt = backtest.LoopBacktest(strategy_path, start_date, end_date, signal, portfolio, leverage, loopers)
        perf_df = bt.run()
        if perf is None:
            perf = perf_df
        else:
            perf = pd.concat(objs = [perf, perf_df])
    # 选择最优参数
    perf = perf.sort_values(by = ['score', '年化收益率', '夏普比率', '最大回撤', '胜率', '今年以来收益率'])    
    select = perf.tail(1)
    strategy_score = list(select['score'])[0]
    strategy_arguments = {}   
    for name in bt.get_argument_names():
        strategy_arguments[name] = list(select[name])[0]
        
    return strategy_arguments, strategy_score

#--------------------------------------------------------------
# 获取期货日价格
def get_future_day_price(future_code, trading_date, price_type):
    """ 
    price_type：交易价格类型，
                open_price 表示取开盘价作为交易价格
                close_price 表示取收盘价作为交易价格
    """
    price = 0
    sql = '''
    select high_price, open_price, low_price, close_price 
    from future_daily_quotation
    where trading_date = '%s'
    and code = '%s'
    '''%(trading_date, future_code)
    data = db.query(sql)
    price = data[price_type][0]
    # 找不到开盘价，则用收盘价
    if price is None:
        price = data['close_price'][0]

    return price

#--------------------------------------------------------------
# 获取期货Bar价格
def get_future_bar_price(future_code, datetime, price_type):
    """ 
    计算大于 datetime 这个时间最近时间的价格
    price_type：交易价格类型，
                open_price 表示取开盘价作为交易价格
                close_price 表示取收盘价作为交易价格
    """
    price = 0
    table_name = 'future_minute_quotation_'+ get_name_from_code(future_code)
    sql = '''
    select nature_date, nature_time, high_price, open_price, low_price, close_price 
    from %s
    where code = '%s'
      and nature_date = '%s'
      and nature_time > '%s'
    union
    select nature_date, nature_time, high_price, open_price, low_price, close_price 
    from %s
    where code = '%s'
      and nature_date > '%s'
      and nature_date <= '%s'
    '''%(table_name, future_code, datetime.split(' ')[0], datetime.split(' ')[1], 
         table_name, future_code, datetime.split(' ')[0], get_backward_trading_date(datetime.split(' ')[0], 1))
    data = db.query(sql)
    data = data[data[price_type].notnull()]
    data = data.sort_values(by = ['nature_date', 'nature_time'])
    price = list(data.head(1)[price_type])[0]

    return price

#--------------------------------------------------------------
# 获取期货合约的平仓日
def get_cover_date(future_code):
    if future_code[:2] in ['IF','IH','IC']: # 指数期货，到期日为最后平仓日
        sql = '''
        select a.last_trading_date as trading_date
        from future_info a
        where a.code = '%s'
        '''%(future_code)
        data = db.query(sql)
        cover_date = data.loc[0,'trading_date']            
    else: # 商品期货，交割前月最后 1 个交易日为最后平仓日
        sql = '''
        select b.trading_date, a.last_trading_date
        from future_info a, trading_calendar b
        where a.code = '%s'
        and b.trading_date < substr(a.last_trading_date,0,8) || '01'
        order by b.trading_date desc
        '''%(future_code)
        data = db.query(sql)
        cover_date = data.loc[0,'trading_date'] 
    return cover_date

#--------------------------------------------------------------
# 格式化 交易参数列表 
def format_strategy_argument(strategy_argument_list):
    data = []
    names = ['strategy_name', 'start_date', 'end_date', 'action']
    for strategy_argument in strategy_argument_list:
        data_value = []
        for name in names:
            data_value.append(strategy_argument[name])
        argument_value = []
        for name, value in strategy_argument.items():
            if name not in names:
                argument_value.append(str(name) +':'+ str(strategy_argument[name]))
        data_value.append('&'.join(argument_value))
        data.append(data_value)
    names.append('argument')
    df = pd.DataFrame(data = data, columns = names)    
    df['时间'] = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    return df

#--------------------------------------------------------------   
# 获取某期货的某交易参数的具体值
def get_trading_argument(future_name, argument_name):
    return ta.trading_arguments[future_name][argument_name]

#--------------------------------------------------------------
def get_name_from_code(future_code):
    name = []
    for c in list(future_code):
        if c in ['0','1','2','3','4','5','6','7','8','9']:
            break
        else:
            name.append(c)
    return ''.join(name)

#--------------------------------------------------------------   
# 获取某期货的某交易参数的具体值
def get_plot_indicators(indicator_names):
    plot_indicators = copy.deepcopy(ci.candlestick_indicators)
    for plot, indicators in ci.candlestick_indicators.items():
        for indicator_name in indicators.keys():
            if indicator_name not in indicator_names:
                plot_indicators.get(plot).pop(indicator_name)
    
    return plot_indicators

#--------------------------------------------------------------  