# -*- coding: utf-8 -*-
import os
import time
import pandas as pd
import copy

from common import performance_statistics as ps
from common import backtest
from common import portfolio as pf
from common import signal as sg
from common import helper
from common import paper_trading as pt

"""
工厂模块，负责进行策略回测、模拟交易的调度
"""
#---------------------------------------------------------------------------------- 
# 单策略简单回测（回测）
def run_simple_backtest(strategy, strategy_configs):
    """
    # 用于单个参数，单个期间回测，以检验策略逻辑及正确性
    """
    print('simple backtest is running...')
    sub_strategy_names = strategy['sub_strategy_name'].split(',')
    if len(sub_strategy_names) > 1 or strategy['sub_strategy_name'].find('&') != -1:
        print('simple backtest 只允许为单策略...')
        return
    index = strategy_configs[strategy_configs['strategy_name'] == sub_strategy_names[0]].index[0]
    strategy_config = strategy_configs.loc[index]
    
    strategy_path = './file/'+ strategy['strategy_name'] +'/'+ strategy['sub_strategy_name']
    start_date = helper.get_backward_trading_date(strategy['start_date'], 0)
    end_date = helper.get_forward_trading_date(strategy['end_date'], 0)
    signal = sg.Signal(strategy_config['future_name'], strategy_config['gap'], start_date, end_date)  
    portfolio = pf.Portfolio(helper.get_forward_trading_date(start_date, 1), pf.Asset())
    leverage = strategy_config['leverage']
    # 策略参数（测试时，取参数集合中的第一个）
    strategy_arguments = {}
    for argument in strategy_config['arguments'].split('&'):
        strategy_arguments[argument.split(':')[0]] = eval(argument.split(':')[1])[0][0]

    bt = backtest.Backtest(strategy_path, start_date, end_date, signal, portfolio, leverage, **strategy_arguments)
    bt.run_to_chart()

#----------------------------------------------------------------------------------  
# 单策略动态参数回测（回测）
def run_dynamic_argument_backtest(strategy, strategy_configs):
    """
    # 验证单个策略（参数自动切换）的准确性 
    """
    print('dynamic argument backtest is running...')  
    sub_strategy_names = strategy['sub_strategy_name'].split(',')
    if len(sub_strategy_names) > 1 or strategy['sub_strategy_name'].find('^') != -1:
        print('dynamic argument backtest 只允许为单策略...')
        return
    index = strategy_configs[strategy_configs['strategy_name'] == sub_strategy_names[0]].index[0]
    strategy_config = strategy_configs.loc[index]
    
    strategy_path = './file/'+ strategy['strategy_name'] +'/'+ strategy['sub_strategy_name']
    start_date = helper.get_backward_trading_date(strategy['start_date'], 0)
    end_date = helper.get_forward_trading_date(strategy['end_date'], 0)
    signal = sg.Signal(strategy_config['future_name'], strategy_config['gap'], start_date, end_date)      
    portfolio = pf.Portfolio(helper.get_forward_trading_date(start_date, 1), pf.Asset())
    leverage = strategy_config['leverage']    
    optimise_days_list = eval(strategy_config['optimise_days_list'])
    check_days = int(strategy_config['check_days'])
    loopers = []
    for argument in strategy_config['arguments'].split('&'):
        looper = backtest.Looper(name = argument.split(':')[0], items = eval(argument.split(':')[1]))
        loopers.append(looper)        

    bt = backtest.DynamicArgumentBacktest(strategy_path, start_date, end_date, signal, portfolio, 
                                          leverage, optimise_days_list, check_days, loopers)
    bt.run_to_console()

