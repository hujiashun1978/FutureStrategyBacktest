# -*- coding: utf-8 -*-
import os
import datetime as dt
import pandas as pd
import copy

from common import database as db
from common import helper
from common import trading_argument as ta
from common import bar_generator as bg

#-----------------------------------------------------------------------------------------------
class Signal:
    """
    # Signal：用来产生交易信号
    """      
    #----------------------------------------------------------------------------------------------- 
    def __init__(self, future_name, gap, start_date, end_date = None):
        """
        # future_name：期货品种，如铜 CU
        # gap：期货连续合约跳空处理方式。
        #    连续合约由不同合约拼合而成，前后两个合约存在价差，会有明显的价格跳空现象。
        #    前后合约的价差比较大时，会引起策略出现假信号，造成信号失真。
        #    针对这种情况，有3种处理方式：
        #    （1）default：使用主力合约生成信号。合约切换时，不做任何处理。
        #    （2）spread：使用主力合约生成信号。合约切换时，使用价差平移法处理（前平移）。
        #    （3）xxxxxx：使用指数生成信号，xxxxxx为指数代码，数据存于INDEX_DAILY_QUOTATION表中。
        # start_date：开始日期
        # end_date：结束日期。如果为None，表示当前日期
        """
        self.future_name = future_name
        self.gap = gap
        # 调整start_date，开始日期向前推 250 个交易日，以满足回测时需要的前推数据
        self.start_date = helper.get_forward_trading_date(start_date, 250)
        # 调整end_date    
        if end_date is None:
            end_date = dt.datetime.now().strftime('%Y-%m-%d')
        self.end_date = helper.get_backward_trading_date(end_date, 1)
        
        self.main_data = None # 主力代码数据，df，供外部调用
        self.signal_data = None # 信号数据，df，供外部调用
        self.signal_file = './file/signal/' + self.future_name +'_'+ self.start_date +'_'+ self.end_date +'_'+ self.gap
        self.minute = None # Bar数据的分钟数
        
    #-----------------------------------------------------------------------------------------------    
    # 生成信号数据
    def generate_data(self, minute):
        """
        # minute：bar的分钟数，如果为None，表示日信号
        """
        print(dt.datetime.now().strftime('%H:%M:%S'), '正在生成信号数据，请等待...')
        
        self.minute = minute
        if minute is None: # 日策略
            self.signal_file = self.signal_file +'_day.csv'
        else: # Bar策略
            self.signal_file = self.signal_file +'_bar_'+ str(minute) +'.csv'
        self.signal_file = str.lower(self.signal_file)
        # 如果信号数据有缓存，则优先从缓存中读取数据
        if os.path.exists(self.signal_file):
            self._generate_data_from_file()
        else:
            self._generate_data_from_db()
            
        print(dt.datetime.now().strftime('%H:%M:%S'), '信号数据生成！')
        
    #-----------------------------------------------------------------------------------------------
    # 获取期货主力合约代码
    def get_main_code(self, trading_date):
        return list(self.main_data[self.main_data['trading_date'] == trading_date]['future_code'])[0]
    
    #-----------------------------------------------------------------------------------------------
    # 获取某日的基准价格
    def get_bench_price(self, trading_date):
        index = self.signal_data[self.signal_data['trading_date'] == trading_date].index.max()
        return self.signal_data.loc[index, 'close_price'] 
        
    #----------------------------------------------------------------------------------------------- 
    # 获取期货的每日交易时间（分钟）
    def _get_future_trading_minutes(self):
        minutes = 0
        time_ranges = ta.trading_arguments[self.future_name]['TIME_RANGE']
        for time_range in time_ranges:
            start = time_range.split('~')[0]
            end = time_range.split('~')[1]
            mins = (dt.datetime.strptime(end, '%H:%M') - dt.datetime.strptime(start, '%H:%M')).seconds /60
            minutes = minutes + mins
        return minutes

    #-----------------------------------------------------------------------------------------------
    # 生成信号数据（从文件）
    def _generate_data_from_file(self):
        self.signal_data = pd.read_csv(self.signal_file)
        self.main_data = self.signal_data.loc[:,['trading_date', 'future_code']].drop_duplicates()
        self.main_data = self.main_data.sort_values(by = ['trading_date'])
        self.main_data.index = range(len(self.main_data))
        sorted_by = ['trading_date']
        if self.minute is not None:
            sorted_by = ['start_datetime']
        self.signal_data = self.signal_data.sort_values(by = sorted_by)    
        self.signal_data.index = range(len(self.signal_data))
    
    #-----------------------------------------------------------------------------------------------
    # 生成信号数据（从数据库）
    def _generate_data_from_db(self):
        self.main_data = self._get_main_data()

        if self.gap == 'spread':
            self.signal_data = self._get_signal_data_by_spread()
        elif self.gap == 'index':
            self.signal_data = self._get_signal_data_by_index()           
        else:    
            self.signal_data = self._get_signal_data_by_default()         
 
        # 输出信号数据
        if self.minute is None:
            self.signal_data = self.signal_data.sort_values(by = ['trading_date'])             
        else:
            self.signal_data = self.signal_data.sort_values(by = ['start_datetime'])    
            self.signal_data.index = range(len(self.signal_data))
            self.signal_data['order'] = self.signal_data.index
            next_date = self.signal_data.loc[:,['order','end_datetime']]
            next_date.columns = ['order','next_end_datetime']
            next_date['order'] = next_date['order'] -1
            self.signal_data = pd.merge(left = self.signal_data, right = next_date, on = ['order'], how = 'left')
            self.signal_data = self.signal_data.drop(columns = ['order']) 
            self.signal_data = self.signal_data.sort_values(by = ['start_datetime'])               
        
        self.signal_data.index = range(len(self.signal_data))    
        self.signal_data.to_csv(self.signal_file, encoding = 'gb2312', index = False)
    
    #----------------------------------------------------------------------------------------------- 
    def _get_signal_data_by_spread(self): 
        """
        使用主力合约的价格作为信号，在合约切换时，使用价差前平移法处理价格跳空。
        切换时，计算前月合约与后月合约在切换日前一天的差值，将这个差值补到所有切换日之前的数据中。
        """  
        # 日数据
        if self.minute is None:        
            signal_data = self._get_future_day_data()
            sorted_by = ['trading_date']
        # Bar数据
        else:
            signal_data = self._get_future_bar_data()  
            sorted_by = ['start_datetime']
            
        spread_data = self._get_future_spread()
        if spread_data is not None:
            spread_data = spread_data.loc[:,['trading_date','spread_sum']]
            signal_data = pd.merge(left = signal_data, right = spread_data, on = ['trading_date'], how = 'left')
            signal_data = signal_data.sort_values(by = sorted_by)
            signal_data['spread_sum'] = signal_data['spread_sum'].fillna(method = 'bfill')
            signal_data['spread_sum'] = signal_data['spread_sum'].fillna(0)
            signal_data['open_price'] = signal_data['open_price'] + signal_data['spread_sum']
            signal_data['high_price'] = signal_data['high_price'] + signal_data['spread_sum']
            signal_data['low_price'] = signal_data['low_price'] + signal_data['spread_sum']
            signal_data['close_price'] = signal_data['close_price'] + signal_data['spread_sum']
        return signal_data
    
    #-----------------------------------------------------------------------------------------------
    def _get_signal_data_by_index(self): 
        # 使用指数格作为信号
        # 日数据
        if self.minute is None:        
            signal_data = self._get_index_day_data()
        # Bar数据
        else:
            signal_data = self._get_index_bar_data()
        return signal_data

    #-----------------------------------------------------------------------------------------------
    def _get_signal_data_by_default(self): 
        # 使用主力合约的价格作为信号，在合约切换时，不做任何处理。
        # 日数据
        if self.minute is None:        
            signal_data = self._get_future_day_data()
        # Bar数据
        else:
            signal_data = self._get_future_bar_data() 
        return signal_data
    
    #-----------------------------------------------------------------------------------------------
    # 从数据库中读取期货日数据
    def _get_future_day_data(self):
        sql = '''
        select code as future_code, trading_date, open_price, high_price, low_price, close_price, trading_volume as volume
        from future_daily_quotation
        where code like '%s%%'
        and trading_date >= '%s'
        and trading_date <= '%s'
        '''%(self.future_name, self.start_date, self.end_date)
        df = db.query(sql)
        df = df.fillna(0)
        df = pd.merge(left = df, right = self.main_data, on = ['trading_date','future_code'], how = 'right')
        return df

    #-----------------------------------------------------------------------------------------------
    # 从数据库中读取期货分钟数据，生成Bar数据
    def _get_future_bar_data(self): 
        signal_data = None
        for i in self.main_data.index:
            future_code = self.main_data.loc[i,'future_code']
            trading_date = self.main_data.loc[i,'trading_date']
            pre_trading_date = helper.get_forward_trading_date(trading_date, 1)
            
            sql = '''
            select code as future_code, nature_date, nature_time, high_price, open_price, 
                low_price, close_price, trading_volume as volume
            from future_minute_quotation_%s
            where nature_date >= '%s'
            and nature_date <= '%s'
            and code = '%s'
            '''%(self.future_name, pre_trading_date, trading_date, future_code)
            minute_data = db.query(sql)
            # 异常处理
            if minute_data.empty:
                break            
            minute_data = minute_data.fillna(0)
            select_data1 = minute_data[(minute_data['nature_date'] == trading_date)
                                       &(minute_data['nature_time'] <= '15:00:00')]
            select_data2 = minute_data[(minute_data['nature_date'] == pre_trading_date)
                                       &(minute_data['nature_time'] >= '21:00:00')]
            select_data3 = minute_data[(minute_data['nature_date'] > pre_trading_date)
                                       &(minute_data['nature_date'] < trading_date)]
            select_data = pd.concat(objs = [select_data1, select_data2, select_data3])
            # 异常处理
            if select_data.empty:
                break
            bar_generator = bg.BarGenerator(future_code, self.future_name, self.minute, select_data, trading_date)          
            bar_df = bar_generator.generate()
            bar_df = bar_df.rename(columns = {'code':'future_code','name':'future_name'})
            bar_df['trading_date'] = trading_date
            if signal_data is None:
                signal_data = bar_df
            else:
                signal_data = pd.concat(objs = [signal_data, bar_df])
        
        return signal_data

    #-----------------------------------------------------------------------------------------------   
    # 从数据库中读取指数日数据
    def _get_index_day_data(self): 
        """
        使用指数价格作为信号。
        指数代码由 gap 提供，并且该指数的价格存放在数据库表中（index_daily_quotation） 
        """           
        sql = '''
        select trading_date, code as index_code, 
               round(open_price, 2) as open_price, 
               round(high_price, 2) as high_price,
               round(low_price, 2) as low_price,
               round(close_price, 2) as close_price,
               round(trading_volume, 2) as volume
        from index_daily_quotation
        where code = '%s'
        and trading_date >= '%s'
        and trading_date <= '%s'
        '''%(self.gap, self.start_date, self.end_date)
        df = db.query(sql)
        df = df.fillna(0)
        signal_data = pd.merge(left = df, right = self.main_data, on = ['trading_date'], how = 'right')
        return signal_data

    #-----------------------------------------------------------------------------------------------    
    # 从数据库中读取指数分钟数据，生成Bar数据
    def _get_index_bar_data(self): 
        """
        使用指数价格作为信号。
        指数代码由 gap 提供，并且该指数的价格存放在数据库表中（index_minute_quotation_xxxxxx） 
        """
        table_name = 'index_minute_quotation_'+ self.gap.split('.')[0]
        sql = '''
        select code as future_code, nature_date, nature_time, open_price, high_price, 
            low_price, close_price, trading_volume as volume
        from %s
        where nature_date >= '%s'
        and nature_date <= '%s'
        '''%(table_name, helper.get_forward_trading_date(self.start_date, 1), self.end_date)
        minute_data = db.query(sql)
        minute_data = minute_data.fillna(0)
        
        signal_data = None
        for i in self.main_data.index:
            trading_date = self.main_data.loc[i,'trading_date']
            select_data = minute_data[minute_data['nature_date'] == trading_date]
            bar_generator = bg.BarGenerator(self.gap, self.future_name, self.minute, select_data, trading_date)          
            bar_df = bar_generator.generate()
            bar_df = bar_df.rename(columns = {'code':'future_code','name':'future_name'})
            bar_df['trading_date'] = trading_date
            if signal_data is None:
                signal_data = bar_df
            else:
                signal_data = pd.concat(objs = [signal_data, bar_df])
        return signal_data
    
    #------------------------------------------------------------------------------------------- 
    # 获取期货主力代码数据
    def _get_main_data(self):
        """
        返回值为df：['trading_date','future_code']
        """
        main_code_dict = {} 
        
        sql_date = '''
        select trading_date
        from trading_calendar
        where trading_date >= '%s'
        and trading_date <= '%s'
        '''%(helper.get_forward_trading_date(self.start_date, 30), helper.get_backward_trading_date(self.end_date, 1))
        df_date = db.query(sql_date)
        trading_dates = sorted(set(df_date['trading_date']))
        
        if self.future_name in ['IH','IF','IC']:
            """
            指数期货主力合约规则：
            （1）初始时：当月合约为主力合约。
            （2）切换规则：当月合约到期日，下月合约为主力合约
            """
            sql = '''
            select code, last_trading_date
            from future_info
            where future like '%s%%'
            and last_trading_date >= '%s'
            '''%(self.future_name +'.', self.start_date)
            df = db.query(sql)
            
            for trading_date in trading_dates:
                main_code_dict[trading_date] = df[df['last_trading_date'] > trading_date]['code'].min()
        else:
            """
            商品期货主力合约规则：
            （1）初始时：选择持仓量最大的；如果持仓量相同，选择交易量最大的。
            （2）切换规则：新合约的持仓量和交易量都大于旧合约，则新合约为主力合约
            （3）主力合约切换后，即使旧合约的持仓量、交易量又重新大于新合约，也不切换主力合约
            """
            sql = '''
            select a.code, a.trading_date, a.trading_volume, a.holding_volume
            from future_daily_quotation a, future_info b
            where b.future like '%s%%'
            and a.code = b.code
            and a.trading_date >= '%s'
            and a.trading_date <= '%s'
            '''%(self.future_name +'.', helper.get_forward_trading_date(self.start_date, 30), self.end_date)
            df = db.query(sql)
            df = df.fillna(0)
            
            main_code = None
            for trading_date in trading_dates:
                group = df[df['trading_date'] == helper.get_forward_trading_date(trading_date,1)]
                if main_code is not None and not group.empty:
                    row = group[group['code'] == main_code]
                    holding_volume = list(row['holding_volume'])[0]
                    trading_volume = list(row['trading_volume'])[0]                
                    group = group[(group['holding_volume'] > holding_volume) &(group['trading_volume'] > trading_volume)]
        
                if not group.empty:
                    group = group.sort_values(by = ['holding_volume','trading_volume'])
                    code = list(group.tail(1)['code'])[0]
                    if main_code is None:
                        main_code = code
                    # 主力切换之后，不再往回切
                    elif main_code < code:
                        main_code = code
                main_code_dict[trading_date] = main_code
        main_data = pd.DataFrame(list(main_code_dict.items()), columns=['trading_date','future_code'])
        main_data = main_data[main_data['trading_date'] >= self.start_date]
        main_data = main_data[main_data['trading_date'] <= self.end_date]
        main_data = main_data.sort_values(by = ['trading_date'])
        main_data.index = range(len(main_data))        
        return main_data
        
    #-----------------------------------------------------------------------------------------------  
    # 获取期货主力合约的价差
    def _get_future_spread(self):
        if len(set(self.main_data['future_code'])) <= 1:
            # 合约没有切换，不存在价差
            return None
        else:
            pre_dict = {}
            current_dict = {}
            pre_code = None
            for i in self.main_data.index:
                current_code = self.main_data.loc[i,'future_code']
                if pre_code is not None and current_code != pre_code:
                    changed_date = self.main_data.loc[i-1,'trading_date']
                    pre_dict[changed_date] = pre_code
                    current_dict[changed_date] = current_code
                pre_code = current_code
            
            # 组装为SQL语句
            pre_sql = None
            for date, code in pre_dict.items():
                temp_sql = '''
                select code, trading_date, close_price 
                from future_daily_quotation 
                where code = '%s'
                and trading_date = '%s'
                '''%(code, date)
                if pre_sql is None:
                    pre_sql = temp_sql
                else:
                    pre_sql = pre_sql +' Union '+ temp_sql
            pre_df = db.query(pre_sql)
            pre_df.columns = ['pre_code','trading_date','pre_close_price']
            
            current_sql = None
            for date, code in current_dict.items():
                temp_sql = '''
                select code, trading_date, close_price 
                from future_daily_quotation 
                where code = '%s'
                and trading_date = '%s'
                '''%(code, date)
                if current_sql is None:
                    current_sql = temp_sql
                else:
                    current_sql = current_sql +' Union '+ temp_sql
            current_df = db.query(current_sql)
            current_df.columns = ['current_code','trading_date','current_close_price']
            
            df = pd.merge(left = pre_df, right = current_df, on = ['trading_date'], how = 'inner')
            df['spread'] = df['current_close_price'] - df['pre_close_price']
            df = df.sort_values(by = ['trading_date'], ascending = False)
            df['spread_sum'] = df['spread'].cumsum()
            df['weight_sum'] = df['spread_sum']/df['current_close_price']
            return df    
#-----------------------------------------------------------------------------------------------