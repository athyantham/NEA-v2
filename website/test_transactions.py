from .models import Purchase, Stock, CachedPrice
from . import create_app,db
import pandas as pd
import datetime

app = create_app()

with app.app_context():
    df = pd.read_csv("website/portfolio_transactions.csv")
    #print(df.to_string())

    for _,row in df.iterrows():
        date = datetime.datetime.strptime(row["Transaction Date"], "%Y-%m-%d").date()
        stock_id = Stock.query.filter_by(symbol = row["Stock"]).first().id
        print(date)
        print(stock_id)
        close_price = CachedPrice.query.filter_by(date=date,stock_id=stock_id).first().close_price
        purchase = Purchase(user_id=1,
                            stock_id=stock_id,
                            quantity=row["Quantity"],
                            price_per_share=close_price,
                            transaction_type=row["Transaction Type"],
                            date=date)
        db.session.add(purchase)
    db.session.commit() 