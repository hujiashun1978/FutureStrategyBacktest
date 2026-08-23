# -*- coding: utf-8 -*-
import os
import pandas as pd
import copy
import datetime as dt

from common import database as db
from common import helper

#-----------------------------------------------------------------------------------------------
# 组合类
class Portfolio:
    """
    Portfolio：组合，记录策略运行后的资产、交易和持仓状况，每个交易日都有一个对应的组合。
    在使用时，根据前一日组合的状况运行策略得到当日组合，如此循环。
    组合包含三个对象：Asset（资产）、PositionBox（持仓盒子--多笔持仓）、tradings（交易列表）
    
    为了降低Strategy的复杂性，将交易细节放在Portfolio中实现，Strategy只负责策略逻辑（交易逻辑）处理。
    """
    #-----------------------------------------------------------------------------------------------
    # 初始化
    def __init__(self, trading_date, asset, position_box = None):
        """
        # trading_date：组合交易日，必须为交易日
        # asset：组合资产
        # position_box：组合持仓
        """
        self.pre_trading_date = helper.get_forward_trading_date(trading_date, 1)
        self.trading_date = trading_date # 交易日期
        self.asset = copy.deepcopy(asset) # 避免修改输入变量
        if position_box is None or not position_box.has_position():
            self.position_box = PositionBox()
        else:
            self.position_box = copy.deepcopy(position_box) # 避免修改输变量
        self.tradings = [] # 交易
        
    #-----------------------------------------------------------------------------------------------    
    # 盘前准备：进行交易日切换   
    def prepare(self, trading_date):
        self.pre_trading_date = self.trading_date
        self.trading_date = trading_date  
        self.asset.prepare()
        self.position_box.prepare()
        self.tradings = []
        
    #----------------------------------------------------------------------------------------------- 
    # 盘后结算：使用收盘价结算
    def settle(self):
        sql = '''
        select code, close_price, settle_price
        from future_daily_quotation
        where trading_date = '%s'
        '''%(self.trading_date)
        data = db.query(sql)
        data.index = data['code']
        price = data['close_price'] # 用收盘价估值，简单方便
        self.position_box.settle(price)
        self.asset.settle(self.position_box.get_profit())
        
    #-----------------------------------------------------------------------------------------------
    # 开仓（用于回测）
    def open_for_bt(self, code, name, buy_sell, amount, memo = '', bar = None):
        price, finished_date, finished_time = self._get_price_for_bt(code, bar)            
        self._open(code, name, buy_sell, price, amount, memo, finished_date, finished_time)
        
    #-----------------------------------------------------------------------------------------------           
    # 平仓（用于回测）            
    def cover_for_bt(self, position, volume, memo = '', bar = None):
        price, finished_date, finished_time = self._get_price_for_bt(position.code, bar)  
        self._cover(position, price, volume, memo, finished_date, finished_time)
        
    #----------------------------------------------------------------------------------------------- 
    # 开仓（用于模拟交易）
    def open_for_pt(self, code, name, buy_sell, amount, memo = '', bar = None):
        quotation_df, quotation_order = self._get_price_for_pt(code, bar)

        while amount > 0:
            # 取最新tick行情
            quotation_order = quotation_df[quotation_df['order'] > quotation_order]['order'].min()            
            quotation = quotation_df.loc[quotation_df[quotation_df['order'] == quotation_order].index[0]]

            # 交易时间
            finished_date = quotation['nature_date'] # 交易完成日期    
            finished_time = quotation['nature_time'] # 交易完成时间         
            # 交易价格
            if buy_sell == 'BUY':
                quotation_price = quotation['RT_ASK1']
                quotation_volume = quotation['RT_ASIZE1']
            elif buy_sell == 'SELL':
                quotation_price = quotation['RT_BID1']
                quotation_volume = quotation['RT_BSIZE1'] 
            
            quotation_amount = quotation_volume * quotation_price * helper.get_trading_argument(name, 'MULTIPLIER')    
            if amount > quotation_amount / 3: # 为了更为真实，假定只能成交 1/3
                real_amount = amount / 3
                amount = amount - real_amount
            else:
                real_amount = amount
                amount = 0
            self._open(code, name, buy_sell, quotation_price, real_amount, memo, finished_date, finished_time)
        
    #-----------------------------------------------------------------------------------------------         
    # 平仓（用于模拟交易）            
    def cover_for_pt(self, position, volume, memo = '', bar = None):
        quotation_df, quotation_order = self._get_price_for_pt(position.code, bar)
            
        while volume > 0:
            # 取最新tick行情
            quotation_order = quotation_df[quotation_df['order'] > quotation_order]['order'].min()            
            quotation = quotation_df.loc[quotation_df[quotation_df['order'] == quotation_order].index[0]]

            # 交易时间
            finished_date = quotation['nature_date'] # 交易完成日期    
            finished_time = quotation['nature_time'] # 交易完成时间         
            # 交易价格
            if position.long_short == 'LONG':
                quotation_price = quotation['RT_BID1']
                quotation_volume = quotation['RT_BSIZE1']
            elif position.long_short == 'SHORT':
                quotation_price = quotation['RT_ASK1']
                quotation_volume = quotation['RT_ASIZE1']
                
            if volume > quotation_volume / 3: # 为了更为真实，假定只能成交 1/3
                real_volume = round(quotation_volume / 3, 0)
                volume = volume - real_volume
            else:
                real_volume = volume
                volume = 0
            self._cover(position, quotation_price, real_volume, memo, finished_date, finished_time)

    #-----------------------------------------------------------------------------------------------
    # 执行开仓
    def _open(self, code, name, buy_sell, price, amount, memo, finished_date, finished_time):
        slippage = helper.get_trading_argument(name, 'SLIPPAGE')
        multiplier = helper.get_trading_argument(name, 'MULTIPLIER')
        fee_rate = helper.get_trading_argument(name, 'FEE_RATE')
        
        if buy_sell == 'BUY':
            price = price + slippage # 加上滑点
        elif buy_sell == 'SELL':
            price = price - slippage # 加上滑点
        volume = round(amount / price / multiplier, 0)         
        fee = round(volume * price * multiplier * fee_rate , 1)
        # 增加持仓
        long_short = 'LONG' if buy_sell == 'BUY' else 'SHORT'
        position = Position(code, name, long_short, price, volume)
        self.position_box.add_position(position, fee)
        # 增加交易
        trading = Trading(code, name, buy_sell, 'OPEN', price, volume, fee, memo, finished_date, finished_time)
        self.tradings.append(trading)
        
    #-----------------------------------------------------------------------------------------------
    # 执行平仓    
    def _cover(self, position, price, volume, memo, finished_date, finished_time):
        slippage = helper.get_trading_argument(position.name, 'SLIPPAGE')
        fee_rate = helper.get_trading_argument(position.name, 'FEE_RATE')
        
        if position.long_short == 'LONG':
            price = price - slippage # 加上滑点
        elif position.long_short == 'SHORT':
            price = price + slippage # 加上滑点 
        fee = round(price * volume * position.multiplier * fee_rate, 1)
        self.position_box.sub_position(position, price, volume, fee)
        # 增加交易
        buy_sell = 'BUY' if position.long_short == 'SHORT' else 'SELL'
        trading = Trading(position.code, position.name, buy_sell, 'COVER', price, volume, fee, 
                          memo, finished_date, finished_time)
        self.tradings.append(trading)

    #----------------------------------------------------------------------------------------------- 
    # 获取模拟交易时用的价格
    def _get_price_for_pt(self, code, bar = None):
        # bar：用于分钟策略，表示当前 bar
        file_name = './file/quotation/'+ self.trading_date +'_'+ code +'.csv'
        if os.path.exists(file_name):
            quotation_df = pd.read_csv(file_name, encoding = 'gb2312')
            # 排除异常数据
            quotation_df = quotation_df[quotation_df['RT_ASK1'] > 0]
            quotation_df = quotation_df[quotation_df['RT_ASIZE1'] > 0]
            quotation_df = quotation_df[quotation_df['RT_BID1'] > 0]
            quotation_df = quotation_df[quotation_df['RT_BSIZE1'] > 0]              
        else:
            raise Exception('行情文件不存在：'+ file_name)
                
        # 从最小序号开始读取 Tick 行情数据
        if bar is None:
            quotation_df = quotation_df[quotation_df['code'] == code]
            quotation_order = quotation_df['order'].min() -1
        else:
            quotation_df = quotation_df[quotation_df['code'] == code]
            quotation_df['datetime'] = quotation_df['nature_date'] +' '+ quotation_df['nature_time']
            quotation_df = quotation_df[quotation_df['datetime'] > bar.end_datetime]
            quotation_order = quotation_df['order'].min() -1
        return quotation_df, quotation_order
    
    #----------------------------------------------------------------------------------------------- 
    # 获取回测时用的价格
    def _get_price_for_bt(self, code, bar = None):
        if bar is None:
            price = helper.get_future_day_price(code, self.trading_date, 'open_price')
            finished_date = self.trading_date
            finished_time = ''            
        else:
            price = helper.get_future_bar_price(code, bar.end_datetime, 'open_price')
            finished_date = bar.next_end_datetime.split(' ')[0]
            finished_time = bar.next_end_datetime.split(' ')[1]
        return price, finished_date, finished_time
    
