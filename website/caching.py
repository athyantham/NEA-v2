import requests
from . import create_app,db
import pandas as pd
from .models import Stock, CachedPrice
import timedelta, datetime
import yfinance as yf
import time

TIME_SERIES_DAILY = 'TIME_SERIES_DAILY'
TIME_SERIES_WEEKLY = 'TIME_SERIES_WEEKLY'
TIME_SERIES_MONTHLY = 'TIME_SERIES_MONTHLY'
OVERVIEW = 'OVERVIEW'

app = create_app()

API_KEY = "8FTCKCZNS3VF8113"


'''precache_list = ["BP.L","SHEL.L","HSBA.L","BARC.L","LLOY.L","NG.L","VOD.L","ULVR.L","GSK.L","AZN.L","DGE.L",
    "BA.L","BATS.L","RR.L","TSCO.L","SBRY.L","MKS.L","RIO.L","BHP.L","PRU.L"]'''
# changed from using LSE stocks to NYSE and NASDAQ as API had limited data on these, and
# NYSE and NASDAQ are more commonly traded

precache_list = ["AAPL","MSFT","GOOGL","AMZN", "NVDA","META","TSLA","JPM",
    "JNJ","V","WMT","PG","MA","HD","DIS","BAC","ADBE","NFLX","KO","PEP","COST",
    "MCD","INTC","AMD",] # Top 24 stocks for NYSE and NASDAQ, precaching to avoid lots of API calls when signing up
# and adding old transactions
indexes = ["^IXIC", "^NYA"]

meta_columns = ["Name", "Exchange","Currency","Sector","Industry"]

with app.app_context():

    # for symbol in precache_list:
    #     time.sleep(12)
    #     api_function = OVERVIEW
    #     url = f'https://www.alphavantage.co/query?function={api_function}&symbol={symbol}&apikey={API_KEY}'
    #     r = requests.get(url)
    #     data = r.json()
    #     status = r.status_code
        
    #     if status == 200:
    #         print(f"Retrieved: {status}")
    #         stock = Stock(
    #         symbol = data["Symbol"],
    #         company_name = data["Name"],
    #         exchange = data["Exchange"],
    #         currency = data["Currency"],
    #         sector = data["Sector"],
    #         industry = data["Industry"],
    #         )
    #         db.session.add(stock)
    #         db.session.commit() 



    # stocks = Stock.query.all()
    # for stock in stocks:
        
    #     end_date = datetime.datetime.now()
    #     start_date = end_date - datetime.timedelta(days=5*365)
    #     ticker = yf.Ticker(stock.symbol)
    #     df = ticker.history(start=start_date, end=end_date)

    #     for date,row in df.iterrows():

    #         existing = CachedPrice.query.filter_by(
    #             stock_id=stock.id,
    #             date=date.date()
    #         ).first()
            
    #         if existing:
    #             continue

    #         cp = CachedPrice(
    #             stock_id = stock.id,
    #             date = date.date(),
    #             open_price = row['Open'],
    #             high_price = row['High'],
    #             low_price = row['Low'],
    #             close_price = row['Close'],
    #             volume = row['Volume']
    #             )
    #         db.session.add(cp)
    #     db.session.commit() 
    #     print(f"stock: {stock.symbol} date:{date.date()}")

    # stock = Stock(
    #     symbol="^IXIC",
    #     company_name="NASDAQ Composite",
    #     exchange="NASDAQ",
    #     currency="USD",
    #     sector=None,
    #     industry=None
    # )
    # db.session.add(stock)
    # stock = Stock(
    #     symbol="^NYA",
    #     company_name="NYSE Index",
    #     exchange="NYSE",
    #     currency="USD",
    #     sector=None,
    #     industry=None
    # )
    # db.session.add(stock)
    # db.session.commit()
    
    for index in indexes:
        end_date = datetime.datetime.today().date()
        start_date = end_date - datetime.timedelta(days=365)
        start_date = start_date.strftime('%Y-%m-%d')
        end_date = end_date.strftime('%Y-%m-%d')
        index_frame = yf.download(index, start=start_date, end=end_date)
        index_stock = Stock.query.filter_by(symbol=index).first()
        for date,row in index_frame.iterrows():
            existing = CachedPrice.query.filter_by(
                stock_id=index_stock.id,
                date=date.date()
            ).first()

            if existing:
                continue
    
    # Convert to scalar values first, handle NaN properly
            try:
                if index == "^IXIC":
                    close_val = float(row[("Close", "^IXIC")]) if pd.notna(row[("Close", "^IXIC")]) else None
                    open_val = float(row[("Open", "^IXIC")]) if pd.notna(row[("Open", "^IXIC")]) else None
                    high_val = float(row[("High", "^IXIC")]) if pd.notna(row[("High", "^IXIC")]) else None
                    low_val = float(row[("Low", "^IXIC")]) if pd.notna(row[("Low", "^IXIC")]) else None
                    volume_val = int(row[("Volume", "^IXIC")]) if pd.notna(row[("Volume", "^IXIC")]) else None
                elif index == "^NYA":
                    close_val = float(row[("Close", "^NYA")]) if pd.notna(row[("Close", "^NYA")]) else None
                    open_val = float(row[("Open", "^NYA")]) if pd.notna(row[("Open", "^NYA")]) else None
                    high_val = float(row[("High", "^NYA")]) if pd.notna(row[("High", "^NYA")]) else None
                    low_val = float(row[("Low", "^NYA")]) if pd.notna(row[("Low", "^NYA")]) else None
                    volume_val = int(row[("Volume", "^NYA")]) if pd.notna(row[("Volume", "^NYA")]) else None
            except (ValueError, TypeError):
                continue  # Skip this row if conversion fails
            
            cp = CachedPrice(
                stock_id=index_stock.id,
                date=date.date(),
                open_price=open_val,
                high_price=high_val,
                low_price=low_val,
                close_price=close_val,
                volume=volume_val
            )
            db.session.add(cp)

        db.session.commit()
    
        




