# -*- coding: utf-8 -*-
trading_arguments = {} # {乘数, 滑点, 费率}
# 豆粕期货交易参数
trading_arguments['M'] =  {'MULTIPLIER':10 , 'SLIPPAGE':  1, 'FEE_RATE':1e-4, 'PRECISION':0, 'TIME_RANGE': ['21:00~23:00', '09:00~10:15', '10:30~11:30', '13:30~15:00']}
# 铁矿石期货交易参数
trading_arguments['I'] =  {'MULTIPLIER':100, 'SLIPPAGE':0.5, 'FEE_RATE':1e-4, 'PRECISION':1, 'TIME_RANGE': ['21:00~23:30', '09:00~10:15', '10:30~11:30', '13:30~15:00']}
# 铜期货交易参数
trading_arguments['CU'] = {'MULTIPLIER':5  , 'SLIPPAGE': 10, 'FEE_RATE':1e-4, 'PRECISION':0, 'TIME_RANGE': ['21:00~01:00', '09:00~10:15', '10:30~11:30', '13:30~15:00']}
# IH期货交易参数
trading_arguments['IH'] = {'MULTIPLIER':300, 'SLIPPAGE':0.2, 'FEE_RATE':1e-4, 'PRECISION':1, 'TIME_RANGE': ['09:30~11:30', '13:00~15:00']}
# IF期货交易参数
trading_arguments['IF'] = {'MULTIPLIER':300, 'SLIPPAGE':0.2, 'FEE_RATE':1e-4, 'PRECISION':1, 'TIME_RANGE': ['09:30~11:30', '13:00~15:00']}
# IC期货交易参数
trading_arguments['IC'] = {'MULTIPLIER':200, 'SLIPPAGE':0.2, 'FEE_RATE':1e-4, 'PRECISION':1, 'TIME_RANGE': ['09:30~11:30', '13:00~15:00']}