# -*- coding: utf-8 -*-
import time

from WindPy import w

# 从Wind接口读取数据时，由于各种因素可能导致数据读取失败
# w2在原接口的基础上进行封装，如果某次数据读取失败，仍然会尝试第二次读取
# 一共尝试5次，每次尝试需要等待60秒
class w2(w):
    def try_n_times(func):
        # 等待时间（秒）
        seconds = 60
        # 尝试次数
        times = 5
        
        # 连接Wind接口
        def connect():
            while True:
                w.start()
                if w.isconnected():
                    break
                time.sleep(seconds)        
        # 
        def func_with_check(*args,**kwargs):
            # 如果连接断开，重新连接
            if not w.isconnected():
                connect()
            
            ret = func(*args,**kwargs)
            count = 0
            while ret.ErrorCode != 0 and count != times:
                print(ret)
                time.sleep(seconds)
                count += 1
                ret = func(*args,**kwargs)
            return ret
        #
        return func_with_check    

    @staticmethod
    @try_n_times
    def wsd(*args,**kwargs):
        return w.wsd(*args,**kwargs)

    @staticmethod
    @try_n_times
    def wss(*args,**kwargs):
        return w.wss(*args,**kwargs)

    @staticmethod
    @try_n_times
    def wst(*args,**kwargs):
        return w.wst(*args,**kwargs)

    @staticmethod
    @try_n_times
    def wsi(*args,**kwargs):
        return w.wsi(*args,**kwargs)

    @staticmethod
    @try_n_times
    def wsq(*args,**kwargs):
        return w.wsq(*args,**kwargs)

    @staticmethod
    @try_n_times
    def wset(*args,**kwargs):
        return w.wset(*args,**kwargs)

    @staticmethod
    @try_n_times
    def tdays(*args,**kwargs):
        return w.tdays(*args,**kwargs)

    @staticmethod
    @try_n_times
    def tdayscount(*args,**kwargs):
        return w.tdayscount(*args,**kwargs)

    @staticmethod
    @try_n_times
    def tdaysoffset(*args,**kwargs):
        return w.tdaysoffset(*args,**kwargs)
    
    @staticmethod
    @try_n_times
    def wpf(*args,**kwargs):
        return w.wpf(*args,**kwargs)
    
# 从Wind接口读取数据时，由于各种因素可能导致数据读取失败
# w3在原接口的基础上进行封装，如果某次数据读取失败，仍然会尝试第二次读取
# 直到成功为止，每次尝试需要等待60秒
class w3(w):
    #
    def try_to_true(func):
        # 等待时间（秒）
        seconds = 60
        
        # 连接Wind接口
        def connect():
            while True:
                w.start()
                if w.isconnected():
                    break
                time.sleep(seconds)    
                
        def func_with_check(*args,**kwargs):
            # 如果连接断开，重新连接
            if not w.isconnected():
                connect()        
                
            ret = func(*args,**kwargs)
            while ret.ErrorCode != 0:
                print(ret)
                time.sleep(seconds)
                ret = func(*args,**kwargs)
            return ret
        
        return func_with_check    
    
    @staticmethod
    @try_to_true
    def wsd(*args,**kwargs):
        return w.wsd(*args,**kwargs)

    @staticmethod
    @try_to_true
    def wss(*args,**kwargs):
        return w.wss(*args,**kwargs)

    @staticmethod
    @try_to_true
    def wst(*args,**kwargs):
        return w.wst(*args,**kwargs)

    @staticmethod
    @try_to_true
    def wsi(*args,**kwargs):
        return w.wsi(*args,**kwargs)

    @staticmethod
    @try_to_true
    def wsq(*args,**kwargs):
        return w.wsq(*args,**kwargs)

    @staticmethod
    @try_to_true
    def wset(*args,**kwargs):
        return w.wset(*args,**kwargs)

    @staticmethod
    @try_to_true
    def tdays(*args,**kwargs):
        return w.tdays(*args,**kwargs)

    @staticmethod
    @try_to_true
    def tdayscount(*args,**kwargs):
        return w.tdayscount(*args,**kwargs)

    @staticmethod
    @try_to_true
    def tdaysoffset(*args,**kwargs):
        return w.tdaysoffset(*args,**kwargs)

    @staticmethod
    @try_to_true
    def wpf(*args,**kwargs):
        return w.wpf(*args,**kwargs)
    
if __name__=='__main__':
    pass
    # 原Wind接口的数据获取方式
    #w.start()
    #demo = w.wsd("000002.SZ", "pe_ttm", "2016-05-08", "2016-06-06", "Period=W")
    #print(demo)
    #demo2 = w2.wsd("000002.SZ", "pe_ttm", "2016-05-08", "2016-06-06", "Period=W")
    #print(demo2) 
    #demo4 = w3.wsd("000001.SZ", "pe_ttm", "2016-05-08", "2016-06-06", "Period=W")
    #print(demo4)