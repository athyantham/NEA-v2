from flask import Blueprint, render_template, request, flash, redirect, url_for
import requests, datetime, timedelta
from . import db
from .models import Purchase, Stock, User, CachedPrice
import yfinance as yf
from flask_login import login_user, login_required, logout_user, current_user
from .stats import sma, stockStats, beta_coefficient, pieChart
from sqlalchemy import case
import time
import ast

API_KEY = "8FTCKCZNS3VF8113"

views = Blueprint('views',__name__)






@views.route('/')
@login_required
def dashboard():
    stocks = (
    db.session.query(Stock)
    .order_by(
        case(
            (Stock.symbol.startswith("^"), 0),
            else_=1
        ),
        Stock.symbol
    )
    .all())
    #print(stocks)
    stats_list=[]
    pie_data=[]
    pie_labels=[]
    for stock in stocks:
        today = datetime.datetime.today().date()
        if stock.last_updated.date() < today:
            stock.update_cached_prices(start_date=stock.last_updated.date(),end_date=today)
        if stock.symbol == "^NYA" or stock.symbol=="^IXIC":
            continue
        ticker=yf.Ticker(stock.symbol)
        print(stock.symbol)
        current_price = float(ticker.info['currentPrice'])
        purchases = Purchase.query.filter_by(user_id=current_user.id, stock_id=stock.id).order_by(Purchase.date.asc()).all()
        if not purchases:
            continue
        pie = pieChart(stock,purchases,current_price)
        pie_labels.append(pie[0])
        pie_data.append(pie[1])
        stock_dict = stockStats(purchases,current_price)
        beta = beta_coefficient(stock.symbol)
        #print(beta)
        stock_dict.update({"ticker":stock.symbol,"name":stock.company_name,"beta":beta,
                           "stock_id":stock.id})
        stats_list.append(stock_dict)
        

    return render_template("dashboard.html", stats_list=stats_list,user=current_user,
                           pie_data=pie_data,pie_labels=pie_labels)







@views.route('/transaction',methods=["GET","POST"])
@login_required
def transaction():
    if request.method == "POST":
        print("FORM DATA:", dict(request.form))
        print("METHOD:", request.method)
        transaction_type = request.form.get("transaction_type")
        ticker = request.form.get("ticker")
        quantity = request.form.get("quantity")
        shareprice = request.form.get("price_per_share")
        date = request.form.get("date")

        #print(request.form)

        if not transaction_type:
            flash("Please select transaction type.", category = "error")
            return redirect(request.url)

        if not quantity:
            flash("Please enter quantity.", category = "error")
            return redirect(request.url)
        else:
            quantity = float(quantity)
            if not quantity > 0.0001:
                flash("Invalid quantity.", category = "error")
                return redirect(request.url)

        

        if not ticker:
            flash("Please input ticker.", category = "error")
            return redirect(request.url)
        else: 
            ticker = ticker.strip("").upper()
            stock = Stock.query.filter_by(symbol=ticker).first()
            print(stock)
            if "." in ticker:
                flash("Only NYSE/NASDAQ stocks traded.", category = "error")
                return redirect(request.url)
            elif stock:
                pass

            else:
                api_function = "SYMBOL_SEARCH"
                url = f'https://www.alphavantage.co/query?function={api_function}&keywords={ticker}&apikey={API_KEY}'
                r = requests.get(url)
                data = r.json()
                data = data["bestMatches"]
                status = r.status_code

                valid_match = []
                for match in data:
                        if match["4. region"] == "United States" and match["8. currency"] == "USD":
                            valid_match.append(match)
                print(valid_match)

                if len(valid_match)>1:
                    flash("Please use a more specific ticker.", category = "error")
                    return redirect(request.url)
                elif len(valid_match) == 0:
                    flash("Symbol not found.", category = "error")
                    return redirect(request.url)
                else:
                    if not (valid_match[0]["1. symbol"] == ticker):
                        flash("Symbol not found.", category = "error")
                        return redirect(request.url)
    
                
        if not date:
            flash("Please enter date.", category="error")
            return redirect(request.url)
        else:
            try:
                date = datetime.datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                flash("Invalid date format.")
                return redirect(request.url)
        
            today = datetime.datetime.today().date()
            ten_years_ago = today - datetime.timedelta(days=10*365)

            if date > today:
                flash("Transaction date cannot be in the future.")
                return redirect(request.url)
            if date < ten_years_ago:
                flash("Transaction date cannot be older than 10 years.")
                return redirect(request.url)
        
        #if stock not already in stocks table, add
        #stock = Stock.query.filter_by(stock=ticker).first()
        if not stock:
            api_function = "OVERVIEW"
            url = f'https://www.alphavantage.co/query?function={api_function}&symbol={ticker}&apikey={API_KEY}'
            r = requests.get(url)
            data = r.json()
            status = r.status_code
        
            if status == 200:
                print(f"Retrieved: {status}")
                stock = Stock(
                symbol = data["Symbol"],
                company_name = data["Name"],
                exchange = data["Exchange"],
                currency = data["Currency"],
                sector = data["Sector"],
                industry = data["Industry"],
                )
                db.session.add(stock)
                db.session.commit() 

        stock_id = Stock.query.filter_by(symbol=ticker).first()
        if stock_id:
            end = datetime.datetime.now()
            start = end - datetime.timedelta(days=5*365)
            if stock_id:
                stock_id.update_cached_prices(start, end)
            else:
                flash("Stock not in DB.", category = "error")
                return redirect(request.url)
        if not shareprice:
            # get shareprice
            week = date - datetime.timedelta(days=7)
            closest_prices = CachedPrice.query.filter(CachedPrice.stock_id==stock_id.id,
                                                      CachedPrice.date.between(week,date)).order_by(CachedPrice.date.desc()).all()
            if len(closest_prices)>0:
                shareprice = closest_prices[0].close_price
            else:
                flash("Please enter shareprice.", category = "error")
                return redirect(request.url)
        else:
            shareprice = float(shareprice)
            if not shareprice >= 0:
                flash("Invalid share price.", category = "error")
                return redirect(request.url)
        stock_id = stock_id.id
        purchase = Purchase(stock_id=stock_id,quantity=quantity,price_per_share=shareprice,transaction_type=transaction_type,date=date, user_id=current_user.id)
        db.session.add(purchase)
        db.session.commit()
        flash("Transaction added.", category="success")

    return render_template("transaction.html", user=current_user)






