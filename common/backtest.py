# -*- coding: utf-8 -*-
import os
import datetime as dt
import pandas as pd
import itertools
import numpy as np
import copy
import importlib

from common import performance_statistics as ps
from common import helper
from common import portfolio as pf
from common import signal as sg
from common import candlestick as cs

##########################################
# 回测程序包
##########################################

#-----------------------------------------------------------------------------------------------------
# 回测基础类（单次回测）
class Backtest:
    """
    # Backtest 实现了回测的核心，其他各类复杂的回测都是调用它来实现的
    """
    def __init__(self, strategy_path, start_date, end_date, signal, portfolio, leverage, **strategy_arguments):
        """
        # strategy_path
        # start_date: 回测开始日期（交易日）
        # end_date: 回测结束日期（交易日），且必须小于当前日期
        # signal：信号（Signal）
        # portfolio：组合（Portfolio）
        # leverage: 杠杠倍数。0表示不加杠杠，1表示加1倍杠杠。
        # strategy_arguments
        """
        self.strategy_path = strategy_path
        self.start_date = start_date
        self.end_date = end_date
        self.strategy_arguments = strategy_arguments
        
        # 创建文件目录
        if not os.path.exists(self.strategy_path):
            os.makedirs(self.strategy_path)
            
        # 初始化策略对象
        self.strategy_name = self.strategy_path.split('/')[-1]
        class_name = ''.join([char.capitalize() for char in self.strategy_name.split('_')])
        Class = getattr(importlib.import_module('strategy.'+ self.strategy_name), class_name)
        self.strategy = Class(portfolio, signal, leverage, 'BT', **self.strategy_arguments)
        
        # 回测结果，用于输出
        self.portfolios = []

    #------------------------------------------------------------------------------
    # 普通回测
    def run_to_console(self):
        """
        # 将回测结果输出到 csv 文件，并将回测绩效输出到控制台
        """
        self._run_strategy()
        # 将回测结果输出到 csv
        asset_df, position_df, trading_df = helper.format_portfolio_data(self.portfolios)       
        asset_df.to_csv(self.strategy_path +'/bt_asset.csv', encoding = 'gb2312', index = False)
        if not position_df.empty:
            position_df.to_csv(self.strategy_path +'/bt_position.csv', encoding = 'gb2312', index = False)
        if not trading_df.empty:
            trading_df.to_csv(self.strategy_path +'/bt_trading.csv', encoding = 'gb2312', index = False)
            formated_trading_df = helper.format_trading_for_performance(trading_df)            
            formated_trading_df.to_csv(self.strategy_path +'/bt_formated_trading.csv', encoding = 'gb2312', index = False)
        # 将回测绩效输出到 console
        perf = ps.PerformanceStatistics(asset_df, formated_trading_df)
        perf.to_console()
        
    #------------------------------------------------------------------------------
    # 特殊回测：用于K线展示
    def run_to_chart(self):
        """
        # 将回测结果输出到 csv 文件，并将回测结果用K线展示
        """
        self._run_strategy()
        # 将回测结果输出到 csv
        _, _, trading_df = helper.format_portfolio_data(self.portfolios)       
        if not trading_df.empty:
            trading_df.to_csv(self.strategy_path +'/bt_trading.csv', encoding = 'gb2312', index = False)
        # K 线展示回测结果
        cs.to_chart(self)
            
    #------------------------------------------------------------------------------
    # 特殊回测，用于批量参数回测
    def run_for_loop(self):
        """
        # 将回测结果（回测绩效）保存为 DF 格式，并返回
        """
        self._run_strategy()
        asset_df, _, trading_df = helper.format_portfolio_data(self.portfolios)
        if not trading_df.empty:
            trading_df = helper.format_trading_for_performance(trading_df)          
        perf = ps.PerformanceStatistics(asset_df, trading_df)
        perf_df = perf.to_df()
        perf_df = perf_df.set_index('item').T 
        perf_df.index.name = 'item'
        for i, key in enumerate(self.strategy_arguments): 
            perf_df.insert(i, key, self.strategy_arguments.get(key))
          
        perf_df.insert(0, 'start_date', int(helper.get_forward_trading_date(self.start_date, 1).replace('-','')))
        perf_df.insert(1, 'end_date', int(self.end_date.replace('-','')))
        perf_df['score'] = perf.get_performance_score()
        perf_df['时间'] = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        return perf_df
    
    #------------------------------------------------------------------------------
    # 特殊回测，用于动态参数回测
    def run_for_dynamic(self, action):
        self._run_strategy(action)
        
        continued = True # 继续使用该参数
        # action = A2/B4，表示没有找到合理参数，不进行交易，因此需要更换参数
        if action in ['A2','B4']:
            continued = False
        else:
            asset_df, _, _ = helper.format_portfolio_data(self.portfolios)
            # 比较回测收益与基准收益，以确定该参数是否优秀。如果优秀，则继续使用该参数，否则更换参数。
            #（1）基准收益在(-5, 5)之间，收益大于 0
            #（2）基准收益在(-5, 5)之外，收益大于基准收益绝对值 * 0.5
            #-------------------------------------------------------------- 
            bench_price_0 = self.strategy.signal.get_bench_price(helper.get_forward_trading_date(self.start_date, 1))
            bench_price_1 = self.strategy.signal.get_bench_price(self.end_date)
            bench_return = abs(round((bench_price_1 / bench_price_0 - 1) * 100, 2))
            asset_0 = list(asset_df.head(1)['total_asset'])[0]
            asset_1 = list(asset_df.tail(1)['total_asset'])[0]
            asset_return = round((asset_1 / asset_0 - 1) * 100, 2)
            if ((bench_return < 5 and asset_return <= 0)
                or (bench_return >= 5 and asset_return <= bench_return * 0.5)):
                continued = False

        return continued
    
    #------------------------------------------------------------------------------
    # 执行回测，运行策略
    def _run_strategy(self, action = 'A1'):
        # 输出结果包含初始化数据
        if action.startswith('A'):
            self.portfolios.append(self.strategy.get_portfolio())
        trading_dates = helper.get_trading_dates(self.start_date, self.end_date)
        # 策略初始化（运行前的准备工作）
        self.strategy.init(action = action, first_trading_date = True)
        for trading_date in trading_dates:
            print(dt.datetime.now().strftime('%H:%M:%S'), ':现在处理 ', trading_date, ' 的数据...')
            # 策略运行......
            self.strategy.run(trading_date)
            # 保存每一日的回测结果
            self.portfolios.append(self.strategy.get_portfolio())

    #------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------------
