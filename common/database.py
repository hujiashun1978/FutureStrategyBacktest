# -*- coding: utf-8 -*-
import os
import pandas as pd
import cx_Oracle as oracle
import sqlalchemy

"""
Oracle 数据库操作封装包

连接信息通过以下环境变量配置（推荐）：
  FRAS_DB_USER   - 数据库用户名
  FRAS_DB_PASS   - 数据库密码
  FRAS_DB_NAME   - 数据库 SID / 服务名
  FRAS_DB_SERVER - 数据库地址与端口，格式 host:port

也可以直接修改下方 DEFAULT_* 变量作为默认值（不推荐提交到 Git）。
"""
#--------------------------------------------------------------------
# 默认数据库变量（当未设置环境变量时使用）
DEFAULT_USER_NAME  = 'opt'
DEFAULT_USER_PASSWORD = 'opt'
DEFAULT_DB_NAME    = 'optdb'
DEFAULT_DB_SERVER  = '192.168.15.112:1521'

def _get_conn_info():
    """从环境变量或默认值获取数据库连接信息"""
    user     = os.environ.get('FRAS_DB_USER',     DEFAULT_USER_NAME)
    password = os.environ.get('FRAS_DB_PASS',     DEFAULT_USER_PASSWORD)
    db_name  = os.environ.get('FRAS_DB_NAME',     DEFAULT_DB_NAME)
    server   = os.environ.get('FRAS_DB_SERVER',   DEFAULT_DB_SERVER)
    return user, password, db_name, server

#--------------------------------------------------------------------
# 查询，返回一个DataFrame
def query(sql, index_column = None, lower = True):
    """
    # 参数 sql: 一个能在数据库中执行的sql
    # 参数 index_column：指定返回值 df 中的索引
    # 参数 lower：返回值 df 的 column 是否是小写，默认为小写
    # 返回DateFrame，列为 sql 中的列名
    """
    try:
        user, password, db_name, _ = _get_conn_info()
        conn = oracle.connect(user + '/' + password + '@' + db_name) 
        # index_column 转为大写
        if isinstance(index_column, str):
            index_column = index_column.upper()
        elif isinstance(index_column, list):
            index_column = [s.upper() for s in index_column]
        df = pd.read_sql_query(sql, con = conn, index_col = index_column)
        # 注意：Oracle的返回字段默认为大写
        if lower: 
            df.columns = df.columns.str.lower()
        return df
    except Exception as e:
        print("query()函数发生错误：", e)
        print(sql)
    finally:
        conn.close() 
        
#--------------------------------------------------------------------   
# 插入，通过pandas提供的方法
def insert_by_pandas(df, table):
    """
    # df：待插入的数据，列名与表的列名一一对应（不要求顺序一致）
    # table：目标表名
    """
    try:
        user, password, db_name, server = _get_conn_info()
        engine = sqlalchemy.create_engine('oracle://'+ user +':'+ password +'@'+ server +'/'+ db_name)
        df.to_sql(table, engine, if_exists='append', index=False)
    except Exception as e:
        print("insert_by_pandas()函数发生错误：", e)
        
#-------------------------------------------------------------------- 
# 插入list[dict]形式的数据
def insert_by_dicts(dicts, table):
    """
    # dicts：list，元素为dict，待插入的数据。要求dict中的key与表的列名一一对应，但个数和顺序可以与表的不一致。
    # table：目标表名
    """
    try:
        user, password, db_name, _ = _get_conn_info()
        conn = oracle.connect(user + '/' + password + '@' + db_name)  
        cursor = conn.cursor()
        keys = dicts[0].keys()
        columns = ''
        for key in keys:
            columns = columns + ':' + key + ','
        columns = columns[:-1]    
        cursor.executemany('insert into '+ table +' values('+ columns +')', dicts)
        conn.commit()
    except Exception as e:
        print("insert_by_pymssql()函数发生错误：", e)
    finally:
        cursor.close()
        conn.close()
        
#--------------------------------------------------------------------
# 删除    
def delete(sql):
    """
    # 参数 sql: 一个能在数据库中执行的删除sql语句
    """
    try:
        user, password, db_name, _ = _get_conn_info()
        conn = oracle.connect(user + '/' + password + '@' + db_name)  
        cursor = conn.cursor()  
        cursor.execute(sql)
        conn.commit()
    except Exception as e:
        print("delete()函数发生错误：", e)
    finally:
        cursor.close()
        conn.close()  
#--------------------------------------------------------------------        
if __name__=='__main__':
    pass
    ## 查询
    #sql = '''
        #select pre_trading_date, trading_date
        #from trading_calendar
    #'''
    #df = query(sql)
    #print(df)
    #dicts = [{'id':3,'n':'admin','p':'password'},
             #{'id':4,'n':'admin','p':'password'},
             #{'id':5,'n':'admin','p':'password'}]
    #dicts = [{'id':3,'p':'password'},
             #{'id':4,'p':'password'},
             #{'id':5,'p':'password'}];    
    ##Database.insert_by_dicts(dicts, 'aaa')
    #df = pd.DataFrame(dicts)
    #Database.insert_by_pandas(df, 'aaa')