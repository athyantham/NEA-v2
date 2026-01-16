def stockStats(purchases, current_price): # make sure purchase filtered by user and stock,  and current price loaded
    book_cost = 0
    avg_price = 0
    quantity = 0
    for purchase in purchases:
        if purchase.transaction_type == "BUY":
            book_cost+=(purchase.quantity*purchase.price_per_share)
            quantity+=purchase.quantity
            avg_price = book_cost/quantity
        elif purchase.transaction_type == "SELL":
            book_cost -= (purchase.quantity*avg_price)
            quantity-=purchase.quantity
            avg_price = book_cost/quantity
    current_value = quantity*current_price
    gain_loss = current_value-book_cost
    gain_loss_percent = (gain_loss/book_cost)*100

    return({"book_cost":book_cost,"current_value":current_value,"gain_loss":gain_loss,
            "gain_loss_percent":gain_loss_percent})



def sma(prices,dates,period):
    sma_vals = []
    sma_labels = dates
    
    for index in range(len(prices)):
        if index < period - 1:
            sma_vals.append(None)
            continue
        
        total = sum(prices[index - period + 1 : index + 1])
        avg = total / period
        sma_vals.append(avg)
    
    return [sma_labels, sma_vals]



def pe_ratio(symbol):
    import yfinance as yf
    import requests
    import pandas as pd

    API_KEY = "8ETCKZNS3VF8113"
    ratio = None

    ticker = yf.Ticker(symbol)
    financials = ticker.financials

    financials.index = financials.index.str.strip()
    financials.columns = pd.to_datetime(financials.columns)

    try:
        net_income = financials.loc["Net Income", financials.columns.max()]
    except (KeyError, IndexError):
        print("Net Income not found")
        return None

    api_function = "OVERVIEW"
    url = f"https://www.alphavantage.co/query?function={api_function}&symbol={symbol}&apikey={API_KEY}"
    r = requests.get(url)
    data = r.json()

    if r.status_code == 200 and "MarketCapitalization" in data:
        market_cap = float(data["MarketCapitalization"])
        ratio = round(market_cap / float(net_income), 2)

    return ratio


# r = pe_ratio("AAPL")
# print(r)

def beta_coefficient(symbol):

    from website.models import Stock, CachedPrice
    import numpy as np
    import datetime
    import yfinance as yf

    start_date = datetime.datetime.today().date()
    end_date = start_date - datetime.timedelta(days=365)
    stock = Stock.query.filter_by(symbol=symbol).first()
    if not stock:
        return None
    else:
        stock_prices = CachedPrice.query.filter(
                    CachedPrice.stock_id == stock.id,
                    CachedPrice.date.between(end_date, start_date)
                ).order_by(CachedPrice.date.asc()).all()
        #print(stock_prices)
    stock_returns=[]
    for x in range(1,len(stock_prices)-1):
        new = stock_prices[x]
        new_close = new.close_price
        old = stock_prices[x-1]
        old_close = old.close_price
        stock_return = ((new_close-old_close)/old_close)*100
        stock_returns.append(stock_return)
    #print(stock_returns)
    if stock.exchange == "NASDAQ":
        market_ticker = "^IXIC"
    elif stock.exchange == "NYSE":
        market_ticker = "^NYA"
    else:
        return None
    market = Stock.query.filter_by(symbol=market_ticker).first()
    market_indexes = CachedPrice.query.filter(
                    CachedPrice.stock_id == market.id,
                    CachedPrice.date.between(end_date, start_date)
                ).order_by(CachedPrice.date.asc()).all()
    #print(market_indexes[-1].date)
    #print(stock_prices[-1].date)
    mkt_returns=[]
    for x in range(1,len(market_indexes)-1):
        new = market_indexes[x].close_price
        old = market_indexes[x-1].close_price
        mkt_return = ((new-old)/old)*100
        mkt_returns.append(mkt_return)

    stock_avg = sum(stock_returns)/len(stock_returns)
    mkt_avg = sum(mkt_returns)/len(mkt_returns)
    #print(len(stock_prices),len(market_indexes))
    dev_product = 0
    mkt_sq_devs=[]
    
    for x in range(len(stock_returns)):
        stock_dev = stock_returns[x]-stock_avg
        mkt_dev = mkt_returns[x]-mkt_avg
        mkt_sq_devs.append(mkt_dev*mkt_dev)
        dev_product+=stock_dev*mkt_dev
    
    covariance = dev_product/(len(stock_returns)-1)
    variance = sum(mkt_sq_devs)/(len(mkt_returns)-1)
    beta = covariance/variance
    return beta
    
# b = beta_coefficient("AAPL")
# print(b)

def pieChart(stock,purchases,current_price):
    from website.models import Stock
    quantity = stock.currentQuantity()
    value = current_price*quantity
    return [stock.symbol,value]

def portfolioValues(current_user):
    import datetime
    from website.models import Purchase,Stock,CachedPrice
    purchases = Purchase.query.filter_by(user_id=current_user.id).order_by(Purchase.date.desc()).all()
    start_date = purchases[-1].date
    end_date = datetime.datetime.today().date()
    dates = CachedPrice.query.filter(CachedPrice.date.between(start_date,end_date)).order_by(CachedPrice.date.desc()).all()
    values = []
    stock_qt = {}
    for date in dates:
        transaction = purchases[0]
        if transaction.date == date:
            while transaction.date == date:
                if transaction.stock_id in stock_qt.keys():
                    cq = stock_qt[transaction.stock_id]
                else:
                    cq = 0

                if transaction.transaction_type == "BUY":
                    stock_qt.update({transaction.stock_id:cq+transaction.quantity})
                elif transaction.transaction_type == "SELL":
                    stock_qt.update({transaction.stock_id:cq-transaction.quantity})

                transaction = purchases[0]
            total=0
            for stock in stock_qt.keys():
                price = CachedPrice.query.filter_by(date=date,stock_id=stock).first().close_price
                total+=(price*stock_qt[stock])
            value=[date,total]
        else:
            value = [date,values[-1][1]]
        
        values.append(value)
