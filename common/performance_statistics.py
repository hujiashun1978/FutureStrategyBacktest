# -*- coding: utf-8 -*-
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

"""
绩效统计包，统计策略的各项绩效指标
"""
class PerformanceStatistics:
    def __init__(self, asset_df, trading_df = None): 
        """
        # 参数 asset_df: 资产列表，DF格式，必须包含列（trading_date：交易日期、nav:单位净值）
        # 参数 trading_df: 交易列表（一买一卖算一次交易），DF格式，必须包含列（profit:利润，profit指的是单次交易的利润，并扣除费用）
        """
        asset_df = asset_df.loc[:,['trading_date','nav']]
        # 将index转换为DatetimeIndex
        asset_df['trading_date'] = pd.to_datetime(asset_df['trading_date'])
        asset_df.set_index('trading_date', inplace=True)
        # 获取净值序列（Series）
        self.ns = asset_df['nav'].astype(float)
        
        # 获取交易序列（Series）
        self.ts = None
        if trading_df is not None and not trading_df.empty:
            trading_df = trading_df.loc[:,['profit']]
            trading_df.index = range(len(trading_df))
            self.ts = trading_df['profit'].astype(float)
        
    #------------------------------------------------------------------------------
    # 计算最大回测
    # 返回最大回撤值和发生的日期
    def get_maximum_drawdown(self):
        exp_max = self.ns.expanding(min_periods=1).max()
        delta = (exp_max - self.ns) / exp_max
        return -delta.max(), delta.idxmax()
    
    #------------------------------------------------------------------------------
    # 计算年化收益率
    # 全年交易日设定为 245 天
    def get_annualize_return(self):
        nav_start = self.ns[0]
        nav_end = self.ns[-1]
    
        if nav_start == 0:
            return np.nan
        
        ret = (nav_end / nav_start) ** (245 / len(self.ns)) - 1
        return ret
    
    #------------------------------------------------------------------------------
    # 计算夏普比例
    # 全年交易日设定为 245 天，无风险利率假设为 0.0
    def get_sharpe_ratio(self, free_rate = 0.0):
        pct_chg = self.ns.pct_change()
        pct_chg.fillna(0, inplace=True)
        
        if pct_chg[pct_chg != 0].empty:
            sharpe_ratio = 0
        else:
            sharpe_ratio = (pct_chg.mean() - free_rate/245) / pct_chg.std() * np.sqrt(245)
        return sharpe_ratio
    
    #------------------------------------------------------------------------------
    # 计算最长的 N 个回测回撤
    # 返回最长周期及对应的最大回撤
    def get_topn_maximum_drawdown(self, topn=5):
        # 参数 topn: 最长回测的周期个数
        exp_max = self.ns.expanding(min_periods=1).max()
        delta = (self.ns - exp_max) / exp_max
    
        all_drawdowns = []
    
        current_begin_idx = None
        current_max_drawdown = None
        idx_count = 0
        last_idx = None
    
        for idx, d in delta.iteritems():
            if d >= 0 and current_begin_idx is not None:
                all_drawdowns.append((current_begin_idx, last_idx, idx_count, current_max_drawdown))
                current_begin_idx = None
                current_max_drawdown = None
                idx_count = 0
            elif d < 0:
                if current_begin_idx is None:
                    current_begin_idx = idx
                    current_max_drawdown = d
                elif d < current_max_drawdown:
                    current_max_drawdown = d
    
                idx_count += 1
    
            last_idx = idx
    
        if current_begin_idx is not None:
            current_end_idx = self.ns.index[-1]
            all_drawdowns.append((current_begin_idx, current_end_idx, idx_count, current_max_drawdown))
    
        # 先按照回撤的幅度，如果幅度一样再按照时间
        sorted_drawdowns = sorted(all_drawdowns, key=lambda x: (x[2], -x[3]), reverse=True)
    
        return sorted_drawdowns[0:topn]
    
    #------------------------------------------------------------------------------
    # 计算今年以来收益率
    def get_ytd_return(self):
        year_ns = self.ns.resample('A').last()
    
        if len(year_ns) == 1:
            return year_ns[-1] - 1
        else:
            return year_ns[-1] / year_ns[-2] - 1
        
    #------------------------------------------------------------------------------
    # 计算胜率
    # 胜率 = 利润大于 0 的交易次数 / 总交易次数
    def get_win_rate(self):
        if self.ts is None:
            return 0
        
        win = self.ts[self.ts > 0].count()
        win_rate = win / len(self.ts)
        return win_rate
    
    #------------------------------------------------------------------------------
    # 计算平均盈利金额
    # 平均盈利金额 = 利润大于 0 的利润和 / 利润大于 0 的交易次数
    def get_mean_profit(self):
        if self.ts is None:
            return 0
        
        count = self.ts[self.ts > 0].count()
        amount = self.ts[self.ts > 0].sum()
        if count == 0:
            mean_profit = 0
        else:
            mean_profit = amount / count
        return mean_profit
    
    #------------------------------------------------------------------------------
    # 计算平均亏损金额
    # 平均亏损金额 = 利润小于等于 0 的利润和 / 利润小于等于 0 的交易次数
    def get_mean_loss(self):
        if self.ts is None:
            return 0
        
        count = self.ts[self.ts <= 0].count()
        amount = self.ts[self.ts <= 0].sum()
        if count == 0:
            mean_loss = 0
        else:
            mean_loss = amount / count
        return mean_loss
    
    #------------------------------------------------------------------------------
    # 计算交易次数
    def get_trading_count(self):
        if self.ts is None:
            return 0
        return self.ts.count()    
    
    #------------------------------------------------------------------------------
    # 计算与基准收益对冲后结果
    def get_hedged_nav_history_by_benchmark(self, benchmark):
        # benchmark: 基准净值序列
        df = pd.DataFrame(self.ns, index=self.ns.index)
        df.columns = ['portfolio']
        df['benchmark'] = benchmark
        df['porfolio_change'] = df['portfolio'].pct_change()
        df.loc[df.index == min(self.ns.index), 'porfolio_change'] = self.ns[0] - 1
        df['benmark_change'] = df['benchmark'].pct_change()
        df.loc[df.index == min(self.ns.index), 'benmark_change'] = benchmark[0] - 1
        df['change'] = df['porfolio_change'] - df['benmark_change']
        df['nav'] = (1 + df['change']).cumprod()
        return df['nav']
    
    #------------------------------------------------------------------------------
    # 计算连续 n 个月的收益
    def get_nmonths_return(self, n):
        # n个月 
        ret = self.get_period_return('M')
        ret = ret.rolling(window = n).sum()
        ret = ret[ret.notnull()]
        return ret
    
    #------------------------------------------------------------------------------
    # 计算某个周期的收益
    def get_period_return(self, period):
        # 参数 period：指定的周期，D(calendar day frequency), W(weekly frequency), M(month end frequency), A(year end frequency)
        period_ns = self.ns.resample(period).last()
    
        delay_ns = period_ns.shift(1)
        delay_ns = delay_ns.fillna(1)
    
        diff = period_ns / delay_ns - 1
    
        return diff    
        
    #------------------------------------------------------------------------------
    # 统计组合绩效表现，并将结果转换为 df
    def to_df(self):
        """
        生成绩效统计信息，用于判断参数的优劣，包括：
        （1）回测天数
        （2）年化收益率
        （3）今年以来收益率
        （4）夏普比率
        （5）最大回撤
        （6）最大回撤发生日期
        （7）最长回撤持续天数
        （8）交易次数
        （9）胜率
        （10）平均盈利金额
        （11）平均亏损金额
        （12）期末净值
        """  
        item_names = []
        item_values = []
    
        # 交易天数
        item_names.append('交易天数')
        item_values.append(self.ns.count() -1)
            
        # 年化收益率
        item_names.append('年化收益率')
        item_values.append(round(self.get_annualize_return() * 100, 2))
    
        # 今年以来收益率
        item_names.append('今年以来收益率')
        item_values.append(round(self.get_ytd_return(), 2))
        
        # 夏普比率
        item_names.append('夏普比率')
        item_values.append(round(self.get_sharpe_ratio(), 2))
    
        md = self.get_maximum_drawdown()
        # 最大回撤
        item_names.append('最大回撤')
        item_values.append(round(md[0] * 100, 2))
        item_names.append('最大回撤发生日期')
        item_values.append(md[1].strftime('%Y-%m-%d'))
    
        # 最长回撤持续天数
        tmd = self.get_topn_maximum_drawdown(1)
        item_names.append('最长回撤持续天数')
        if len(tmd) == 0:
            item_values.append(0)
        else:
            item_values.append(tmd[0][2])
        
        # 交易次数
        item_names.append('交易次数')
        item_values.append(self.get_trading_count())
    
        # 胜率
        item_names.append('胜率')
        item_values.append(round(self.get_win_rate() * 100, 2))
        
        # 平均盈利金额
        item_names.append('平均盈利金额')
        item_values.append(round(self.get_mean_profit(), 2))    
                
        # 平均亏损金额
        item_names.append('平均亏损金额')
        item_values.append(round(self.get_mean_loss(), 2))

        # 计算期末净值
        item_names.append('期末净值')
        item_values.append(np.round(self.ns[-1], 3))
        
        df = pd.DataFrame({'item': item_names, 'value': item_values})
        return df
    
    #------------------------------------------------------------------------------
    # 统计组合绩效表现，并将结果输出到控制台
    def to_console(self):
        print('基本统计信息')
        print(self.to_df())
        print()
        
        print('连续12个月收益')
        print(self.get_nmonths_return(12))
        print()    
    
        print('最长5次回撤信息')
        tmd = self.get_topn_maximum_drawdown(5)
        df = pd.DataFrame(tmd)
        if df.empty:
            df = '最大回撤值: 0'
        else:
            df.columns = ['开始日期', '结束日期', '持续天数', '最大回撤值']
            df['最大回撤值'] = df['最大回撤值'].apply(lambda x: np.round(x * 100, 2))
        print(df)
        
        # 展示净值走势图
        self.ns.plot()
    
        plt.show()
        
    #------------------------------------------------------------------------------
    # 绩效评分
    def get_performance_score(self):
        """
        绩效评分规则：
        （0）收益小于0、夏普比率小于0、回撤大于25 的得分为0
        （1）年化收益率打分规则：小于 0 的排除，大于等于 25 的得 100 分，其余的为 0~100 之间
        （2）夏普比率打分规则：小于 0 的排除，大于等于 2 的得 100 分，其余的为 0~100 之间
        （3）最大回撤打分规则：小于 -20 的排除，大于等于 -5 的得 100 分，其余的为 0~100 之间
        （4）年化收益率得分占 50%，夏普比例得分占 30%，最大回撤得分占 20%，计算得分
        """
        df = self.to_df()
        annual_return = list(df[df['item'] == '年化收益率']['value'])[0]
        sharp_ratio = list(df[df['item'] == '夏普比率']['value'])[0]
        max_drawdown = list(df[df['item'] == '最大回撤']['value'])[0]

        if annual_return < 0 or sharp_ratio < 0 or max_drawdown < -20:
            score = 0
        else:
            if annual_return <= 0:
                ret_score = 0
            elif annual_return >= 25:
                ret_score = 100
            else:
                ret_score = 100/25 * (annual_return - 0)
      
            if sharp_ratio <= 0:
                sharp_score = 0
            elif sharp_ratio >= 2:
                sharp_score = 100
            else:
                sharp_score = 100/2 * (sharp_ratio - 0)
                    
            if max_drawdown <= -20:
                dw_score = 0
            else:
                dw_score = 100/15 * (max_drawdown + 20)
                    
            score = ret_score * 0.50 + sharp_score * 0.30 + dw_score * 0.20
            
        return round(score, 2)
    
#------------------------------------------------------------------------------
if __name__ == '__main__':
    pass
    #asset_df = pd.read_csv('asset.csv',encoding = 'gb2312')
    #trading_df = pd.read_csv('trading.csv',encoding = 'gb2312')
    #ps = PerformanceStatistics(asset_df, trading_df)
    #ps.to_console()
    