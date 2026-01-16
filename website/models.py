from . import db
from flask_login import UserMixin
from sqlalchemy.sql import func


class Stock(db.Model):
    __tablename__ = 'stocks'

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(20), unique=True, nullable=False)
    company_name = db.Column(db.String(200))
    exchange = db.Column(db.String(200))
    currency = db.Column(db.String(200))
    sector = db.Column(db.String(200))
    industry = db.Column(db.String(200))

    purchases = db.relationship('Purchase', backref='stock', lazy=True)
    cached_prices = db.relationship('CachedPrice', backref='stock', lazy=True)

    last_updated = db.Column(db.DateTime(timezone=True), server_default=func.now())

    def currentQuantity(self):
        from website.models import Purchase
        purchases = Purchase.query.filter_by(stock_id=self.id)
        total = 0
        for purchase in purchases:
            if purchase.transaction_type=="BUY":
                total+=purchase.quantity
            elif purchase.transaction_type=="SELL":
                total-=purchase.quantity
        return total


    def update_cached_prices(self, start_date, end_date):
        import yfinance as yf
        import pandas as pd
        
        ticker = yf.Ticker(self.symbol)
        if self.symbol == "^IXIC" or self.symbol == "^NYA":
            df = yf.download(self.symbol, start=start_date, end=end_date)
        else:
            df = ticker.history(start=start_date, end=end_date)
        for date, row in df.iterrows():
            existing = CachedPrice.query.filter_by(
                stock_id=self.id,
                date=date.date()
            ).first()
            
            if existing:
                continue
            #     existing.open_price = row['Open']
            #     existing.close_price = row['Close']
            #     existing.high_price = row['High']
            #     existing.low_price = row['Low']
            #     existing.volume = row['Volume']
            else:
                if self.symbol == "^IXIC" or self.symbol == "^NYA":
                    try:
                        close_val = float(row[("Close", self.symbol)]) if pd.notna(row[("Close", self.symbol)]) else None
                        open_val = float(row[("Open", self.symbol)]) if pd.notna(row[("Open", self.symbol)]) else None
                        high_val = float(row[("High", self.symbol)]) if pd.notna(row[("High", self.symbol)]) else None
                        low_val = float(row[("Low", self.symbol)]) if pd.notna(row[("Low", self.symbol)]) else None
                        volume_val = int(row[("Volume", self.symbol)]) if pd.notna(row[("Volume", self.symbol)]) else None
                    except (ValueError, TypeError):
                        continue  # Skip this row if conversion fails
                    cp = CachedPrice(
                    stock_id=self.id,
                    date=date.date(),
                    open_price=open_val,
                    high_price=high_val,
                    low_price=low_val,
                    close_price=close_val,
                    volume=volume_val
                )
                    db.session.add(cp)
                else:
                    cp = CachedPrice(
                        stock_id=self.id,
                        date=date.date(),
                        open_price=row['Open'],
                        close_price=row['Close'],
                        high_price=row['High'],
                        low_price=row['Low'],
                        volume=row['Volume']
                    )
                    db.session.add(cp)
        
        self.last_updated = func.now()
        db.session.commit()


class User(db.Model, UserMixin):

    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    first_name = db.Column(db.String(150))

    purchases = db.relationship('Purchase', backref='user', lazy=True)



class Purchase(db.Model):

    __tablename__ = 'purchases'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    stock_id = db.Column(db.Integer, db.ForeignKey('stocks.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    price_per_share = db.Column(db.Float, nullable=False)
    transaction_type = db.Column(db.String(10), nullable=False)  
    date = db.Column(db.DateTime(timezone=True), server_default=func.now())


class CachedPrice(db.Model):
    __tablename__ = 'cached_prices'

    id = db.Column(db.Integer, primary_key=True)

    stock_id = db.Column(db.Integer, db.ForeignKey('stocks.id'), nullable=False)

    date = db.Column(db.Date, nullable=False)
    open_price = db.Column(db.Float)
    close_price = db.Column(db.Float)
    high_price = db.Column(db.Float)
    low_price = db.Column(db.Float)
    volume = db.Column(db.BigInteger)

    __table_args__ = (
        db.UniqueConstraint('stock_id', 'date', name='unique_stock_date'),
    )