# 遍历回测
class LoopBacktest: 
    """
    # LoopBacktest 实现了多个参数同时回测的功能，并输出回测结果。
    # 单个回测时调用 Backtest 完成
    """    
    #-------------------------------------------------------------------------------------------------
    def __init__(self, strategy_path, start_date, end_date, signal, portfolio, leverage, loopers):
        """
        # strategy_path
        # start_date: 回测开始日期（交易日）
        # end_date: 回测结束日期（交易日），且必须小于当前日期
        # signal：信号（Signal）
        # portfolio：组合（Portfolio）
        # leverage
        # loopers：遍历器列表，由此得到策略参数
        """
        self.strategy_path = strategy_path
        self.start_date = start_date
        self.end_date = end_date
        self.signal = signal
        self.portfolio = portfolio
        self.leverage = leverage
        self.loopers = loopers
        
        # 创建文件目录
        if not os.path.exists(self.strategy_path):
            os.makedirs(self.strategy_path)
            
    #------------------------------------------------------------------------------
    def get_argument_names(self):
        names = []
        for looper in self.loopers:
            names.append(looper.name)
        return names     
    
    #------------------------------------------------------------------------------
    def run(self):
        """
        运行遍历回测，并返回回测结果
        """
        arguments = self._generate_arguments()
        arguments.insert(0, 'start_date', int(helper.get_forward_trading_date(self.start_date, 1).replace('-','')))
        arguments.insert(1, 'end_date', int(self.end_date.replace('-','')))
        argument_names = self.get_argument_names()
        
        # 过滤已经完成回测的参数，保留未回测的参数
        loop_performance_file = self.strategy_path +'/bt_loop_performance.csv'
        unfinished = arguments
        if os.path.exists(loop_performance_file):
            finished = pd.read_csv(loop_performance_file, encoding = 'gb2312')
            if finished is not None and not finished.empty:
                merge = pd.merge(left = unfinished, right = finished, on = list(unfinished.columns), how = 'outer')
                unfinished = merge[merge['期末净值'].isnull()]
                unfinished = unfinished.loc[:,argument_names] 
        
        # 处理未完成回测的参数
        for index in unfinished.index:
            strategy_arguments = {}
            for column in argument_names:
                strategy_arguments[column] = unfinished.loc[index,column]
            bt = Backtest(self.strategy_path, self.start_date, self.end_date, self.signal, self.portfolio, 
                          self.leverage, **strategy_arguments)
            ps = bt.run_for_loop()
            
            if os.path.exists(loop_performance_file):
                loop_performance = pd.read_csv(loop_performance_file, encoding = 'gb2312')
                loop_performance = loop_performance.set_index('item')
                loop_performance = pd.concat(objs = [loop_performance, ps])   
            else:
                loop_performance = ps
            loop_performance.to_csv(loop_performance_file, encoding='gb2312')
        
        # 返回本次回测结果
        loop_performance = pd.read_csv(loop_performance_file, encoding = 'gb2312')
        loop_performance = pd.merge(left = arguments, right = loop_performance, on = list(arguments.columns), how = 'inner')
        return loop_performance
        
    #------------------------------------------------------------------------------
    # 生成参数列表（DF）
    def _generate_arguments(self):
        names = []
        loopers = []
        for looper in self.loopers:
            names.append(looper.name)
            loopers.append(looper.get_values())
        data = []
        for d in itertools.product(*loopers):
            data.append(d)
        arguments = pd.DataFrame(data, columns = names)
        arguments = arguments.drop_duplicates()
        return arguments   
        