#----------------------------------------------------------------------------------  
# 单策略参数寻优（回测）
def run_loop_dynamic_argument_backtest(strategy, strategy_configs):
    """
    # 寻找['优化频率', '检查频率']组合，同时得到该组合对应的参数范围
    # 理论依据：认为一个良好策略有一个固定频率['优化频率', '检查频率']，
    # 在这个固定频率下有一个参数高原，在不同的行情下使用的参数可能不同。
    """
    """
    # 寻找步骤如下：
    #（1）确定回测起始截止日期（日策略：3、2、1年，Bar策略：2、1年）
    #（2）确定参数优化期间、参数更新频率组合
    #（3）确定参数范围
    #（4）执行回测
    #（5）如果无法得到理想的回测结果，可以考虑增加【'优化频率', '检查频率'】组合、或者扩大【参数范围】，重复上面的步骤
    #（6）如果还是无法得到理想的参数，则说明该策略不具有稳定性，需要调整策略逻辑。
    """  
    """
    如果 3年（Bar策略：2年）有多个时间期间，则增加回测天数，直到的得到合适的期间
    """
    print('loop dynamic argument backtest is running...')
    sub_strategy_names = strategy['sub_strategy_name'].split(',')
    if len(sub_strategy_names) > 1 or strategy['sub_strategy_name'].find('&') != -1:
        print('loop dynamic argument backtest 只允许为单策略...')
        return
    index = strategy_configs[strategy_configs['strategy_name'] == sub_strategy_names[0]].index[0]
    strategy_config = strategy_configs.loc[index]
    
    strategy_path = './file/'+ strategy['strategy_name'] +'/'+ strategy['sub_strategy_name']
    end_date = helper.get_forward_trading_date(strategy['end_date'], 0)
    leverage = strategy_config['leverage']
    # 优化频率、调仓频率所有组合
    day_data = [['60,'            ,60],['60,'            ,120],['60,'            ,180],['60,'            ,240],
                ['120,'           ,60],['120,'           ,120],['120,'           ,180],['120,'           ,240],
                ['180,'           ,60],['180,'           ,120],['180,'           ,180],['180,'           ,240],
                ['240,'           ,60],['240,'           ,120],['240,'           ,180],['240,'           ,240],
                ['60,120,'        ,60],['60,120,'        ,120],['60,120,'        ,180],['60,120,'        ,240],
                ['60,180,'        ,60],['60,180,'        ,120],['60,180,'        ,180],['60,180,'        ,240],
                ['60,240,'        ,60],['60,240,'        ,120],['60,240,'        ,180],['60,240,'        ,240],
                ['120,180,'       ,60],['120,180,'       ,120],['120,180,'       ,180],['120,180,'       ,240],
                ['120,240,'       ,60],['120,240,'       ,120],['120,240,'       ,180],['120,240,'       ,240],
                ['180,240,'       ,60],['180,240,'       ,120],['180,240,'       ,180],['180,240,'       ,240],
                ['60,120,180,'    ,60],['60,120,180,'    ,120],['60,120,180,'    ,180],['60,120,180,'    ,240],
                ['60,120,240,'    ,60],['60,120,240,'    ,120],['60,120,240,'    ,180],['60,120,240,'    ,240],
                ['60,180,240,'    ,60],['60,180,240,'    ,120],['60,180,240,'    ,180],['60,180,240,'    ,240],
                ['120,180,240,'   ,60],['120,180,240,'   ,120],['120,180,240,'   ,180],['120,180,240,'   ,240],
                ['60,120,180,240,',60],['60,120,180,240,',120],['60,120,180,240,',180],['60,120,180,240,',240],
               ]
    unfinished_day = pd.DataFrame(day_data,columns=['优化频率', '检查频率'])
    
    # 回测总期间
    dates = []
    years = 3
    if 'bar' in sub_strategy_names[0]:
        years = 2
    for i in range(years,0,-1):
        start_date = str(int(end_date[:4]) -i) + end_date[4:]
        dates.append([start_date, end_date])
        
    # 遍历器列表参数
    loopers = []
    for argument in strategy_config['arguments'].split('&'):
        looper = backtest.Looper(name = argument.split(':')[0], items = eval(argument.split(':')[1]))
        loopers.append(looper)     
    
    """
    策略参数范围筛选逻辑：
    （1）连续 3 年以上的得分大于等于 50
    （2）连续 2 年以上的得分大于等于 50
    如果回测结果满足以上条件，则认为参数范围有效。
    最后再根据最近 1 年的回测结果，人工确定参数优化期间和参数检查期间。
    
    如果回测结果不满足以上条件，则认为参数范围无效，需要调整参数范围或者策略逻辑。
    这样处理的优点是减少循环次数，提高回测效率。
    """
    pre_start_date = None
    pre_end_date = None
    for date in dates:
        start_date = helper.get_backward_trading_date(date[0],0)
        end_date = helper.get_forward_trading_date(date[1],0)
        if os.path.exists(strategy_path +'/bt_dynamic_performance.csv'):
            perf = pd.read_csv(strategy_path +'/bt_dynamic_performance.csv', encoding = 'gb2312')
            if pre_start_date is not None:
                unfinished_perf = perf[(perf['start_date'] == int(helper.get_forward_trading_date(pre_start_date, 1).replace('-','')))
                                      &(perf['end_date'] == int(pre_end_date.replace('-','')))]
                unfinished_day = unfinished_perf[unfinished_perf['score'] >= 50].loc[:,['优化频率','检查频率']]
            finished_perf = perf[(perf['start_date'] == int(helper.get_forward_trading_date(start_date, 1).replace('-','')))
                                &(perf['end_date'] == int(end_date.replace('-','')))]
            finished_day = finished_perf.loc[:,['优化频率','检查频率']]
            finished_day['完成'] = 'Y'
            unfinished_day = pd.merge(left = unfinished_day, right = finished_day, on = ['优化频率','检查频率'], how = 'left')
            unfinished_day = unfinished_day[unfinished_day['完成'].isnull()]
                
            pre_start_date = start_date
            pre_end_date = end_date
        
        if unfinished_day.empty:
            continue
                    
        signal = sg.Signal(strategy_config['future_name'], strategy_config['gap'], start_date, end_date)
        portfolio = pf.Portfolio(helper.get_forward_trading_date(start_date, 1), pf.Asset())
        unfinished_day['优化频率'] = unfinished_day['优化频率'].apply(lambda x: [int(day) for day in x.split(',') if day!='']) 
        for i in unfinished_day.index:    
            optimise_days_list = unfinished_day.loc[i,'优化频率']
            check_days = int(unfinished_day.loc[i,'检查频率'])
            bt = backtest.DynamicArgumentBacktest(strategy_path, start_date, end_date, signal, portfolio, 
                                                  leverage, optimise_days_list, check_days, loopers)            
            bt.run_for_loop()
            
