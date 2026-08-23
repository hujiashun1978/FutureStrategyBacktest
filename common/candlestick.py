# -*- coding: utf-8 -*-
import sys
import numpy as np
import pandas as pd
import functools as ft
import datetime as dt
import copy

import pyqtgraph as pg
from qtpy import QtGui, QtWidgets, QtCore

from common import helper

########################################################################
# K线展示回测
def to_chart(backtest):
    app = QtWidgets.QApplication(sys.argv)
    # 读取信号数据，生成MainPlot中的蜡烛图
    mainDataFile = backtest.strategy.signal.signal_file
    mainData = pd.read_csv(mainDataFile, encoding = 'gb2312')
    start_date = helper.get_forward_trading_date(backtest.start_date, 1)
    mainData = mainData[(mainData['trading_date']>=start_date)&(mainData['trading_date']<=backtest.end_date)]
    
    minute = backtest.strategy.strategy_arguments.get('minute', None)
    # Bar 策略
    if minute:
        mainData = mainData.loc[:,['end_datetime','future_code','open_price','high_price','low_price','close_price','volume','spread_sum']]
    else:
        mainData = mainData.loc[:,['trading_date','future_code','open_price','high_price','low_price','close_price','volume','spread_sum']]
    mainData.columns = ['datetime','code','open','high','low','close','volume','spread']        
    mainData = mainData.sort_values(by = ['datetime'])
    mainData.index = range(len(mainData))
    chart = Chart(mainData, backtest.strategy_name +" 策略回测结果")
    
    # 读取指标数据，生成指标曲线
    indicatorData = backtest.strategy.indicator
    indicatorData['datetime'] = indicatorData.index
    indicatorData = pd.merge(left = mainData.loc[:,['datetime']], right = indicatorData, how = 'left', on = ['datetime'])
    indicatorData = indicatorData.fillna(0)
    indicatorData = indicatorData.sort_values(by = ['datetime'])
    indicatorData.index = range(len(indicatorData))
    plotIndicators = helper.get_plot_indicators(list(indicatorData.columns))
    for plotName, indicators in plotIndicators.items():
        for indicatorName, indicatorColor in indicators.items():
            chart.addCurve(plotName,indicatorName,indicatorData.loc[:,[indicatorName]],indicatorColor)
    
    # 读取交易数据，生成交易标记
    tradingFile = backtest.strategy_path +'/bt_trading.csv'
    tradingData = pd.read_csv(tradingFile, encoding = 'gb2312')
    tradingData = helper.format_trading_for_chart(tradingData, minute)
    tradingData = pd.merge(left = mainData.loc[:,['datetime','spread']], right = tradingData, how = 'left', on = ['datetime'])
    tradingData = tradingData.sort_values(by = ['datetime'])
    tradingData.index = range(len(tradingData))    
    tradingData = tradingData.dropna(how='all', subset = ['cover_code','open_code'])
    chart.addTradingMark(tradingData)

    chart.draw()
    app.exec_()
    
