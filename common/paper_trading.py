# -*- coding: utf-8 -*-
import os
import datetime as dt
import pandas as pd
import importlib
import copy
import time

from common import portfolio as pf
from common import signal as sg
from common import performance_statistics as ps
from common import helper
from common import backtest
#from common.wind import w3 as wd

##########################################
# 模拟交易程序包
##########################################
# 抓取行情
class Quotation:
    #------------------------------------------------------------------------------
    def __init__(self, trading_date, codes, fields):
        self.trading_date = trading_date
        self.codes = codes
        self.fields = fields
        self.wd_data = []
        
    #------------------------------------------------------------------------------ 
    # 订阅行情并保存
    def run(self):
        pre_trading_date = helper.get_forward_trading_date(self.trading_date, 1)
        wsq_flag = False # 行情订阅标志
        # 分三个时间段抓取，减少中途中断的影响
        while True:
            current_date = time.strftime('%Y-%m-%d')
            current_time = time.strftime('%H:%M:%S')
            if ((current_date >= pre_trading_date and current_date < self.trading_date and current_time > '20:55:00' and current_time <= '24:00:00')
              or(current_date > pre_trading_date and current_date <= self.trading_date and current_time >= '00:00:00' and current_time < '02:35:00')
              or(current_date == self.trading_date and current_time > '08:55:00' and current_time < '11:35:00')
              or(current_date == self.trading_date and current_time > '12:55:00' and current_time < '15:05:00')
            ):
                if not wsq_flag:
                    wd.wsq(codes = self.codes, fields = self.fields, func = self._on_wd_data)
                    wsq_flag = True
                print(current_time + '：正在抓取行情......')
                time.sleep(60)
                received_data = copy.deepcopy(self.wd_data)
                self.wd_data = []
                self._analysize_and_save(received_data) # 一分钟保存一次         
            elif current_date == self.trading_date and current_time > '15:00:00':
                print('今日行情下载结束，退出。行情日期为：'+ self.trading_date) 
                break
            else:
                if wsq_flag:
                    wd.cancelRequest(0) # 取消订阅
                    wsq_flag = False
                print(current_time +'：未到行情下载时间，请等待...')
                time.sleep(60)  
        
    #------------------------------------------------------------------------------
    # 接听 Wind 行情数据（回调函数）
    def _on_wd_data(self, data):
        # data：订阅后返回的数据，供回调函数处理
        #print(data)
        self.wd_data.append(data)

    #------------------------------------------------------------------------------
    # 分析行情并保存
    def _analysize_and_save(self, received_data):
        quotation = self._analysize_wd_quotation(received_data)
        if quotation is not None:
            quotation_path = './file/quotation/'
            for code in set(quotation['code']):
                name = str.lower(helper.get_name_from_code(code))
                df = quotation[quotation['code'] == code]
                # 最终结果数据，只保留有效的信息
                final_file = quotation_path + self.trading_date +'_'+ name +'.csv'
                if os.path.exists(final_file):
                    final_df = pd.read_csv(final_file, encoding = 'gb2312')
                    df = pd.concat(objs = [final_df, df])
    
                final_quotaion = None
                valid_times = helper.get_trading_argument(str.upper(name), 'QUOTATION') 
                for valid_time in valid_times:
                    valid_quotation = df[(df['nature_time'] >= valid_time.split('~')[0])
                                        &(df['nature_time'] <= valid_time.split('~')[1])]
                    final_quotaion = pd.concat([valid_quotation,final_quotaion])
                final_quotaion = final_quotaion.drop_duplicates()
                final_quotaion = final_quotaion.sort_values(by = ['nature_date','nature_time','order'])
                final_quotaion.index = range(len(final_quotaion))
                final_quotaion['order'] = final_quotaion.index + 1
                final_quotaion.to_csv(final_file, encoding = 'gb2312', index = False)
        
    #------------------------------------------------------------------------------
    def _analysize_wd_quotation(self, received_data):
        quotation_data = []
        # 初始化数据结构
        code_dict = {}
        order_dict = {}
        for code in self.codes:
            field_dict = {}
            field_dict['code'] = code
            field_dict['nature_date'] = '' 
            field_dict['nature_time'] = '' 
            for field in self.fields:
                field_dict[field] = 0
            code_dict[code] = field_dict
            order_dict[code] = 0
        
        # 解析 Wind 推送的行情信息
        for data in received_data:
            if data.ErrorCode == 0: # 只解析正确的
                q_list = self._analysize_data(data)
                for q in q_list:
                    code = q.get('code')
                    quotation = code_dict[code]
                    for field in q.keys():
                        quotation[field] = q[field]
                    order_dict[code] = order_dict[code] + 1
                    quotation['order'] = order_dict[code]
                    quotation_data.append(copy.deepcopy(quotation))
                    
        quotation_df = None
        if len(quotation_data) > 0:
            quotation_df = pd.DataFrame(quotation_data)
            columns = copy.deepcopy(self.fields)
            columns.insert(0,'code')
            columns.insert(1,'nature_date')
            columns.insert(2,'nature_time')
            columns.insert(3,'order')
            quotation_df = quotation_df.loc[:,columns]        
        return quotation_df
    
    #------------------------------------------------------------------------------
    def _analysize_data(self, data):
        data_list = []
        for code_index, code in enumerate(data.Codes):
            field_dict = {}
            field_dict['code'] = code
            field_dict['nature_date'] = data.Times[0].strftime('%Y-%m-%d')
            field_dict['nature_time'] = data.Times[0].strftime('%H:%M:%S')
            for field_index, field in enumerate(data.Fields):
                field_dict[field] = data.Data[field_index][code_index]
            data_list.append(field_dict)
        return data_list
    