@views.route("/visualisation",methods=["GET","POST"])
@login_required
def visualisation():
    labels = []
    values = []
    sma_vals = []
    sma_labels = []
    ticker = ""
    period = None
    if request.method == "POST":
        ticker = request.form.get("choose_stock")
        price_type = request.form.get("price_type")
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date")
        period = request.form.get("sma_period")

        if not ticker:
            flash("Please input ticker.", category = "error")
            return redirect(request.url)
        else: 
            ticker = ticker.strip("").upper()
        
        if price_type == "":
            flash("Please select price type.", category = "error")
            return redirect(request.url)
        
        if start_date == "":
            flash("Please select start date.", category = "error")
            return redirect(request.url)
        else:
            start_date = datetime.datetime.strptime(start_date, "%Y-%m-%d").date()
        
        if end_date == "":
            flash("Please select end date.", category = "error")
            return redirect(request.url)
        else:
            end_date = datetime.datetime.strptime(end_date, "%Y-%m-%d").date()

        stock_exists = Stock.query.filter_by(symbol=ticker).first()
        if not stock_exists:
            api_function = "OVERVIEW"
            url = f'https://www.alphavantage.co/query?function={api_function}&symbol={ticker}&apikey={API_KEY}'
            r = requests.get(url)
            data = r.json()
            status = r.status_code
        
            if status == 200:
                stock = Stock(
                symbol = data["Symbol"],
                company_name = data["Name"],
                exchange = data["Exchange"],
                currency = data["Currency"],
                sector = data["Sector"],
                industry = data["Industry"],
                )
                db.session.add(stock)
                db.session.commit() 

            stock_exists = Stock.query.filter_by(symbol=ticker).first()
            end = datetime.datetime.now()
            start = end - datetime.timedelta(days=5*365)
            if stock_exists:
                stock_exists.update_cached_prices(start, end)
            else:
                print("Stock not in DB.")
        
        stock_id = stock_exists.id
        
        prices = CachedPrice.query.filter(
                    CachedPrice.stock_id == stock_id,
                    CachedPrice.date.between(start_date, end_date)
                ).order_by(CachedPrice.date.asc()).all()
        
        price_list=[]
        #print(price_type)

        for row in prices:
            if price_type == "high_price":
                val = row.high_price

            elif price_type == "open_price":
                val = row.open_price

            elif price_type == "low_price":
                val = row.low_price

            elif price_type == "close_price":
                val = row.close_price

            price_tuple = (row.date,val)
            price_list.append(price_tuple)
        
        labels = [row[0].isoformat() for row in price_list]
        values = [row[1] for row in price_list]
        #print(labels)

        if period:
            period = int(period)
            data = sma(values,labels,period)
            sma_labels=data[0]
            sma_vals = data[1]
            

    return render_template("visualisation.html", labels=labels, values=values, user=current_user, 
                           sma_labels=sma_labels, sma_vals=sma_vals, stock=ticker, period=period)
        #export list of values for chart




@views.route("/transaction_history",methods=["GET","POST"])
@login_required
def transaction_history():
    stock_filter = request.args.get('stock_filter', type=int)
    #print(f" stock id {stock_filter}")
    try:
        stock_filter2 = request.form.get("filter")
        print(stock_filter2)
    except:
        stock_filter2 = ""
    
    if stock_filter2:
        purchases = Purchase.query.filter_by(user_id=current_user.id, stock_id=stock_filter2).order_by(Purchase.date.desc()).all()
    elif stock_filter:
        purchases = Purchase.query.filter_by(user_id=current_user.id, stock_id=stock_filter).order_by(Purchase.date.desc()).all()
    else:
        purchases = Purchase.query.filter_by(user_id=current_user.id).order_by(Purchase.date.desc()).all()
    stocks = []
    for stock in Purchase.query.filter_by(user_id=current_user.id).order_by(Purchase.date.desc()).all():
        stock1 = Stock.query.filter_by(id=stock.stock_id).first()
        if [stock1.symbol,stock1.id] not in stocks:
            stocks.append([stock1.symbol,stock1.id])
    #print(stocks[0])
    return render_template("transaction_history.html", purchases=purchases,user=current_user,stock=stock_filter,stocks=stocks)