#-----------------------------------------------------------------------------------------------
# 组合的资产
class Asset:
    """
    Asset：组合的资产，包括初始资产、总资产、当日利润、单位净值等。后期可能增加现金资产、保证金等
    """
    #-----------------------------------------------------------------------------------------------
    def __init__(self, init_cash = 1e7):
        """
        # init_cash：初始资金，默认 1 千万
        """
        self.init_asset = init_cash # 初始资产
        self.total_asset = init_cash # 总资产
        self.nav = 1.0 # 单位净值
        self.profit = 0 # 利润
        
    #-----------------------------------------------------------------------------------------------
    # 盘前准备    
    def prepare(self): 
        self.profit = 0 # 利润重置
        
    #-----------------------------------------------------------------------------------------------
    # 盘后结算
    def settle(self, profit):
        self.profit = profit
        self.total_asset = self.total_asset + self.profit
        self.nav = round(self.total_asset / self.init_asset, 3)
        
    #-----------------------------------------------------------------------------------------------    
    def to_list(self):  
        return [self.init_asset, self.total_asset, self.nav, self.profit]     
        
#-----------------------------------------------------------------------------------------------
# 组合的持仓盒子
class PositionBox:
    """
    PositionBox：组合的持仓盒子，记录组合的所有持仓，包括当日平仓的持仓和新开仓的持仓，可以有多笔持仓记录
    """
    #----------------------------------------------------------------------------------------- 
    def __init__(self):
        self.position_dict = {} # 持仓记录（dict），key 为 position_id，value 为 Position 对象
        self.profit = 0 # 持仓利润
        
    #----------------------------------------------------------------------------------------- 
    # 盘前准备
    def prepare(self):
        # 开始交易前，先清除持仓为零的持仓
        position_dict = copy.deepcopy(self.position_dict)
        for position_id, position in position_dict.items():            
            if position.volume == 0:
                self.position_dict.pop(position_id)
        
        # 初始化
        self.profit = 0
        for position in self.get_positions():
            position.prepare()

    #-----------------------------------------------------------------------------------------   
    # 增加持仓
    def add_position(self, position, trading_fee):
        pos = self.position_dict.get(position.position_id)
        # 新持仓
        if pos is None:
            self.position_dict[position.position_id] = position
            position.add_fee(trading_fee)
        # 已有持仓，只增加持仓量
        else:
            pos.add_position(position.price, position.volume)
            pos.add_fee(trading_fee)
            
    #-----------------------------------------------------------------------------------------         
    # 减少持仓
    def sub_position(self, position, price, volume, trading_fee):
        pos = self.position_dict.get(position.position_id)
        if pos is None:
            raise Exception('持仓不存在')
        else:
            pos.sub_position(price, volume)
            pos.add_fee(trading_fee)

    #----------------------------------------------------------------------------------------- 
    # 是否有非 0 持仓
    def has_position(self):
        if len(self.get_positions()) == 0:
            return False
        else:
            return True
        
    #----------------------------------------------------------------------------------------- 
    # 返回估值后的持仓利润
    def get_profit(self):
        return round(self.profit, 3)
    
    #----------------------------------------------------------------------------------------- 
    # 返回非 0 持仓    
    def get_positions(self):
        positions = []
        for _, position in self.position_dict.items():
            if position.volume != 0:
                positions.append(position)
        
        return positions

    #----------------------------------------------------------------------------------------- 
    # 返回所有持仓（包括持仓量为 0 的持仓--当天已经平仓）    
    def get_all_positions(self):
        positions = []
        for _, position in self.position_dict.items():
            positions.append(position)
        
        return positions
    
    #-----------------------------------------------------------------------------------------
    # 对每一笔持仓进行结算
    def settle(self, price):
        # price: Series, index 为 code，value 为 code 的价格
        for position in self.get_all_positions():      
            position.settle(price[position.code])
            self.profit = self.profit + position.profit
    
    #-----------------------------------------------------------------------------------------
    def get_position(self, position_id):
        for _, position in self.position_dict.items():
            if position.position_id == position_id:
                return position
            
    #-----------------------------------------------------------------------------------------    
