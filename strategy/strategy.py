# -*- coding: utf-8 -*-
import datetime as dt
import copy 

from common import helper
#-----------------------------------------------------------------------------------------
# 策略基础类
class Strategy:
    """
    Strategy，策略基础类，其他策略都是基于他实现的。
    为了降低Strategy的复杂性，将交易细节放在Portfolio中实现，Strategy只负责策略逻辑（交易逻辑）处理。
    """    
    #------------------------------------------------------------------------
    # 初始化
    def __init__(self, portfolio, signal, leverage, mode, **strategy_arguments):
        """
        # portfolio：策略运行的结果
        # signal：策略运作信号（Signal）
        # leverage: 杠杠倍数。0表示不加杠杠，1表示加1倍杠杠
        # mode：值为：BT、PT。BT用于回测，PT用于模拟交易  
        # strategy_arguments：策略参数
        """
        self.portfolio = copy.deepcopy(portfolio)
        self.signal = copy.deepcopy(signal)   
        self.leverage = leverage
        self.mode = mode        
        self.future_code = None # 期货代码
        self.future_name = signal.future_name # 期货名称，如 M
        # 持仓期货最后平仓日期，不同期货的平仓日期不同。注意：该日期不是主力切换日期
        self.cover_date = None     
        self.strategy_arguments = strategy_arguments

        """
        # action：策略执行中的行为。
        #   A类: 表示回测结果包含初始化数据。
        #     A1：策略初始时没有持仓, 策略执行过程中 正常 进行开仓。
        #     A2：策略初始时没有持仓, 策略执行过程中 不   进行开仓。
        #   
        #   B类: 表示回测结果不包含初始化数据。
        #      B1：策略运行前 不平掉 现有仓位（如果有持仓），策略执行过程中 正常 进行开仓。
        #      B2：未使用
        #      B3: 策略运行前 先平掉 现有仓位（如果有持仓），策略执行过程中 正常 进行开仓。
        #      B4: 策略运行前 先平掉 现有仓位（如果有持仓），策略执行过程中 不   进行开仓。
        """
        """
        # 回测结果不包含初始化数据的原因：
        # （1）对于动态回测，第一次回测后不再需要包含初始化数据，因为前一次回测已经包含这个数据了。
        # 将前持仓不平仓的原因：
        # （1）同一个策略，由于前面参数表现较好，参数没有发生变化，因此也不必将前持仓平仓
        # 将前持仓平仓的原因：
        # （1）同一个策略，由于前面参数表现较差，更换参数后需要将前参数的持仓平仓
        # （2）不同策略，前一个策略表现较差，更换策略后需要将前策略的持仓平仓
        # 不再开仓的原因有：
        # （1）现阶段的策略或参数表现较差，持空仓
        """   
        self.action = 'A1'
        
        # 策略指标数据
        self.indicator = None
        
        # 生成信号数据
        self.signal.generate_data(strategy_arguments.get('minute'))
                
    #------------------------------------------------------------------------
    # 返回策略运行结果
    def get_portfolio(self):
        return copy.deepcopy(self.portfolio)
        
    #------------------------------------------------------------------------
    # 策略初始化
    def init(self, action, first_trading_date):
        """
        策略在回测时（mode = BT），该函数在回测开始前调用，每个回测调用一次。
        策略在模拟交易时（mode = PT），该函数在每天模拟交易前调用，每天调用一次。
        # action: 策略运行前的行为。
        # first_trading_date：策略的 trading_date 是否是第一个交易日。
        """
        self.action = action
        # 策略回测
        #（1）在策略运行首日（first_trading_date = True）
        #（1.1）强制平仓（action = B3/B4），则执行平仓动作
        #（1.2）其他，则初始化与持仓相关的变量，如果有持仓
        if self.mode == 'BT':
            if first_trading_date:
                if self.action in ['B3','B4']:
                    for position in self.portfolio.position_box.get_positions():
                        memo = 'Cover All Forced！'
                        self.to_cover(position, position.volume, memo)
                else:
                    for position in self.portfolio.position_box.get_positions():
                        self.future_code = position.code
                        self.cover_date = helper.get_cover_date(self.future_code)
                        break
        # 模拟交易
        #（1）在策略运行首日（first_trading_date = True）
        #（1.1）强制平仓（action = B3/B4），则执行平仓动作
        #（1.2）其他，则初始化与持仓相关的变量，如果有持仓
        #（2）在策略运行其他日（first_trading_date = False）
        #（2.1）则初始化与持仓相关的变量，如果有持仓
        elif self.mode == 'PT':
            if first_trading_date:
                if self.action in ['B3','B4']:
                    for position in self.portfolio.position_box.get_positions():
                        memo = 'Cover All Forced！'
                        self.cover(position, position.volume, memo)
                else:
                    for position in self.portfolio.position_box.get_positions():
                        self.future_code = position.code
                        self.cover_date = helper.get_cover_date(self.future_code)
                        break  
            else:
                for position in self.portfolio.position_box.get_positions():
                    self.future_code = position.code
                    self.cover_date = helper.get_cover_date(self.future_code)
                    break 
                
    #------------------------------------------------------------------------
    # 日运行逻辑
    def run(self, trading_date):
        """
        """
        #------------------------------------    
        # 盘前：组合准备.....
        self.portfolio.prepare(trading_date)
        #------------------------------------
        # 盘中：策略运行......
        if self.action not in ['A2','B4']:
            # 日策略
            if self.strategy_arguments.get('minute') is None:
                self.run_for_day()
            # Bar策略
            else:
                self.run_for_bar()
        #------------------------------------
        # 盘后：组合结算
        self.portfolio.settle()

    #------------------------------------------------------------------------ 
    # day策略
    def run_for_day(self):
        ##debug
        #if self.portfolio.trading_date == '2017-04-06':
            #print('')
        
        # 有持仓，判断是否可以平仓。如果平仓条件成立，则平仓...
        for position in self.portfolio.position_box.get_positions():
            self.cover_logic(position)
        
        # 无持仓（包括平仓后），判断是否可以开仓。如果开仓条件成立，则开仓...
        if not self.portfolio.position_box.has_position():             
            self.open_logic()
            
        # 特殊情况：交易日为平仓日，则移仓...
        # 注意：
        # （1）在平仓日，如果先平仓，则不需移仓。
        # （2）如果发生开仓，主力品种的到期日发生变更，也不需移仓。
        # （3）因此，移仓动作是在有持仓且不平仓、无开仓的条件下才会发生。
        if self.portfolio.trading_date == self.cover_date:
            self.move_logic()            

    #------------------------------------------------------------------------ 
    # Bar策略
    def run_for_bar(self):
        ## debug
        #if self.portfolio.trading_date == '2018-10-12':
            #print('')        
        data = self.signal.signal_data[self.signal.signal_data['trading_date'] == self.portfolio.trading_date]
        for i in data.index:
            print(dt.datetime.now().strftime('%H:%M:%S'), ':现在处理 ', data.loc[i,'end_datetime'], ' 的数据...')
            bar = data.loc[i]
            ## debug
            #if bar.name == '2018-10-12 10:00:00':
                #print('')
                
            # 平仓部分.......
            for position in self.portfolio.position_box.get_positions():
                self.cover_logic(position, bar)
                
            # 开仓部分......
            if not self.portfolio.position_box.has_position(): 
                self.open_logic(bar)
        
            # 特殊情况：倒数第 2 根bar，交易日为平仓日，判断是否移仓...
            # 注意：
            # （1）在强制平仓日，如果先平仓，则不需移仓。
            # （2）如果发生开仓，主力品种的到期日发生变更，也不需移仓。
            # （3）因此，移仓动作是在有持仓且不平仓、无开仓的条件下才会发生。
            if self.portfolio.trading_date == self.cover_date and i == data.index[-2]:
                self.move_logic()        
    
    #-----------------------------------------------------------------------------------
    # 开仓
    def to_open(self, future_code, future_name, buy_sell, memo = '', bar = None):
        """
        buy_sell：买入开仓（BUY）、卖出开仓（SELL）
        """
        # 开仓金额
        amount = self.portfolio.asset.total_asset * (1 + self.leverage)
        if self.mode == 'BT':
            self.portfolio.open_for_bt(future_code, future_name, buy_sell, amount, memo, bar)
        elif self.mode == 'PT':
            self.portfolio.open_for_pt(future_code, future_name, buy_sell, amount, memo, bar)

    #-----------------------------------------------------------------------------------         
    # 平仓
    def to_cover(self, position, volume, memo = '', bar = None):
        if self.mode == 'BT':
            self.portfolio.cover_for_bt(position, volume, memo, bar)
        elif self.mode == 'PT':
            self.portfolio.cover_for_pt(position, volume, memo, bar)

    #----------------------------------------------------------------------------------- 
    # 移仓逻辑
    def move_logic(self, bar = None):    
        for position in self.portfolio.position_box.get_positions():
            # 先平仓
            memo = 'Move'
            self.to_cover(position, position.volume, memo)
            # 再开仓
            self.future_code = self.signal.get_main_code(self.portfolio.trading_date)
            self.cover_date = helper.get_cover_date(self.future_code)
            if position.long_short == 'LONG':
                self.to_open(self.future_code, self.future_name, 'BUY', memo)
            else:
                self.to_open(self.future_code, self.future_name, 'SELL', memo)

    #-----------------------------------------------------------------------------------
    # 开仓逻辑（具体子策略实现）
    def open_logic(self, bar = None):
        pass
    
    #----------------------------------------------------------------------------------- 
    # 平仓逻辑（具体子策略实现）
    def cover_logic(self, position, bar = None):       
        pass  
    
    #----------------------------------------------------------------------------------- 
#-----------------------------------------------------------------------------------------