#-----------------------------------------------------------------------------------------------------
# 策略回测（动态参数）
class DynamicArgumentBacktest:
    """
    # 将总期间（start_date，end_date）根据 check_days 划分为多个子期间（sub_start_date，sub_end_date）
    # 对于每一个子期间，先根据 optimise_days_list 遍历回测得到较优参数
    # 然后将较优参数作为子期间的回测参数进行回测
    # 子期间回测后得到的结果作为下一个子期间的初始输入
    """
    #------------------------------------------------------------------------
    def __init__(self, strategy_path, start_date, end_date, signal, portfolio, leverage, optimise_days_list, check_days, loopers):
        """
        # strategy_path
        # start_date: 回测开始日期（交易日）
        # end_date: 回测结束日期（交易日），且必须小于当前日期
        # signal：信号（Signal）
        # portfolio：组合（Portfolio）
        # leverage
        # optimise_days_list
        # check_days
        # loopers
        """
        self.strategy_path = strategy_path
        self.start_date = start_date 
        self.end_date = end_date
        self.signal = signal
        self.portfolio = portfolio
        self.leverage = leverage
        self.optimise_days_list = optimise_days_list
        self.check_days = check_days    
        self.loopers = loopers        
        
        # 创建文件目录
        if not os.path.exists(self.strategy_path):
            os.makedirs(self.strategy_path)
        
        # 回测结果，用于输出
        self.portfolios = []      

    #------------------------------------------------------------------------
    # 普通回测
    def run_to_console(self):
        """
        将回测结果输出到 csv，并将绩效输出到 console
        """
        self._run_dynamic_backtest()
        asset_df, position_df, trading_df = helper.format_portfolio_data(self.portfolios)
        asset_df.to_csv(self.strategy_path + '/bt_asset.csv', encoding = 'gb2312', index = False)
        if not position_df.empty:
            position_df.to_csv(self.strategy_path + '/bt_position.csv', encoding = 'gb2312', index = False)
        if not trading_df.empty:
            trading_df.to_csv(self.strategy_path + '/bt_trading.csv', encoding = 'gb2312', index = False)
            formated_trading_df = helper.format_trading_for_performance(trading_df)          
            formated_trading_df.to_csv(self.strategy_path + '/bt_formated_trading.csv', encoding = 'gb2312', index = False)
        perf = ps.PerformanceStatistics(asset_df, formated_trading_df)
        perf.to_console()
        
    #------------------------------------------------------------------------
    # 特殊回测，用于多策略
    def run_for_multi_strategy(self):
        """
        将回测结果输出到 csv，并将回测结果返回
        """        
        self._run_dynamic_backtest()
        asset_df, position_df, trading_df = helper.format_portfolio_data(self.portfolios)
        asset_df.to_csv(self.strategy_path + '/bt_asset.csv', encoding = 'gb2312', index = False)
        if not position_df.empty:
            position_df.to_csv(self.strategy_path + '/bt_position.csv', encoding = 'gb2312', index = False)
        if not trading_df.empty:
            trading_df.to_csv(self.strategy_path + '/bt_trading.csv', encoding = 'gb2312', index = False)
            formated_trading_df = helper.format_trading_for_performance(trading_df)          
            formated_trading_df.to_csv(self.strategy_path + '/bt_formated_trading.csv', encoding = 'gb2312', index = False)
        
        return asset_df, position_df, trading_df, formated_trading_df
    
    #------------------------------------------------------------------------
    # 特殊回测，用于循环
    def run_for_loop(self):
        optimise_days = ','.join([str(days) for days in self.optimise_days_list]) + ','
        finished = None
        if os.path.exists(self.strategy_path +'/bt_dynamic_performance.csv'):
            finished = pd.read_csv(self.strategy_path +'/bt_dynamic_performance.csv', encoding = 'gb2312')
        if finished is not None and not finished.empty:  
            finished = finished[(finished['start_date'] == int(helper.get_forward_trading_date(self.start_date, 1).replace('-','')))
                               &(finished['end_date'] == int(self.end_date.replace('-','')))
                               &(finished['优化频率'] == optimise_days)
                               &(finished['检查频率'] == self.check_days)] 
        # 已经完成，直接跳过
        if finished is not None and not finished.empty:
            return
        
        self._run_dynamic_backtest()
        asset_df, _, trading_df = helper.format_portfolio_data(self.portfolios)
        if not trading_df.empty:
            trading_df = helper.format_trading_for_performance(trading_df)         
        perf = ps.PerformanceStatistics(asset_df, trading_df)
        perf_df = perf.to_df()
        perf_df = perf_df.set_index('item').T 
        perf_df.index.name = 'item'
        perf_df.insert(0, 'start_date', int(helper.get_forward_trading_date(self.start_date, 1).replace('-','')))
        perf_df.insert(1, 'end_date', int(self.end_date.replace('-','')))
        perf_df.insert(2, '优化频率', optimise_days)
        perf_df.insert(3, '检查频率', self.check_days)
        perf_df['score'] = perf.get_performance_score()
        perf_df['时间'] = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        if os.path.exists(self.strategy_path +'/bt_dynamic_performance.csv'):
            dynamic_performance = pd.read_csv(self.strategy_path +'/bt_dynamic_performance.csv', encoding = 'gb2312')
            dynamic_performance = dynamic_performance.set_index('item')
            dynamic_performance = pd.concat(objs = [dynamic_performance, perf_df])
        else:
            dynamic_performance = perf_df
        dynamic_performance.to_csv(self.strategy_path +'/bt_dynamic_performance.csv', encoding='gb2312')
                
    #------------------------------------------------------------------------------
    def _run_dynamic_backtest(self):
        sub_start_date = self.start_date # 子期间回测开始日期
        sub_portfolio = self.portfolio # 子期间回测初始组合
        sub_strategy_arguments = None # 子期间回测使用的参数
        sub_continued = False # 子期间回测参数是否继续使用
        sub_strategy_arguments_list = [] # 子期间回测使用的策略参数列表
        sub_action = 'A1'
        while sub_start_date <= self.end_date:
            # 子期间结束日期
            sub_end_date = helper.get_backward_trading_date(sub_start_date, self.check_days)
            
            # 第一次子期间回测
            if sub_portfolio.trading_date < self.start_date:
                sub_strategy_arguments, sub_strategy_score = self._get_best_strategy(
                    helper.get_forward_trading_date(sub_start_date, 1))
                # 参数寻优后，没有得到合适的参数，则下 1 个交易日后再寻优
                if sub_strategy_score < 60:
                    sub_end_date = sub_start_date
                    sub_action = 'A2'
            else:        
                # 上一次回测绩效较好，继续使用该参数
                if sub_continued:
                    sub_action = 'B1'
                # 上一次回测绩效较差好，重新优化参数
                else:
                    sub_strategy_arguments, sub_strategy_score = self._get_best_strategy(
                        helper.get_forward_trading_date(sub_start_date, 1))
                    # 参数寻优后，没有得到合适的参数，则下 1 个交易日后再寻优
                    if sub_strategy_score < 60:
                        sub_end_date = sub_start_date
                        sub_action = 'B4'
                    else:
                        sub_action = 'B3'
                        
            # 子期间结束日期不能大于总期间结束日期
            if sub_end_date > self.end_date:
                sub_end_date = self.end_date             
            bt = Backtest(self.strategy_path, sub_start_date, sub_end_date, self.signal, sub_portfolio, 
                          self.leverage, **sub_strategy_arguments)                
            sub_continued = bt.run_for_dynamic(sub_action)
            # 保存回测结果
            ssa = copy.deepcopy(sub_strategy_arguments)
            ssa['strategy_name'] = self.strategy_path.split('/')[-1]
            ssa['start_date'] = sub_start_date
            ssa['end_date'] = sub_end_date
            ssa['action'] = sub_action
            ssa['优化频率'] = ','.join([str(days) for days in self.optimise_days_list])
            ssa['评估频率'] = self.check_days 
            sub_strategy_arguments_list.append(ssa)
            [self.portfolios.append(portfolio) for portfolio in bt.portfolios]           
            # 下一个子期间
            sub_start_date = helper.get_backward_trading_date(sub_end_date, 1)
            sub_portfolio = copy.deepcopy(bt.portfolios[-1]) # 最后一个组合作为下一个子期间的开始组合
        
        # 输出期间回测使用的策略及参数
        df = helper.format_strategy_argument(sub_strategy_arguments_list)
        df.to_csv(self.strategy_path +'/bt_strategy_argument.csv', encoding = 'gb2312', index = False) 
        
    #------------------------------------------------------------------------
    # 获取最优策略参数
    def _get_best_strategy(self, end_date):
        """
        获取截止日期 end_date 时，策略的最优参数（开始日期可能不同）
        开始日期由 end_date - self.optimise_days_list 确定
        """
        strategy_arguments, strategy_score = helper.get_best_strategy_arguments(self.strategy_path, self.signal,
                        end_date, self.optimise_days_list, self.leverage, self.loopers)
        
        return strategy_arguments, strategy_score
    
