# -*- coding: utf-8 -*-
import copy
import datetime as dt
import pandas as pd

from common import helper
#------------------------------------------------------------------------------
# Bar 生成器
class BarGenerator:
    #---------------------------------------------------------------
    def __init__(self, code, name, minute, data, trading_date, splitted = True):
        """
        code:期货（期权/ETF）代码，必须是文件中使用的代码,如'510050.SH'、'CU1901.SHF'等
        name:期货（期权/ETF）名称，与代码相对应的描述，如'50ETF'、'CU'、'沪深300'等
        minute:bar时间长，必须是大于 0 的整数
        data:数据（分钟或者tick）
        trading_date:bar对应的交易日期，格式为：YYYY-MM-DD
        splitted:bar是否根据交易时段切割，默认为True，表示bar根据时间段切割、不跨越交易时段。
                假设 minute = 10，当bar切割到上午10:15（期货交易暂停15分钟）时，bar的起始时间为10:10。
                如果 splitted 为True，该bar的结束时间为10:15，新一根bar的起始时间为10:30；
                如果 splitted 为False，该bar的结束时间为10:35，新一根bar的起始时间为10:35。
        """
        self.code = code
        self.name = name
        self.minute = int(minute)
        self.data = data
        self.trading_date = trading_date
        self.splitted = splitted
        
    #---------------------------------------------------------------
    # 生成 bar_df
    def generate(self):
        """
        在生成bar的过程中，开盘价是在开盘前形成的，收盘价是收盘时形成的，因此这两个价格都不会处理。
        """
        all_data, time_ranges = self._get_all_data()
        start_datetime = time_ranges['start_datetime'].min()
        max_datetime = time_ranges['end_datetime'].max()
        splitted_index = 0
        bar_data = []
        bar = None
        while start_datetime <= max_datetime:
            end_datetime = start_datetime + dt.timedelta(minutes = self.minute)
            # 到达时间段边界处理
            range_end_date = time_ranges.loc[splitted_index,'end_datetime']
            if end_datetime > range_end_date:
                if (splitted_index + 1) < len(time_ranges):
                    range_start_date = time_ranges.loc[splitted_index + 1,'start_datetime']
                else:
                    range_start_date = max_datetime + dt.timedelta(minutes = self.minute)
                if self.splitted:
                    end_datetime = range_end_date
                    bar_start = start_datetime
                    bar_end = end_datetime
                    start_datetime = range_start_date
                else:
                    left_minutes = (end_datetime - range_end_date).seconds//60
                    end_datetime = range_start_date + dt.timedelta(minutes = left_minutes)
                    bar_start = start_datetime
                    bar_end = end_datetime                
                    start_datetime = end_datetime
                splitted_index = splitted_index + 1
            else:
                bar_start = start_datetime
                bar_end = end_datetime
                start_datetime = end_datetime
            
            # bar数据处理
            if bar_end > max_datetime:
                bar_end = max_datetime            
            bar = all_data[(all_data.index > bar_start)&(all_data.index <= bar_end)]
            bar = bar.sort_index()
            if not(bar is None or bar.empty):
                high_price = bar['high_price'].max()
                open_price = bar[bar['open_price'] > 0]
                if open_price.empty:
                    continue
                else:
                    open_price = list(bar.head(1)['open_price'])[0]
                low_price = bar['low_price'].min()
                close_price = bar[bar['close_price'] > 0]
                if close_price.empty:
                    continue
                else:
                    close_price = list(bar.tail(1)['close_price'])[0]
                volume = bar['volume'].sum()              
                bar_data.append([self.code, self.name, self.minute, bar_start.strftime('%Y-%m-%d %H:%M:%S'), 
                                 bar_end.strftime('%Y-%m-%d %H:%M:%S'), open_price, high_price, low_price,
                                 close_price, volume])
        
        bar_cols = ['code', 'name', 'minute', 'start_datetime', 'end_datetime', 
                'open_price', 'high_price', 'low_price', 'close_price', 'volume']
        bar_df = pd.DataFrame(data=bar_data, columns=bar_cols)
        # 排除异常 Bar 数据
        bar_df = bar_df[bar_df['close_price'] > 0 ]

        return bar_df
    
    #---------------------------------------------------------------
    # 将bar结果输出到文件，方便检查
    def to_file(self, bar_df):
        file_name = self.name +'_'+  self.trading_date +'_bar_'+ str(self.minute) +'.csv'        
        bar_df.to_csv(file_name, encoding = 'gb2312', index = False) 
        
    #---------------------------------------------------------------
    # 生成一天的数据
    def _get_all_data(self):
        all_data = None
        t_ranges = []
        time_ranges = helper.get_trading_argument(self.name, 'TIME_RANGE')
        for time_range in time_ranges:
            range_data, t_range = self._get_time_range_data(time_range)
            if not(range_data is None or range_data.empty):
                t_ranges.append(t_range)
                if all_data is None:
                    all_data = range_data
                else:
                    all_data = pd.concat(objs = [all_data,range_data])
        #        
        all_data.index = pd.to_datetime(all_data['nature_date'] +' '+ all_data['nature_time'])
        t_ranges = pd.DataFrame(t_ranges, columns=['start_datetime','end_datetime'])
        t_ranges['start_datetime'] = pd.to_datetime(t_ranges['start_datetime'])
        t_ranges['end_datetime'] = pd.to_datetime(t_ranges['end_datetime'])
        return all_data, t_ranges
    
    #---------------------------------------------------------------
    # 生成某个交易时段的数据
    def _get_time_range_data(self, time_range):
        t_range = None
        start_time = time_range.split('~')[0] + ':00'
        end_time = time_range.split('~')[1] + ':00'
        # Wind分钟数据用后点标识，如9:31表示9:30~9:31这一分钟的数据
        # 白天数据
        if start_time > '08:00:00' and start_time < '16:00:00':
            range_data = self.data[(self.data['nature_date'] == self.trading_date)
                                   &(self.data['nature_time'] > start_time)
                                   &(self.data['nature_time'] <= end_time)]
            t_range = [self.trading_date +' '+ start_time, self.trading_date +' '+ end_time]
        # 晚间数据，又为两种情况
        elif start_time > '20:00:00' and start_time < '24:00:00': 
            pre_trading_date = helper.get_forward_trading_date(self.trading_date, 1)
            # 交易在24点前结束，不包括24点（00:00:00）
            if end_time >= '20:00:00' and end_time <= '23:59:00':
                range_data = self.data[(self.data['nature_date'] == pre_trading_date)
                                       &(self.data['nature_time'] > start_time) 
                                       &(self.data['nature_time'] <= end_time)]
                t_range = [pre_trading_date +' '+ start_time, pre_trading_date +' '+ end_time]
            # 交易在24点后结束，包括24点（00:00:00），结束日期可能是周六
            else:
                # 晚上24点前的数据
                range_data1 = data[(data['nature_date'] == pre_trading_date)
                                 & (data['nature_time'] > start_time) 
                                 & (data['nature_time'] <= '23:59:00')]
                # 晚上24点后的数据（有可能包含周六的数据）
                range_data2 = data[(data['nature_date'] > pre_trading_date)
                                 & (data['nature_date'] <= self.trading_date)
                                 & (data['nature_time'] >= '00:00:00') 
                                 & (data['nature_time'] <= end_time)] 
                range_data = pd.concat(objs = [range_data1, range_data2])
                # 结束日期可能是周六
                saturday = dt.datetime.strptime(pre_trading_date, '%Y-%m-%d') + dt.timedelta(days = 1)
                saturday = dt.datetime.strftime(saturday, '%Y-%m-%d')                
                end_date = min(saturday, self.trading_date)
                t_range = [pre_trading_date +' '+ start_time, end_date +' '+ end_time]
        return range_data, t_range
    #---------------------------------------------------------------   
#-----------------------------------------------------------------------------------------------------          
if __name__ == '__main__':
    pass