#----------------------------------------------------------------------------------
# 动态策略回测
def run_dynamic_strategy_backtest(strategy, strategy_configs):
    """
    # 用于测试动态策略的正确性
    # 动态策略指一个策略包括多个子策略，但同时只允许一个表现最优的子策略运行，
    # 子策略间会相互切换，切换时在上一个子策略的基础上进行
    """
    print('dynamic strategy backtest is running...')
    sub_strategy_names = strategy['sub_strategy_name'].split(',')
    if len(sub_strategy_names) > 1:
        print('dynamic strategy backtest 只允许为或策略...')
        return
    # 只有一个策略，判断是否包含两个串行策略
    sub_strategy_names = sub_strategy_names[0].split('^')
    if len(sub_strategy_names) < 2:
        print('dynamic strategy backtest 至少包含两个单策略...')
        return
    
    strategy_path = './file/'+ strategy['strategy_name'] +'/'+ strategy['sub_strategy_name']
    start_date = helper.get_backward_trading_date(strategy['start_date'], 0)
    end_date = helper.get_forward_trading_date(strategy['end_date'], 0)     
    portfolio = pf.Portfolio(helper.get_forward_trading_date(start_date, 1), pf.Asset())    
    bt = backtest.DynamicStrategyBacktest(strategy_path, start_date, end_date, portfolio, strategy_configs)
    bt.run_to_console()