#-----------------------------------------------------------------------------------------------
# 持仓盒子里的持仓
class Position:
    """
    Position：持仓
    # 容纳单品种、单方向的持仓
    # 不同品种的持仓不同，同一品种、不同持仓方向的持仓也不同
    # 比如铜期货的多头和空头分别用两个持仓对象表示
    """        
    #----------------------------------------------------------------------------------------------- 
    def __init__(self, code, name, long_short, price, volume, memo = ''):
        self.position_id = code +'~'+ long_short
        self.code = code # 持仓代码
        self.name = name
        self.multiplier = helper.get_trading_argument(name, 'MULTIPLIER')
        self.long_short = long_short # 持仓方向，多头为 LONG、空头为 SHORT        
        self.pre_price = price # 前一价格
        self.price = price # 当前价格
        self.volume = volume # 持仓量（> 0）
        self.memo = memo # 持仓备注
        self.profit = 0 # 持仓利润

    #----------------------------------------------------------------------------------------------- 
    # 盘前准备
    def prepare(self):
        self.pre_price = self.price
        self.profit = 0
        self.memo = ''
    
    #-----------------------------------------------------------------------------------------------
    # 盘后结算
    def settle(self, settle_price): 
        self.price = settle_price # 更新结算价   
        # 更新利润
        if self.long_short == 'LONG':
            self.profit = self.profit + (self.price - self.pre_price) * self.volume * self.multiplier
        elif self.long_short == 'SHORT':
            self.profit = self.profit + (self.pre_price - self.price) * self.volume * self.multiplier  
            
    #-----------------------------------------------------------------------------------------------
    # 增加费用，用于计算净利润
    def add_fee(self, fee):
        self.profit = self.profit - fee
   
    #-----------------------------------------------------------------------------------------------
    # 加仓~~持仓价格不变，只调整利润和持仓
    def add_position(self, open_price, volume):
        if self.long_short == 'LONG':
            self.profit = self.profit + (self.pre_price - open_price) * volume * self.multiplier
        elif self.long_short == 'SHORT':
            self.profit = self.profit + (open_price - self.pre_price) * volume * self.multiplier

        self.volume = self.volume + volume
        
    #-----------------------------------------------------------------------------------------------
    # 减仓~~持仓价格不变，只调整利润和持仓
    def sub_position(self, cover_price, volume):
        if self.long_short == 'LONG':
            self.profit = self.profit + (cover_price - self.pre_price) * volume * self.multiplier
        elif self.long_short == 'SHORT':
            self.profit = self.profit + (self.pre_price - cover_price) * volume * self.multiplier

        self.volume = self.volume - volume    
        
    #-----------------------------------------------------------------------------------------------     
    def to_list(self):
        return [self.code, self.name, self.multiplier, self.long_short, self.pre_price, self.price, 
                self.volume, self.profit, self.memo]
    