#-----------------------------------------------------------------------------------------------------
# 模拟交易
class PaperTrading:
    """
    # PaperTrading：负责进行模拟交易
    """
    def __init__(self, strategy_path, trading_date, strategy_configs):
        
        """
        # strategy_path
        # trading_date：模拟交易日期
        # strategy_configs
        """
        self.strategy_path = strategy_path
        self.trading_date = trading_date
        self.strategy_configs = strategy_configs
        
        self.sub_strategy_names = self.strategy_path.split('/')[-1].split('^')
        # 文件目录
        if not os.path.exists(self.strategy_path):
            os.makedirs(self.strategy_path)
        
        # 这些字典是为了方便获取子策略对应信息
        self.signal_dict = {} # 策略信号
        self.leverage_dict = {} # 杠杠
        self.loopers_dict = {} # 策略遍历器
        self.optimise_days_dict = {} # 优化频率
        self.check_days_dict = {} # 检查频率
        self.sub_strategy_path_dict = {} # 子策略文件存放路径
        self._parse_config() # 解析配置文件

        # 获取模拟交易日期（trading_date）当天的策略相关参数
        strategy_name, self.strategy_arguments, self.start_date, self.action = self._get_strategy()
        # 定义 class 对象
        class_name = ''.join([char.capitalize() for char in strategy_name.split('_')])
        self.Class = getattr(importlib.import_module('strategy.'+ strategy_name), class_name)
        
        self.signal = self.signal_dict[strategy_name]
        self.leverage = self.leverage_dict[strategy_name]

    #------------------------------------------------------------------------------
    def run(self):
        # 生成策略对象
        portfolio = self._get_portfolio_from_file() # 从昨天的资产和持仓文件得到组合
        strategy = self.Class(portfolio, self.signal, self.leverage, 'PT', **self.strategy_arguments)        
        
        # 执行模拟交易
        first_trading_date = False
        if self.trading_date == self.start_date:
            first_trading_date = True
        strategy.init(self.action, first_trading_date)
        strategy.run(self.trading_date)

        # 输出模拟交易结果
        portfolio = strategy.get_portfolio()
        if len(portfolio.tradings) == 0:
            print('策略 '+ self.strategy_path +' 在 '+ self.trading_date + ' 日没有交易！')
        else:
            print('策略 '+ self.strategy_path +' 在 '+ self.trading_date + ' 日有交易！')
        return self._output_portfolios([portfolio])  
    
    #------------------------------------------------------------------------------
    # 从昨天的资产文件和持仓文件得到今日的初始组合
    def _get_portfolio_from_file(self):
        pre_trading_date = helper.get_forward_trading_date(self.trading_date, 1)
        portfolio = pf.Portfolio(pre_trading_date, pf.Asset())
        # 读入T-1 日的资产
        asset_df = None
        asset_file = self.strategy_path +'/pt_asset.csv'
        if os.path.exists(asset_file):
            asset = pf.Asset(0)
            asset_df = pd.read_csv(asset_file, encoding = 'gb2312')
            df = asset_df[asset_df['trading_date'] == pre_trading_date]
            asset.init_asset = list(df['init_asset'])[0]
            asset.total_asset = list(df['total_asset'])[0]
            asset.nav = list(df['nav'])[0]
            portfolio.asset = asset
    
        # 读入T-1 日持仓数据
        position_file = self.strategy_path +'/pt_position.csv'
        if os.path.exists(position_file):
            position_box = pf.PositionBox()
            position_df = pd.read_csv(position_file, encoding = 'gb2312')
            position_df = position_df[position_df['trading_date'] == pre_trading_date]
            position_df = position_df[position_df['volume'] > 0]
            for i in position_df.index:
                row = position_df.loc[i]
                position = pf.Position(row['code'],row['name'],row['long_short'],row['price'],row['volume'])
                position_box.add_position(position, 0)
            portfolio.position_box = position_box
    
        return portfolio
        
    #------------------------------------------------------------------------------
    # 解析策略配置文件
    def _parse_config(self):
        for sub_strategy_name in self.sub_strategy_names:
            index = self.strategy_configs[self.strategy_configs['strategy_name'] == sub_strategy_name].index[0]
            config = self.strategy_configs.loc[index]
            
            self.signal_dict[sub_strategy_name] = sg.Signal(config['future_name'], config['gap'], self.trading_date)
            self.leverage_dict[sub_strategy_name] = float(config['leverage'])
            
            loopers = []
            for argument in config['arguments'].split('&'):
                looper = backtest.Looper(name = argument.split(':')[0], items = eval(argument.split(':')[1]))
                loopers.append(looper)
            self.loopers_dict[sub_strategy_name] = loopers

            self.optimise_days_dict[sub_strategy_name] = eval(config['optimise_days_list'])
            self.check_days_dict[sub_strategy_name] = int(config['check_days'])          
            
            # 有多个子策略，涉及策略切换，需要创建子策略目录
            if len(self.sub_strategy_names) > 1:
                self.sub_strategy_path_dict[sub_strategy_name] = self.strategy_path +'/'+ sub_strategy_name
            # 只有一个子策略，不涉及策略切换
            else:
                self.sub_strategy_path_dict[sub_strategy_name] = self.strategy_path
            
            # 如果目录不存在，则创建
            if not os.path.exists(self.sub_strategy_path_dict[sub_strategy_name]):
                os.makedirs(self.sub_strategy_path_dict[sub_strategy_name])                

    #------------------------------------------------------------------------------       
    # 获取策略、参数、策略开始日期，并保存
    def _get_strategy(self):
        strategy_argument_file = self.strategy_path +'/pt_strategy_argument.csv' 
        # 策略模拟第一天
        if not os.path.exists(strategy_argument_file):
            start_date = self.trading_date
            strategy_name, strategy_arguments, strategy_score = self._get_best_strategy(
                helper.get_forward_trading_date(start_date, 1))
            # 如果当前的回测绩效较差，则等待下 1 个交易日后再进行
            if strategy_score < 60:
                end_date = helper.get_backward_trading_date(start_date, 1)
                action = 'B4'
            else:
                end_date = helper.get_backward_trading_date(start_date, self.check_days_dict[strategy_name])
                action = 'B3'
            # 保存参数
            strategy_arguments_list = []
            sa = copy.deepcopy(strategy_arguments)
            sa['start_date'] = start_date
            sa['end_date'] = end_date
            sa['strategy_name'] = strategy_name
            sa['action'] = action
            strategy_arguments_list.append(sa)
            df = helper.format_strategy_argument(strategy_arguments_list)          
            df.to_csv(self.strategy_path +'/pt_strategy_argument.csv', encoding = 'gb2312', index = False)
        else:
            argument_df = pd.read_csv(strategy_argument_file, encoding = 'gb2312')
            max_end_date = argument_df['end_date'].max()
            index = argument_df[argument_df['end_date'] == max_end_date].index[0]
            # 当前交易时段是否结束。如果未结束，继续使用现有策略和参数；如果结束，则重新获取新的策略和参数
            # 当前交易时段未结束
            if self.trading_date <= max_end_date:
                strategy_name = argument_df.loc[index, 'strategy_name']
                strategy_arguments = {}
                argument = argument_df.loc[index, 'argument']
                for arg in argument.split('&'):
                    strategy_arguments[arg.split(':')[0]] = eval(arg.split(':')[1])
                start_date = argument_df.loc[index, 'start_date']
                action = argument_df.loc[index, 'action']
            # 当前交易时段结束
            else:
                start_date = self.trading_date
                strategy_name, strategy_arguments, strategy_score = self._get_best_strategy(helper.get_forward_date(start_date, 1))
                # 如果当前的回测绩效较差，则等待下 1 个交易日后再进行
                if strategy_score < 60:
                    end_date = helper.get_backward_trading_date(start_date, 1)
                    action = 'B4'
                else:
                    end_date = helper.get_backward_trading_date(start_date, self.check_days_dict[strategy_name])
                    pre_strategy_name = argument_df.loc[index, 'strategy_name']
                    pre_argument = argument_df.loc[index, 'argument']
                    # 合并当前参数
                    argument_value = None
                    for name, value in strategy_arguments.items():
                        if argument_value is None:
                            argument_value = str(name) +':'+ str(strategy_arguments[name])
                        else:
                            argument_value = argument_value +'&'+ str(name) +':'+ str(strategy_arguments[name])
                    
                    if pre_strategy_name == strategy_name and pre_argument == argument_value:
                        action = 'B1'
                    else:
                        action = 'B3'
                
                # 保存参数
                strategy_arguments_list = []
                sa = copy.deepcopy(strategy_arguments)
                sa['start_date'] = start_date
                sa['end_date'] = end_date
                sa['strategy_name'] = strategy_name
                sa['action'] = action
                strategy_arguments_list.append(sa)    
                
                # 输出使用过的策略及参数
                df = helper.format_strategy_argument(strategy_arguments_list)
                df = pd.concat(objs = [argument_df, df])
                df.to_csv(self.strategy_path +'/pt_strategy_argument.csv', encoding = 'gb2312', index = False)
        return strategy_name, strategy_arguments, start_date, action
    
    #------------------------------------------------------------------------------
    # 获取最优策略和参数
    def _get_best_strategy(self, end_date):
        # end_date：回测截止日期
        best_score = -1
        best_strategy_name = None
        best_strategy_arguments = None
        for sub_strategy_name in self.sub_strategy_names:
            strategy_path = self.sub_strategy_path_dict[sub_strategy_name]
            signal = self.signal_dict[sub_strategy_name]
            leverage = self.leverage_dict[sub_strategy_name]
            optimise_days_list = self.optimise_days_dict[sub_strategy_name]
            loopers = self.loopers_dict[sub_strategy_name]
            strategy_arguments, strategy_score = helper.get_best_strategy_arguments(strategy_path, signal, end_date, 
                                                                                   optimise_days_list, leverage, loopers)
            if strategy_score > best_score:
                best_score = strategy_score
                best_strategy_name = sub_strategy_name
                best_strategy_arguments = strategy_arguments
        return best_strategy_name, best_strategy_arguments, best_score

    #------------------------------------------------------------------------------
    # 输出组合数据
    def _output_portfolios(self, portfolios):
        asset_df, position_df, trading_df = helper.format_portfolio_data(portfolios)
        min_trading_date = asset_df['trading_date'].min()
        # 保存资产
        asset_file = self.strategy_path +'/pt_asset.csv'
        if os.path.exists(asset_file):
            asset = pd.read_csv(asset_file, encoding = 'gb2312')
            asset = asset[asset['trading_date'] < min_trading_date] # 前一日数据的未估值，需要排除
            asset_df = pd.concat(objs = [asset_df, asset])
        asset_df = asset_df.sort_values(by = ['trading_date'])
        asset_df.to_csv(asset_file, encoding = 'gb2312', index = False)
        # 保存持仓
        position_file = self.strategy_path +'/pt_position.csv'
        if os.path.exists(position_file):
            position = pd.read_csv(position_file, encoding = 'gb2312')
            position = position[position['trading_date'] < min_trading_date] # 前一日数据的未估值，需要排除
            position_df = pd.concat(objs = [position_df, position])
        if not position_df.empty:
            position_df = position_df.sort_values(by = ['trading_date', 'code'])
            position_df.to_csv(position_file, encoding = 'gb2312', index = False)
        # 保存交易
        trading_file = self.strategy_path +'/pt_trading.csv' 
        if os.path.exists(trading_file):
            trading = pd.read_csv(trading_file, encoding = 'gb2312')
            trading = trading[trading['trading_date'] < min_trading_date]
            trading_df = pd.concat(objs = [trading_df, trading])
            trading_df = trading_df.sort_values(by = ['trading_date','finished_date','finished_time'])
        if not trading_df.empty:
            trading_df.to_csv(trading_file, encoding = 'gb2312', index = False)
            formated_trading_df = helper.format_trading_for_performance(trading_df)      
            formated_trading_df.to_csv(self.strategy_path +'/pt_formated_trading.csv', encoding = 'gb2312', index = False)
        
        return asset_df, position_df, trading_df
             
#-----------------------------------------------------------------------------------------------------