#----------------------------------------------------------------------------------    
# 多策略并行回测
def run_multi_strategy_backtest(strategy, strategy_configs):  
    strategy_path = './file/'+ strategy['strategy_name']
    asset_df = None # 回测结果（净值）
    formated_trading_df = None # 回测结果（交易）
    
    start_date = strategy['start_date']
    end_date = strategy['end_date']    
    portfolio = pf.Portfolio(helper.get_forward_trading_date(start_date, 1), pf.Asset())
    for sub_strategy_name in strategy['sub_strategy_name'].split(','):
        sub_strategy_path = strategy_path +'/'+ sub_strategy_name
        if '^' in sub_strategy_name:# 动态策略
            bt = backtest.DynamicStrategyBacktest(sub_strategy_path, start_date, end_date, portfolio, strategy_configs)
            asset,_,_,formated_trading = bt.run_for_multi_strategy()
        else:# 单个策略
            index = strategy_configs[strategy_configs['strategy_name'] == sub_strategy_name].index[0]
            strategy_config = strategy_configs.loc[index]
            
            optimise_days_list = eval(strategy_config['optimise_days_list'])
            check_days = int(strategy_config['check_days'])
            signal = sg.Signal(strategy_config['future_name'], strategy_config['gap'], start_date, end_date)
            leverage = strategy_config['leverage']
            loopers = []
            for argument in strategy_config['arguments'].split('&'):
                looper = backtest.Looper(name = argument.split(':')[0], items = eval(argument.split(':')[1]))
                loopers.append(looper)
            bt = backtest.DynamicArgumentBacktest(sub_strategy_path, start_date, end_date, signal, portfolio, 
                                                  leverage, optimise_days_list, check_days, loopers)
            asset,_,_,formated_trading = bt.run_for_multi_strategy()
            
        # 保持本次回测结果
        if asset_df is None:
            asset_df = asset
        else:
            asset_df = pd.concat(objs = [asset_df, asset], sort = False)
            asset_df = asset_df.groupby(by = ['trading_date']).sum()
            asset_df['trading_date'] = asset_df.index
            asset_df['nav'] = round(asset_df['total_asset'] / asset_df['init_asset'], 3)
        if formated_trading_df is None:
            formated_trading_df = formated_trading
        else:
            formated_trading_df = pd.concat(objs = [formated_trading_df, formated_trading], sort = False)        
    # 输出回测结果
    asset_df = asset_df.loc[:,['trading_date','init_asset','total_asset','nav','profit']]   
    asset_df.to_csv(strategy_path + '/bt_asset.csv', encoding = 'gb2312', index = False)
    formated_trading_df.to_csv(strategy_path + '/bt_formated_trading.csv', encoding = 'gb2312', index = False)
    perf = ps.PerformanceStatistics(asset_df, formated_trading_df)
    perf.to_console()
        
#---------------------------------------------------------------------------------- 
# 抓取行情（模拟交易）
def run_quotation(trading_date, strategy_df):
    """
    需要抓取行情的代码包括：持仓代码、主力合约（Sigal）
    """
    print('行情抓取日期：'+ trading_date)
    
    # 需要抓取行情的代码
    codes = []
    for i in strategy_df.index:    
        strategy = strategy_df.loc[i]
        for sub_strategy_name in strategy['sub_strategy_name'].split(','):
            # 主力合约
            for sss_name in sub_strategy_name.split('&'):
                main_codes = helper.get_main_codes(str.upper(sss_name.split('_')[0]), trading_date, trading_date)
                codes.append(main_codes[trading_date])
                    
            # 持仓代码
            position_file = './file/'+ strategy['strategy_name'] +'/'+ sub_strategy_name +'/pt_position.csv'
            if os.path.exists(position_file):
                position = pd.read_csv(position_file, encoding = 'gb2312')
                max_date = max(position['trading_date'])
                position = position[position['trading_date'] == max_date]
                position = position[position['volume'] > 0]
                [codes.append(code) for code in list(position['code'])]

    # 抓取实时行情
    fields =  ['RT_ASK1','RT_ASIZE1','RT_LAST','RT_BID1','RT_BSIZE1'] # 只抓卖1价、卖1量、最新价、买1价、买1量
    quotation = pt.Quotation(trading_date, list(set(codes)), fields)
    quotation.run()

#----------------------------------------------------------------------------------        
# 执行交易（模拟交易）
def run_paper_trading(trading_date, strategy, strategy_configs):
    print(strategy['strategy_name'] + ' strategy paper trading is running...')
    print('模拟交易日期：'+ trading_date)
     
    strategy_path = './file/'+ strategy['strategy_name']
    asset_df = None # 模拟交易结果（净值）
    for sub_strategy_name in strategy['sub_strategy_name'].split(','):
        sub_strategy_path = strategy_path +'/'+ sub_strategy_name
        paper_trading = pt.PaperTrading(sub_strategy_path, trading_date, strategy_configs)
        asset,_,_ = paper_trading.run()
    
        # 保持本次模拟结果
        if asset_df is None:
            asset_df = asset
        else:
            asset_df = pd.concat(objs = [asset_df, asset], sort = False)
            asset_df = asset_df.groupby(by = ['trading_date']).sum()
            asset_df['trading_date'] = asset_df.index
            asset_df['nav'] = round(asset_df['total_asset'] / asset_df['init_asset'], 3)
    # 输出模拟结果
    asset_df = asset_df.loc[:,['trading_date','init_asset','total_asset','nav','profit']]   
    asset_df.to_csv(strategy_path + '/pt_asset.csv', encoding = 'gb2312', index = False)
    
#----------------------------------------------------------------------------------