#----------------------------------------------------------------------------------------------- 
# 组合中的交易
class Trading:
    """
    # 交易，记录每一笔交易的详细内容
    """
    #-----------------------------------------------------------------------------------------------
    def __init__(self, code, name, buy_sell, open_cover, price, volume, fee, 
                 memo = '', finished_date = None, finished_time = None):
        """
        # code
        # name
        # buy_sell：买入（BUY）、卖出（SELL）
        # open_cover：开仓（OPEN）、平仓（COVER）
        # price：交易价格
        # volume：交易数量（> 0）
        # memo:交易相关的描述性信息
        # finished_date：交易完成日期
        # finished_time：交易完成时间
        """    
        self.finished_date = finished_date
        self.finished_time = finished_time         
        self.code = code
        self.name = name
        self.multiplier = helper.get_trading_argument(name, 'MULTIPLIER') 
        self.buy_sell = buy_sell
        self.open_cover = open_cover
        self.price = price
        self.volume = volume
        self.fee = fee
        self.memo = memo      

    #-----------------------------------------------------------------------------------------------    
    def to_list(self):
        return [self.finished_date, self.finished_time, self.code, self.name, self.multiplier, 
                self.buy_sell, self.open_cover, self.price, self.volume, self.fee, self.memo]    

#-------------------------------------------------------------------------------------------------------