#-----------------------------------------------------------------------------------------------------
# 策略回测（动态策略）
class DynamicStrategyBacktest:
    """
    # 一个策略包含多个子策略，子策略间动态切换。切换逻辑如下：
    #（1）从多个子策略中选择子策略
    #（2）如果有合适的子策略，则运行该策略。运行结束后，判断运行绩效
    #（3）如果没有合适的子策略，则等待 1 个交易日，然后重新执行第（1）步
    #（4）如果绩效较好，则继续运行该策略，并且参数不变
    #（5）如果绩效较差，则重新执行第（1）步
    """
    #------------------------------------------------------------------------
    def __init__(self, strategy_path, start_date, end_date, portfolio, strategy_configs):
        """
        # strategy_path：包含多个子策略
        # start_date: 回测开始日期（交易日）
        # end_date: 回测结束日期（交易日），且必须小于当前日期
        # portfolio
        # strategy_config：子策略配置信息
        """
        self.strategy_path = strategy_path
        self.start_date = start_date 
        self.end_date = end_date
        self.portfolio = portfolio
        self.strategy_configs = strategy_configs
        
        self.sub_strategy_names = self.strategy_path.split('/')[-1].split('^')
        # 创建文件目录
        if not os.path.exists(self.strategy_path):
            os.makedirs(self.strategy_path)
        
        # 回测结果，用于输出
        self.portfolios = []
        
        # 这些字典是为了方便获取子策略对应信息
        self.signal_dict = {} # 策略信号
        self.leverage_dict = {} # 杠杆
        self.loopers_dict = {} # 策略遍历器
        self.optimise_days_dict = {} # 优化频率
        self.check_days_dict = {} # 检查频率
        self.sub_strategy_path_dict = {} # 子策略文件存放路径
        self._parse_config()

    #------------------------------------------------------------------------
    # 普通回测
    def run_to_console(self):
        """
        # 将回测结果输出到 csv，并将绩效输出到 console
        """
        self._run_dynamic_backtest()
        asset_df, position_df, trading_df = helper.format_portfolio_data(self.portfolios)
        asset_df.to_csv(self.strategy_path + '/bt_asset.csv', encoding = 'gb2312', index = False)
        if not position_df.empty:
            position_df.to_csv(self.strategy_path + '/bt_position.csv', encoding = 'gb2312', index = False)
        if not trading_df.empty:
            trading_df.to_csv(self.strategy_path + '/bt_trading.csv', encoding = 'gb2312', index = False)
            formated_trading_df = helper.format_trading_for_performance(trading_df)          
            formated_trading_df.to_csv(self.strategy_path + '/bt_formated_trading.csv', encoding = 'gb2312', index = False)
        perf = ps.PerformanceStatistics(asset_df, formated_trading_df)
        perf.to_console()
        
    #------------------------------------------------------------------------
    # 多策略回测
    def run_for_multi_strategy(self):
        """
        # 将回测结果输出到 csv，并将结果返回
        """
        self._run_dynamic_backtest()
        asset_df, position_df, trading_df = helper.format_portfolio_data(self.portfolios)
        asset_df.to_csv(self.strategy_path + '/bt_asset.csv', encoding = 'gb2312', index = False)
        if not position_df.empty:
            position_df.to_csv(self.strategy_path + '/bt_position.csv', encoding = 'gb2312', index = False)
        if not trading_df.empty:
            trading_df.to_csv(self.strategy_path + '/bt_trading.csv', encoding = 'gb2312', index = False)
            formated_trading_df = helper.format_trading_for_performance(trading_df)          
            formated_trading_df.to_csv(self.strategy_path + '/bt_formated_trading.csv', encoding = 'gb2312', index = False)
        
        return asset_df, position_df, trading_df, formated_trading_df
            
    #------------------------------------------------------------------------------
    def _run_dynamic_backtest(self): 
        # sub 开头均表示子策略相关变量
        sub_start_date = self.start_date
        sub_end_date = sub_start_date
        sub_portfolio = self.portfolio
        sub_continued = False
        sub_strategy_name = None
        sub_strategy_arguments = None
        sub_strategy_arguments_list = []
        sub_action = 'A1'
        while sub_start_date <= self.end_date:
            # 第一次回测，找出最优的策略和参数
            if sub_portfolio.trading_date < self.start_date:
                sub_strategy_name, sub_strategy_arguments, sub_strategy_score = self._get_best_strategy(
                    helper.get_forward_trading_date(sub_start_date, 1))
                # 参数寻优后，没有得到合适的策略和参数，则下 1 个交易日后再寻优
                if sub_strategy_score < 60:
                    sub_end_date = helper.get_backward_trading_date(sub_start_date, 1) 
                    sub_action = 'A2'
                else:
                    sub_end_date = helper.get_backward_trading_date(sub_start_date, self.check_days_dict[sub_strategy_name]) 
            else:
                # 上一次表现较好，继续使用该策略和参数
                if sub_continued:
                    sub_end_date = helper.get_backward_trading_date(sub_start_date, self.check_days_dict[sub_strategy_name])
                    sub_action = 'B1'                
                # 上一次表现较差
                else:
                    # 重新找出最优的策略和参数
                    sub_strategy_name, sub_strategy_arguments, sub_strategy_score = self._get_best_strategy(
                        helper.get_forward_trading_date(sub_start_date, 1))
                    # 参数寻优后，没有得到合适的策略和参数，则下 1 个交易日后再寻优
                    if sub_strategy_score < 60:
                        sub_end_date = helper.get_backward_trading_date(sub_start_date, 1) 
                        sub_action = 'B4'
                    else:
                        sub_end_date = helper.get_backward_trading_date(sub_start_date, self.check_days_dict[sub_strategy_name])
                        sub_action = 'B3'
                    
            # 子期间结束日期不能大于总期间结束日期
            if sub_end_date > self.end_date:
                sub_end_date = self.end_date                    
            bt = Backtest(self.sub_strategy_path_dict[sub_strategy_name], sub_start_date, sub_end_date, 
                          self.signal_dict[sub_strategy_name], sub_portfolio, self.leverage_dict[sub_strategy_name],
                          **sub_strategy_arguments)            
            sub_continued = bt.run_for_dynamic(sub_action)
            # 保存回测结果
            ssa = copy.deepcopy(sub_strategy_arguments)
            ssa['start_date'] = sub_start_date
            ssa['end_date'] = sub_end_date
            ssa['strategy_name'] = sub_strategy_name
            ssa['action'] = sub_action
            sub_strategy_arguments_list.append(ssa)
            [self.portfolios.append(portfolio) for portfolio in bt.portfolios]  
            # 下一个回测期间
            sub_start_date = helper.get_backward_trading_date(sub_end_date, 1)
            sub_portfolio = copy.deepcopy(bt.portfolios[-1])
        
        # 输出期间回测使用的策略及参数
        df = helper.format_strategy_argument(sub_strategy_arguments_list)
        df.to_csv(self.strategy_path +'/bt_strategy_argument.csv', encoding = 'gb2312', index = False)        

    #------------------------------------------------------------------------
    # 获取最优策略和参数
    def _get_best_strategy(self, end_date):
        # end_date：回测截止日期
        best_score = 0
        best_strategy_name = None
        best_strategy_arguments = None
        sub_strategy_names = self.sub_strategy_names
        for sub_strategy_name in sub_strategy_names:
            strategy_path = self.sub_strategy_path_dict[sub_strategy_name]
            signal = self.signal_dict[sub_strategy_name]
            optimise_days_list = self.optimise_days_dict[sub_strategy_name]
            leverage = self.leverage_dict[sub_strategy_name]
            loopers = self.loopers_dict[sub_strategy_name]
            strategy_arguments, strategy_score = helper.get_best_strategy_arguments(strategy_path, signal, end_date, 
                                                                            optimise_days_list, leverage, loopers)
            if strategy_score >= best_score:
                best_score = strategy_score
                best_strategy_name = sub_strategy_name
                best_strategy_arguments = strategy_arguments
        return best_strategy_name, best_strategy_arguments, best_score
    
    #------------------------------------------------------------------------
    def _parse_config(self):
        for sub_strategy_name in self.sub_strategy_names:
            index = self.strategy_configs[self.strategy_configs['strategy_name'] == sub_strategy_name].index[0]
            config = self.strategy_configs.loc[index]
            
            self.signal_dict[sub_strategy_name] = sg.Signal(config['future_name'], config['gap'], self.start_date, self.end_date)
            self.leverage_dict[sub_strategy_name] = float(config['leverage'])
            
            loopers = []
            for argument in config['arguments'].split('&'):
                looper = Looper(name = argument.split(':')[0], items = eval(argument.split(':')[1]))
                loopers.append(looper)
            self.loopers_dict[sub_strategy_name] = loopers
            self.optimise_days_dict[sub_strategy_name] = eval(config['optimise_days_list'])
            self.check_days_dict[sub_strategy_name] = int(config['check_days'])          
    
            self.sub_strategy_path_dict[sub_strategy_name] = self.strategy_path +'/'+ sub_strategy_name
            if not os.path.exists(self.sub_strategy_path_dict[sub_strategy_name]):
                os.makedirs(self.sub_strategy_path_dict[sub_strategy_name])            
       
#-----------------------------------------------------------------------------------------------------
# 遍历器，用于遍历参数
class Looper:
    def __init__(self, name, items):
        """
        # name：遍历器名，用来确定具体的回测参数
        # items：item列表。item格式为[start,end,step]
        #                 (1) step为0，表示遍历器为枚举值；
        #                 (2) step为具体的数值（如2），表示遍历器为指定步长的序列值
        """
        self.name = name
        self.items = items
        
    #------------------------------------------------------------
    # 得到遍历器值列表
    def get_values(self):
        values = []
        for item in self.items:
            start = item[0]
            end = item[1]
            step = item[2]
            if step == 0: # 枚举
                values.append(start)
                values.append(end)
            elif step > 0: # 递增
                value = start
                while value < end:
                    values.append(value)
                    value = value + step
                values.append(end)
            else: # 递减
                value = start
                while value > end:
                    values.append(value)
                    value = value + step
                values.append(end)
        # 去除重复值        
        values = list(set(values))    
        return values

#-----------------------------------------------------------------------------------------------------