########################################################################
# 主图表类
########################################################################
class Chart(QtWidgets.QWidget):
    # ----------------------------------------------------------------------
    def __init__(self, mainData, title, parent = None):
        """
        mainData: DataFrame，列名为['datetime','open','high','low','close','volume','spread']，
                  索引从0开始，与datetime一一对应
        title: Chart标题
        """
        QtWidgets.QWidget.__init__(self, parent)
        self.setWindowTitle(title)
        self.mainData = mainData
        self.currentX = 0 # 当前光标所在的横坐标
        self.minCount = 50 # Chart里显示的最小数量        
        self.maxCount = len(mainData) # Chart里显示的最大数量
        self.plotBoxList = []
        
        self.datetimeAxis = DatetimeAxis(mainData['datetime'], orientation = 'bottom')
        self.widgetLayout = None # pg.PlotWidget界面布局
        self.crosshair = None # 十字光标
        self.init()

    # ----------------------------------------------------------------------
    # 初始化
    def init(self):
        """
        初始化界面，MainPlot，Candlestick，十字光标等
        """
        widget = pg.PlotWidget()
        self.widgetLayout = pg.GraphicsLayout(border=(100, 100, 100))
        self.widgetLayout.setContentsMargins(10, 10, 10, 10)
        self.widgetLayout.setSpacing(0)
        self.widgetLayout.setBorder(color=(255, 255, 255, 255), width=0.4)
        self.widgetLayout.setZValue(0)
        self.widgetLayout.setMinimumHeight(140)
        widget.setCentralItem(self.widgetLayout)
        
        # 添加 Candlestick（必须）
        self.addCandlestick('MainPlot',self.mainData)

        # Chart界面布局（QtWidgets.QWidget）
        ChartLayout = QtWidgets.QVBoxLayout()
        ChartLayout.addWidget(widget)
        self.setLayout(ChartLayout)
        
        # 注册十字光标
        self.crosshair = Crosshair(widget, self)
        
        # 最大化显示Chart
        self.showMaximized()
    
    # ----------------------------------------------------------------------
    # 给Widget添加Plot对象
    def addPlot(self, plotName):
        for _plotBox in self.plotBoxList:
            _plot = _plotBox.plot
            # 新增的Plot放在Chart的最下方，因此前面的Plot需要隐藏
            _plot.hideAxis('bottom')
            # 将x轴的联动改为新增的Plot
            _plot.setXLink(plotName)
            # 动态修改MainPlot的高度
            if _plotBox.plotName == 'MainPlot':
                _plot.setMinimumHeight(self.rect().height() - len(self.plotBoxList) * 15)
        
        plot = self.generatePlot(plotName)
        if plotName == 'MainPlot':
            plot.setMinimumHeight(self.rect().height() - 15)
        else:
            plot.setMinimumHeight(15)
            
        self.widgetLayout.nextRow()
        self.widgetLayout.addItem(plot)
        self.widgetLayout.adjustSize() 
        
        plotBox = PlotBox(plotName)
        plotBox.setPlot(plot)
        self.plotBoxList.append(plotBox)
        
        return plotBox
        
    # ---------------------------------------------------------------------- 
    # 给Plot添加Candlestick
    def addCandlestick(self, plotName, candlestickData):
        """
        plotName：Plot唯一标识，如果plot不存在（根据plotName），则生成一个新的Plot
        candlestickData：DataFrame，Candlestick数据
        """
        plotBox = None
        for _plotBox in self.plotBoxList:
            if _plotBox.plotName == plotName:
                plotBox = _plotBox
                break
        # 如果plot不存在，则生成一个新的Plot
        if plotBox is None:
            plotBox = self.addPlot(plotName)
        plotBox.addCandlestick(candlestickData)

    # ---------------------------------------------------------------------- 
    # 给Plot添加Curve对象
    def addCurve(self, plotName, curveName, curveData, curveColor):
        """
        plotName：Plot唯一标识，如果plot不存在（根据plotName），则生成一个新的Plot
        curveName: Curve 名，curveName在Plot的窗口中显示。
        curveColor：Curve 颜色，为了兼容，颜色格式为元祖(255,255,255)
        curveData：DataFrame，Curve 数据，只取第1列
        """
        plotBox = None
        for _plotBox in self.plotBoxList:
            if _plotBox.plotName == plotName:
                plotBox = _plotBox
                break
        # 如果plot不存在，则生成一个新的Plot
        if plotBox is None:
            plotBox = self.addPlot(plotName)
        plotBox.addCurve(curveName, curveData, curveColor)

    # ---------------------------------------------------------------------- 
    # 给MainPlot添加TradingMark对象
    def addTradingMark(self, tradingMarkData):
        """

        """
        plotName = 'MainPlot'
        plotBox = None
        for _plotBox in self.plotBoxList:
            if _plotBox.plotName == plotName:
                plotBox = _plotBox
                break
        # 如果plot不存在，则生成一个新的Plot
        if plotBox is None:
            plotBox = self.addPlot(plotName)
        plotBox.addTradingMark(tradingMarkData)
                
    # ----------------------------------------------------------------------
    # 生成Plot对象
    def generatePlot(self, name):
        """
        name:Plot联动时的名称
        """
        plot = pg.PlotItem(viewBox = CustomViewBox(self), name=name, axisItems={'bottom': self.datetimeAxis})
        plot.setMenuEnabled(False)
        plot.setClipToView(True)
        plot.hideAxis('left')
        plot.showAxis('right')
        plot.setDownsampling(mode='peak')
        plot.setRange(xRange=(0, 1), yRange=(0, 1))
        plot.getAxis('right').setWidth(60)
        plot.getAxis('right').setStyle(tickFont=QtGui.QFont("Roman times", 10, QtGui.QFont.Bold))
        plot.getAxis('right').setPen(color=(255, 255, 255, 255), width=0.8)
        plot.showGrid(True, True)
        plot.hideButtons()
        return plot
    
    # ----------------------------------------------------------------------
    # 显示界面
    def draw(self):
        self.crosshair.init()
        self.resignData()

        self.currentX = self.minCount // 2
        minX = 0
        maxX = self.maxCount
        for plotBox in self.plotBoxList:
            plotBox.plot.setLimits(xMin = minX, xMax = maxX)  
            if plotBox.candlestick is not None:
                plotBox.candlestick.draw(minX, maxX)
            if plotBox.tradingMark is not None: 
                plotBox.tradingMark.draw(plotBox, minX, maxX)            
            for curve in plotBox.curves:
                curve.draw(plotBox, minX, maxX)
                
        self.refresh()
       
    # ----------------------------------------------------------------------
    # 刷新子图的显示范围
    def refresh(self):
        """
        以currentX为中心，显示minCount范围的图形
        """
        minX = max(0, self.currentX - self.minCount // 2)
        maxX = self.currentX + self.minCount // 2
        for plotBox in self.plotBoxList:
            plotBox.plot.setRange(xRange=(minX, maxX))
        
    # ----------------------------------------------------------------------
    # 更新数据，用于Y坐标自适应
    def resignData(self):
        def viewXRangeChanged(data, lowColume, highColume, self):
            vRange = self.viewRange()
            minX = max(0, int(vRange[0][0]))
            maxX = max(0, int(vRange[0][1]))
            maxX = min(maxX, len(data))
            if len(data) > 0 and maxX > minX:
                minY = min(data[minX:maxX][lowColume])
                maxY = max(data[minX:maxX][highColume])
                if minY and maxY:
                    self.setRange(yRange=(minY, maxY))
            else:
                self.setRange(yRange=(0, 1))
                
        for plotBox in self.plotBoxList:
            view = plotBox.plot.getViewBox()
            if plotBox.candlestick is not None:
                view.sigXRangeChanged.connect(ft.partial(viewXRangeChanged, plotBox.candlestick.data, 'low', 'high'))
            for curve in plotBox.curves:
                view.sigXRangeChanged.connect(ft.partial(viewXRangeChanged, curve.data, curve.data.columns[0], curve.data.columns[0]))
        
    # ----------------------------------------------------------------------
    # 重载方法dragMoveEvent(self,event),即拖动事件方法
    def paintEvent(self, event):
        for plotBox in self.plotBoxList:
            if plotBox.plotName == 'MainPlot':
                view = plotBox.plot.getViewBox()
                vRange = view.viewRange()
    
    # ----------------------------------------------------------------------
    # 重载方法keyPressEvent(self,event),即按键按下事件方法
    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Up:
            self.onUp()
        elif event.key() == QtCore.Qt.Key_Down:
            self.onDown()
        elif event.key() == QtCore.Qt.Key_Left:
            self.onKeyLeft()
        elif event.key() == QtCore.Qt.Key_Right:
            self.onKeyRight()

    # ----------------------------------------------------------------------
    # 重载方法mousePressEvent(self,event),即鼠标点击事件方法
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.RightButton:
            self.onRClick(event.pos())
        elif event.button() == QtCore.Qt.LeftButton:
            self.onLClick(event.pos())

    # ----------------------------------------------------------------------
    # 重载方法mouseReleaseEvent(self,event),即鼠标点击事件方法
    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.RightButton:
            self.onRRelease(event.pos())
        elif event.button() == QtCore.Qt.LeftButton:
            self.onLRelease(event.pos())
        self.releaseMouse()

    # ----------------------------------------------------------------------
    # 重载方法wheelEvent(self,event),即滚轮事件方法
    def wheelEvent(self, event):
        # 鼠标向上滚动
        if event.angleDelta().y() > 0:
            self.onUp()
        # 鼠标向下滚动
        else:
            self.onDown()
        
    # ----------------------------------------------------------------------
    # 键盘向下键点击（鼠标滑轮向下移动）事件
    def onDown(self):
        """放大显示区间"""
        self.minCount = min(self.maxCount, int(self.minCount * 1.2))
        self.refresh()
        
        x = int(self.crosshair.x)
        x = max(x, self.currentX - self.minCount // 2)
        x = min(x, self.currentX + self.minCount // 2)
        x = int(min(x,self.maxCount-1))
        y = self.mainData.loc[x,'close']
        self.crosshair.signal.emit((x, y))

    # ----------------------------------------------------------------------
    # 键盘向上键点击（鼠标滑轮向上移动）事件
    def onUp(self):
        """缩小显示区间"""
        self.minCount = max(20, int(self.minCount / 1.2))  # 最小显示20条k线
        self.refresh()
        
        x = int(self.crosshair.x)
        x = max(x, self.currentX - self.minCount // 2)
        x = min(x, self.currentX + self.minCount // 2)
        x = int(min(x,self.maxCount-1))

        y = self.mainData.loc[x,'close']
        self.crosshair.signal.emit((x, y))

    # ----------------------------------------------------------------------
    # 键盘向左键点击事件
    def onKeyLeft(self):
        """
        光标向左移动
        """
        if int(self.crosshair.x) > 1:
            x = int(self.crosshair.x) - 1
            y = self.mainData.loc[x,'close']
            if x <= self.currentX - self.minCount // 2 and self.currentX > 1:
                self.currentX = self.currentX -1
                self.refresh()
            self.crosshair.signal.emit((x, y))

    # ----------------------------------------------------------------------
    # 键盘向右键点击事件
    def onKeyRight(self):
        """
        光标向右移动
        """        
        if int(self.crosshair.x) < self.maxCount - 1:
            x = int(self.crosshair.x) + 1
            y = self.mainData.loc[x,'close']
            if x >= self.currentX + self.minCount // 2:
                self.currentX = self.currentX +1
                self.refresh()
            self.crosshair.signal.emit((x, y))

    # ----------------------------------------------------------------------
    # 鼠标左键单击事件
    def onLClick(self, pos):
        pass

    # ----------------------------------------------------------------------
    # 鼠标右键单击事件
    def onRClick(self, pos):
        pass

    # ----------------------------------------------------------------------
    # 鼠标左键释放事件
    def onLRelease(self, pos):
        pass

    # ----------------------------------------------------------------------
    # 鼠标右键释放事件
    def onRRelease(self, pos):
        pass
    
########################################################################
# 十字光标
########################################################################
class Crosshair(QtCore.QObject):
    """
    此类给Chart添加十字光标功能
    """
    signal = pg.QtCore.pyqtSignal(type(tuple([])))
    #----------------------------------------------------------------------
    def __init__(self, widget, chart):
        super(Crosshair, self).__init__()
        self.chart = chart # Chart

        self.x = 0 # 光标所在的 x 轴坐标位置
        self.y = 0 # 光标所在的 y 轴坐标位置
        
        self.proxy = pg.SignalProxy(widget.scene().sigMouseMoved, rateLimit=60, slot=self.mouseMove)        
        self.signal.connect(self.update)        
   
    #----------------------------------------------------------------------
    # 光标初始化
    def init(self):
        self.yLabels = {} # y值标签（光标显示）
        self.verticalLines = {} # 垂直线
        self.horizontalLines = {} # 水平线
        self.showHorizontalLines = {} # 是否显示水平线，默认不显示
        for plotBox in self.chart.plotBoxList:
            yLabel = pg.TextItem('',anchor=(1,1))
            yLabel.setZValue(2)
            self.yLabels[plotBox.plotName] = yLabel 
            plotBox.plot.addItem(yLabel)

            verticalLine = pg.InfiniteLine(angle=90, movable=False)
            verticalLine.setPos(0)
            self.verticalLines[plotBox.plotName] = verticalLine 
            plotBox.plot.addItem(verticalLine)
            
            horizontalLine = pg.InfiniteLine(angle=0, movable=False)
            horizontalLine.setPos(0)
            self.horizontalLines[plotBox.plotName] = horizontalLine 
            plotBox.plot.addItem(horizontalLine)
            
            self.showHorizontalLines[plotBox.plotName] = False 
            
        # x值标签，用于光标显示，在最后一个Plot中添加dateLabel
        self.dateLabel = pg.TextItem('',anchor=(1,0)) 
        self.dateLabel.setZValue(2)
        self.chart.plotBoxList[-1].plot.addItem(self.dateLabel, ignoreBounds=True) # 添加dateItem    
        
    #----------------------------------------------------------------------
    # 鼠标移动回调
    def mouseMove(self, event):
        pos = event[0] # 光标位置
        for plotBox in self.chart.plotBoxList:
            self.showHorizontalLines[plotBox.plotName] = False
            if plotBox.plot.sceneBoundingRect().contains(pos):
                self.showHorizontalLines[plotBox.plotName] = True
                # 位置关系切换
                mousePoint = plotBox.plot.vb.mapSceneToView(pos)
                self.moveTo(mousePoint.x(), mousePoint.y())
                
    #----------------------------------------------------------------------
    def update(self, pos):
        x, y = pos
        x, y = (self.x, self.y) if x is None else (x, y)
        self.moveTo(x, y)

    #----------------------------------------------------------------------
    def moveTo(self, x, y):
        x, y = (self.x, self.y) if x is None else (x, y)
        if not x or not y:
            return
        # 修正x的值
        x = int(round(x))
        if x >= self.chart.maxCount:
            x = self.chart.maxCount -1
        if x <= 0:
            x = 1
            
        self.x = x
        self.y = y
        self.drawCrosshair(x,y)
        self.drawLabel(x) 

    #----------------------------------------------------------------------
    # 显示光标以及光标上的数据
    def drawCrosshair(self,x,y):
        # 显示横向光标yLabel
        for plotBox in self.chart.plotBoxList:
            self.verticalLines[plotBox.plotName].setPos(x)
            rect = plotBox.plot.sceneBoundingRect()
            if self.showHorizontalLines[plotBox.plotName]:
                self.horizontalLines[plotBox.plotName].setPos(y)
                
                rightAxisWidth = plotBox.plot.getAxis('right').width()
                topRight = plotBox.plot.vb.mapSceneToView(QtCore.QPointF(rect.right() - rightAxisWidth, rect.top()))
                self.yLabels[plotBox.plotName].setHtml(
                    """
                    <div style="text-align: right;">
                        <span style="color: yellow; font-size: 12px;">%s</span>
                    </div>
                    """%(str(round(y,plotBox.precision)))
                )   
                self.yLabels[plotBox.plotName].setPos(topRight.x(),y)                
            else:
                topLeft = plotBox.plot.vb.mapSceneToView(QtCore.QPointF(rect.left(), rect.top()))
                self.horizontalLines[plotBox.plotName].setPos(topLeft.y() + abs(topLeft.y()))
                
                topRight = plotBox.plot.vb.mapSceneToView(QtCore.QPointF(rect.right(),rect.top()))
                self.yLabels[plotBox.plotName].setPos(topRight.x(), topRight.y() + abs(topRight.y()))                
        
        # 显示纵向光标DateLabel
        self.dateLabel.setHtml(
            """
            <div style="text-align: center">
                <span style="color: yellow; font-size: 12px;">%s</span>\
            </div>
            """%(self.chart.mainData.loc[x,'datetime'])
        )
        plot = self.chart.plotBoxList[-1].plot
        itemHeight = self.dateLabel.boundingRect().height()
        bottomAxisHeight = plot.getAxis('bottom').height()
        rect = plot.sceneBoundingRect()
        bottomRight = plot.vb.mapSceneToView(QtCore.QPointF(rect.width(), rect.bottom() - bottomAxisHeight - itemHeight))
       
        # 修改对称方式防止遮挡
        if x > self.chart.currentX:
            self.dateLabel.anchor = pg.Point((1,0))
        else:
            self.dateLabel.anchor = pg.Point((0,0))
        self.dateLabel.setPos(x,bottomRight.y())

    #----------------------------------------------------------------------
    # 显示Label的详细信息
    def drawLabel(self, x):       
        for plotBox in self.chart.plotBoxList:          
            if plotBox.candlestick is not None:
                self.drawCandlesttickLabel(plotBox, x)   
            if plotBox.tradingMark is not None:
                self.drawTradingMarkLabel(plotBox, x)            
            if len(plotBox.curves) > 0:
                self.drawCurveLabel(plotBox, x)
                
    #----------------------------------------------------------------------
    # 显示Candlesttick的详细信息
    def drawCandlesttickLabel(self, plotBox, x):
        """
        # CandlesttickLabel, 在左上角显示
        """
        data = plotBox.candlestick.data
        datetimeText = data.loc[x,'datetime']
        dateText = datetimeText[:10]
        timeText = datetimeText[11:]        
        openPrice = data.loc[x,'open']
        closePrice = data.loc[x,'close']
        lowPrice = data.loc[x,'low']
        highPrice = data.loc[x,'high']
        volume = data.loc[x,'volume']
        spread = data.loc[x,'spread']
        preClosePrice = data.loc[x-1,'close']

        # 和上一个收盘价比较，决定字符颜色
        openColor = 'red' if openPrice  > preClosePrice else 'green'
        closeColor= 'red' if closePrice > preClosePrice else 'green'
        highColor = 'red' if highPrice  > preClosePrice else 'green'
        lowColor  = 'red' if lowPrice   > preClosePrice else 'green'
        
        candlestickLabel = plotBox.candlestick.label
        plotBox.plot.addItem(candlestickLabel, ignoreBounds=True) 
        html = """
            <div style="text-align: center; background-color:#000;height:auto ">
                <span style="color: white;  font-size: 12px;">日期</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
        """% (dateText)
        if len(timeText) > 0:
            html = html +"""
                <span style="color: white;  font-size: 12px;">时间</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
            """%(timeText)
        html = html +"""
                <span style="color: white;  font-size: 12px;">开盘</span><br>
                <span style="color: %s;     font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">最高</span><br>
                <span style="color: %s;     font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">最低</span><br>
                <span style="color: %s;     font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">收盘</span><br>
                <span style="color: %s;     font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">成交量</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">价差</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
            </div>
            """% (openColor,str(openPrice),highColor,str(highPrice),lowColor,str(lowPrice),
                  closeColor,str(closePrice),str(volume),str(spread))
        candlestickLabel.setHtml(html)
        leftWidth = plotBox.plot.getAxis('left').width()
        rect = plotBox.plot.sceneBoundingRect()
        topLeft = plotBox.plot.vb.mapSceneToView(QtCore.QPointF(rect.left() + leftWidth, rect.top() + 1))
        candlestickLabel.setPos(topLeft.x(), topLeft.y()) 
 
    #----------------------------------------------------------------------
    # 显示TradingMarkLabel的详细信息
    def drawTradingMarkLabel(self, plotBox, x):
        """
        # TradingMarkLabel, 随光标左右显示
        """
        label = plotBox.tradingMark.label
        plotBox.plot.addItem(label, ignoreBounds=True) 
        data = plotBox.tradingMark.data
        if x not in data.index:
            label.setHtml('')
            return        
        datetimeText = data.loc[x,'datetime']
        dateText = datetimeText[:10]
        timeText = datetimeText[11:] 
        coverCode = data.loc[x,'cover_code']
        coverBuySell = '买入平仓' if data.loc[x,'cover_buy_sell'] == 'BUY' else '卖出平仓'
        coverVolume = data.loc[x,'cover_volume']        
        coverPrice = data.loc[x,'cover_price']
        openCode = data.loc[x,'open_code']
        openBuySell = '买入开仓' if data.loc[x,'open_buy_sell'] == 'BUY' else '卖出开仓'
        openVolume = data.loc[x,'open_volume']        
        openPrice = data.loc[x,'open_price']          
        
        html = """
            <div style="text-align: center; background-color:#000;height:auto ">
                <span style="color: white;  font-size: 12px;">日期</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
        """%(dateText) 
        
        if len(timeText) > 0:
            html = html +"""
                <span style="color: white;  font-size: 12px;">时间</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
            """%(timeText)
        
        if coverCode is not None:    
            html = html +"""
                <span style="color: white;  font-size: 12px;">平仓代码</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">方向</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">价格</span><br>
                <span style="color: white;  font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">数量</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
            </div>
            """% (coverCode,coverBuySell,str(coverPrice),str(coverVolume))
        
        if openCode is not None:    
            html = html +"""
                <span style="color: white;  font-size: 12px;">开仓代码</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">方向</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">价格</span><br>
                <span style="color: white;  font-size: 12px;">%s</span><br>
                <span style="color: white;  font-size: 12px;">数量</span><br>
                <span style="color: yellow; font-size: 12px;">%s</span><br>
            </div>
            """% (openCode,openBuySell,str(openPrice),str(openVolume))  
            
        label.setHtml(html)
        rect = plotBox.plot.sceneBoundingRect()
        center = plotBox.plot.vb.mapSceneToView(rect.center())
        if x > center.x():
            x = x - 3 # 光标左边显示
        else:
            x = x + 1 # 光标右边显示
        label.setPos(x, center.y()) 
                
    #----------------------------------------------------------------------
    # 显示Curve的详细信息
    def drawCurveLabel(self, plotBox, x):
        """
        # CurveLabel, 在右上角显示
        """        
        # 确定右上角位置   
        rightWidth = plotBox.plot.getAxis('right').width()
        rect = plotBox.plot.sceneBoundingRect()                  
        for curve in plotBox.curves:
            plotBox.plot.addItem(curve.label, ignoreBounds=True)
            curve.label.setHtml(
                """
                <div style="text-align: right">
                    <span style="color: rgb%s; font-size: 12px;">%s:%s</span>
                </div>
                """% (curve.color,curve.name, str(round(curve.data.loc[x,curve.data.columns[0]],plotBox.precision)))
            )
            topRight = plotBox.plot.vb.mapSceneToView(QtCore.QPointF(rect.right() - rightWidth, rect.top())) 
            curve.label.setPos(topRight.x(),topRight.y()) 
            rightWidth = rightWidth + curve.label.boundingRect().width()
            
    #----------------------------------------------------------------------    
    
########################################################################
# 鼠标功能支持
########################################################################
class CustomViewBox(pg.ViewBox):
    """
    实现鼠标的右击功能和拖拽功能
    """
    # ----------------------------------------------------------------------
    def __init__(self, chart, *args, **kwds):
        pg.ViewBox.__init__(self, *args, **kwds)
        self.chart = chart

    # ----------------------------------------------------------------------
    # 鼠标点击事件
    def mouseClickEvent(self, event):
        if event.button() == QtCore.Qt.RightButton: # 鼠标右击
            self.autoRange()

    # ----------------------------------------------------------------------
    # 鼠标左击事件，重载方法mousePressEvent(self,event),即鼠标点击事件方法
    def mousePressEvent(self, event):
        pg.ViewBox.mousePressEvent(self, event)

    # ----------------------------------------------------------------------
    # 鼠标拖动事件，重载方法mouseDragEvent(self,event),即拖动事件方法
    def mouseDragEvent(self, event, axis = None):
        off = (event.pos() - event.lastPos()).x() * self.chart.minCount * 2 / self.sceneBoundingRect().width()
        
        self.chart.currentX = self.chart.currentX - int(off)
        self.chart.currentX = max(self.chart.currentX, self.chart.minCount)
        
        pg.ViewBox.mouseDragEvent(self, event, axis)
        
    # ----------------------------------------------------------------------
    # 重载方法resizeEvent(self, event)
    def resizeEvent(self, event):
        self.linkedXChanged()
        self.linkedYChanged()
        self.updateAutoRange()
        self.updateViewRange()
        self._matrixNeedsUpdate = True
        self.sigStateChanged.emit(self)
        self.background.setRect(self.rect())
        self.sigResized.emit(self)
        
########################################################################
# 时间序列（横坐标）
########################################################################
class DatetimeAxis(pg.AxisItem):
    # ----------------------------------------------------------------------
    def __init__(self, xSeries, *args, **kwargs):
        """
        xSeries: Series, value为datetime，字符型，格式：yyyy-mm-dd HH:MM:SS，
                 索引从0开始，与datetime一一对应
        """
        pg.AxisItem.__init__(self, *args, **kwargs)
        self.setPen(color=(255, 255, 255, 255), width=0.8)
        self.setStyle(tickFont=QtGui.QFont("Roman times", 10, QtGui.QFont.Bold), autoExpandTextSpace=True)
        self.minVal = xSeries.index[0]
        self.maxVal = xSeries.index[-1]
        self.x_values = xSeries.index # 横坐标序号，用于各个Plot相关联
        self.x_strings = xSeries # 横坐标值，用于显示        
            
    # ----------------------------------------------------------------------
    # 将原始横坐标转换为时间字符串,第一个坐标包含日期
    def tickStrings(self, values, scale, spacing):
        strings = []
        for x_value in values:
            x_value = int(x_value * scale)
            if x_value in self.x_values:
                x_string = self.x_strings[x_value]
            else:
                x_string = ""
            strings.append(x_string)
        return strings  


########################################################################
# 蜡烛图
########################################################################
class Candlestick(pg.GraphicsObject):
    # ----------------------------------------------------------------------
    def __init__(self, data):
        pg.GraphicsObject.__init__(self)
        
        self.minLow = 1e10 # 蜡烛图中的最小值
        self.maxHigh = 0 # 蜡烛图中的最大值
        self.pictures = [] # 所有蜡烛图列表
        
        self.data = copy.deepcopy(data)
        
        # 标签在Plot的左上角显示
        self.label = pg.TextItem('')
        self.label.border = pg.mkPen(color=(230, 255, 0, 255), width = 1.0) 
        
    # ----------------------------------------------------------------------
    # 生成蜡烛图对象
    def draw(self, minX, maxX):
        """
        
        """
        data = self.data.loc[minX:maxX,:]
        # 画笔和画刷   
        bluePen = pg.mkPen(color = (0, 240, 240, 255), width = 0.4)
        blueBrush = pg.mkBrush((0, 240, 240, 255))
        redPen = pg.mkPen(color=(255, 60, 60, 255), width = 0.4)
        redBrush = pg.mkBrush((255, 60, 60, 255))
        redBrush.setStyle(QtCore.Qt.NoBrush)
        
        for start in data.index:
            row = data.loc[start]
            open, close, low, high = row.open, row.close, row.low, row.high
            if start >= len(self.pictures):
                self.minLow = min(self.minLow, low)
                self.maxHigh = max(self.maxHigh, high)
                
                # 下跌蓝色（实心）, 上涨红色（空心）
                picture = QtGui.QPicture()
                painter = QtGui.QPainter(picture)
                pen, brush, bottom, top = (bluePen, blueBrush, close, open) if open > close else (redPen, redBrush, open, close)
                painter.setPen(pen)
                painter.setBrush(brush)
                # 画上下影线
                if bottom > low: 
                    painter.drawLine(QtCore.QPointF(start, low), QtCore.QPointF(start, bottom)) # 下影线
                if high > top:
                    painter.drawLine(QtCore.QPointF(start, top), QtCore.QPointF(start, high)) # 上影线
                # 画K线方块
                painter.drawRect(QtCore.QRectF(start - 0.4, open, 0.4 * 2, close - open))
                painter.end()
                self.pictures.append(picture)

    # ----------------------------------------------------------------------
    # 自动重画，重载方法
    def paint(self, p, o, w):
        """
        p:PyQt5.QtGui.QPainter
        o:PyQt5.QtWidgets.QStyleOptionGraphicsItem
        w:PyQt5.QtWidgets.QWidget
        """
        rect = o.exposedRect
        xmin, xmax = (max(0, int(rect.left())), min(len(self.pictures), int(rect.right())))
        [p.drawPicture(0, 0, pic) for pic in self.pictures[xmin:xmax]]

    # ----------------------------------------------------------------------
    # 定义边界，重载方法
    def boundingRect(self):
        return QtCore.QRectF(0, self.minLow, len(self.pictures), (self.maxHigh - self.minLow))
    
########################################################################
# Curve类
########################################################################
class Curve():
    def __init__(self, name, data, color):
        self.name = name
        self.data = data
        self.color = color
        self.label = pg.TextItem(name,anchor=(1,0)) 
        self.label.setZValue(2)        
        
    def draw(self, plotBox, minX, maxX):
        item = plotBox.plot.plot(pen = self.color)
        item.setData(self.data[minX:maxX][self.data.columns[0]].values + [0])        

########################################################################
# TradingMark类
########################################################################
class TradingMark:
    def __init__(self, data):
        self.data = data 
        
        # 标签随光标显示
        self.label = pg.TextItem('')
        self.label.border = pg.mkPen(color=(230, 255, 0, 255), width = 1.0)         
        
    def draw(self, plotBox, minX, maxX):
        # 画买卖信号
        for i in self.data.index:
            trading = self.data.loc[i]
            if trading.cover_buy_sell == 'BUY':
                price = trading.cover_price + trading.spread
                arrow = pg.ArrowItem(pos=(i, price), angle=270, brush='y')
                
                plotBox.plot.addItem(arrow)
            elif trading.cover_buy_sell == 'SELL':
                price = trading.cover_price + trading.spread
                arrow = pg.ArrowItem(pos=(i, price), angle=270, brush='y')
                plotBox.plot.addItem(arrow)
                
            if trading.open_buy_sell == 'BUY':
                price = trading.open_price + trading.spread
                arrow = pg.ArrowItem(pos=(i, price), angle=90, brush='r')
                plotBox.plot.addItem(arrow)
            elif trading.open_buy_sell == 'SELL':
                price = trading.open_price + trading.spread
                arrow = pg.ArrowItem(pos=(i, price), angle=90, brush='r')
                plotBox.plot.addItem(arrow)                    
        
########################################################################
# PlotBox类
########################################################################
class PlotBox:
    """
    容纳Chart中Plot的对象与数据，一个Chart中至少包含一个或多个PlotBox
    PlotBox容纳的对象有 Candlestick（0个或1个）、Histogram（0个或1个）、Curve（0个或n个）
    每个Plot最多包括Candlestick、Histogram中一个，不能都包含。
    """
    #----------------------------------------------------------------------
    def __init__(self, plotName):
        self.plotName = plotName
        self.plot = None
        self.candlestick = None # 蜡烛图，MainPlot必须有且只有一个，其他Plot有0个或1个
        self.tradingMark = None
        self.curves = [] # 曲线图
        self.precision = None # 数据精度，默认小数位为0
        
    #----------------------------------------------------------------------
    def setPlot(self, plot):
        self.plot = plot

    #----------------------------------------------------------------------
    # 添加蜡烛图
    def addCandlestick(self, data):
        self.candlestick = Candlestick(data)
        self.plot.addItem(self.candlestick)
        # 计算精度
        self.precision = len(str(data.loc[0,'close']).split('.')[1])
        
    #----------------------------------------------------------------------
    # 添加交易标识
    def addTradingMark(self, data):   
        self.tradingMark = TradingMark(data)
        
    #----------------------------------------------------------------------
    # 添加曲线图
    def addCurve(self, name, data, color):
        curve = Curve(name, data, color)
        self.curves.append(curve)
        
        # 计算精度
        if self.precision is None:
            self.precision = len(str(data.loc[0, name]).split('.')[1])        
    
# ----------------------------------------------------------------------------------------------------     
if __name__ == '__main__':
    file = 'i_bar_15.csv'
    data = pd.read_csv(file)
    data.columns= ['datetime', 'symbol', "name", "minute", "end_datetime", "high", "open", "low", "close", "volume", "ff", "trading_date", "spread_sum"]
    data['openInterest'] = data['volume'] // 2
    data = data.sort_values(by = ['datetime'])
    data.index = range(len(data))
    
    app = QtWidgets.QApplication(sys.argv)
    mainData = data.loc[:,['datetime','open','high','low','close','volume']]
    chart = Chart(mainData, "K 线展示")
    
    # 给MainPlot添加内容
    chart.addCurve('MainPlot','Close',data.loc[:,['close']],(255,60,60)) # 红色
    #chart.addCurve('MainPlot','Open',data.loc[:,['open']],(0,240,240)) # 绿色
    file = 'i_trading.csv'
    tradingData = pd.read_csv(file, encoding= 'gb2312') 
    tradingData.index = tradingData.index * 5
    chart.addTradingMark('MainPlot',tradingData)
    
    ## 新增Plot，并添加内容
    #chart.addCurve('OpenInterestPlot','OpenInterest',data.loc[:,['openInterest']],(255,60,60))
    
    chart.draw()
    app.exec_()