
import json
import os

import numpy as np
import pandas as pd

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    jsonify,
    send_file
)

from sklearn.cluster import KMeans
from datetime import datetime

from models import db, Transaction, init_db, to_dict


app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pfm.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)


# TRANSACTION CATEGORIES
CATEGORIES = [
    'Salary',
    'Business',
    'Allowance',
    'Food',
    'Transport',
    'Rent',
    'Shopping',
    'Utilities',
    'Medical',
    'Entertainment',
    'Education',
    'Other'
]


# HOME / DASHBOARD
@app.route('/')
def index():

    transactions = Transaction.query.order_by(
        Transaction.date.desc()
    ).all()

    totals = {
        'income': 0.0,
        'expense': 0.0,
        'balance': 0.0
    }

    for t in transactions:

        if t.type == 'income':
            totals['income'] += t.amount

        elif t.type == 'expense':
            totals['expense'] += t.amount

    totals['balance'] = totals['income'] - totals['expense']

    return render_template(
        'index.html',
        transactions=transactions,
        totals=totals,
        categories=CATEGORIES
    )


# ADD TRANSACTION
@app.route('/add', methods=['POST'])
def add_transaction():

    data = request.form

    try:

        amount = float(data.get('amount') or 0)

        category = (
            data.get('category')
            or data.get('category_id')
            or 'Other'
        )

        transaction_date = datetime.fromisoformat(
            data.get('date')
        )

        t = Transaction(
            type=data.get('type'),
            amount=amount,
            category=category,
            date=transaction_date,
            notes=data.get('notes')
        )

        db.session.add(t)
        db.session.commit()

    except Exception as e:

        db.session.rollback()

        return f"Error adding transaction: {str(e)}", 400

    return redirect(url_for('index'))


# DELETE TRANSACTION
@app.route('/delete/<int:tid>', methods=['POST'])
def delete_transaction(tid):

    t = Transaction.query.get_or_404(tid)

    db.session.delete(t)
    db.session.commit()

    return redirect(url_for('index'))


# TRANSACTION API
@app.route('/api/transactions')
def api_transactions():

    transactions = Transaction.query.order_by(
        Transaction.date.desc()
    ).all()

    return jsonify([
        to_dict(t) for t in transactions
    ])


# EXPORT TRANSACTIONS TO CSV
@app.route('/export')
def export_csv():

    transactions = Transaction.query.order_by(
        Transaction.date.desc()
    ).all()

    df = pd.DataFrame([
        to_dict(t) for t in transactions
    ])

    path = 'transactions_export.csv'

    df.to_csv(path, index=False)

    return send_file(path, as_attachment=True)


# ANALYTICS
@app.route('/analytics')
def analytics():

    transactions = Transaction.query.order_by(
        Transaction.date.asc()
    ).all()

    df = pd.DataFrame([
        to_dict(t) for t in transactions
    ])

    if df.empty:
        return "No data available. Add some transactions first."

    df['date'] = pd.to_datetime(df['date'])

    df['month'] = (
        df['date']
        .dt.to_period('M')
        .dt.to_timestamp()
    )

    df['day'] = df['date'].dt.day

    df['amount'] = pd.to_numeric(
        df['amount'],
        errors='coerce'
    ).fillna(0)

    # MONTHLY EXPENSE SUMMARY
    monthly = (
        df[df['type'] == 'expense']
        .groupby('month')['amount']
        .sum()
        .sort_index()
    )

    monthly_labels = [
        d.strftime('%Y-%m')
        for d in monthly.index.to_pydatetime()
    ]

    monthly_values = monthly.values.tolist()

    # THREE-MONTH ROLLING AVERAGE
    rolling = monthly.rolling(
        window=3,
        min_periods=1
    ).mean().tolist()

    # NEXT MONTH PREDICTION
    next_pred = rolling[-1] if rolling else 0

    # CATEGORY SUMMARY
    cat_summary = df.groupby('category')['amount'].sum()

    cat_labels = cat_summary.index.tolist()

    cat_values = cat_summary.values.tolist()

    # K-MEANS CLUSTERING
    cluster_df = df[['amount', 'day']].copy()

    cluster_df['amount_norm'] = (
        cluster_df['amount'] /
        (cluster_df['amount'].max() or 1)
    )

    X = cluster_df[['amount_norm', 'day']].values

    if len(X) >= 3:

        kmeans = KMeans(
            n_clusters=3,
            random_state=42,
            n_init=10
        ).fit(X)

        clusters = kmeans.labels_.tolist()

    else:

        clusters = [0] * len(X)

    scatter = [
        {
            'x': df.iloc[i]['date'].timestamp(),
            'y': float(df.iloc[i]['amount']),
            'cluster': int(clusters[i])
        }
        for i in range(len(df))
    ]

    # OUTLIER DETECTION USING IQR
    q1 = df['amount'].quantile(0.25)

    q3 = df['amount'].quantile(0.75)

    iqr = q3 - q1

    lower = q1 - 1.5 * iqr

    upper = q3 + 1.5 * iqr

    outliers = df[
        (df['amount'] < lower) |
        (df['amount'] > upper)
    ]

    outlier_list = outliers.to_dict('records')

    # ANALYTICS PAYLOAD
    payload = {

        'monthly': {
            'labels': monthly_labels,
            'values': monthly_values,
            'rolling': rolling,
            'prediction': next_pred
        },

        'category': {
            'labels': cat_labels,
            'values': cat_values
        },

        'scatter': scatter,

        'outliers': outlier_list
    }

    return render_template(
        'analytics.html',
        payload=json.dumps(payload)
    )


# INITIALIZE DATABASE AND START APPLICATION
if __name__ == '__main__':

    with app.app_context():

        if not os.path.exists('pfm.db'):
            init_db()

    app.run(debug=True)
