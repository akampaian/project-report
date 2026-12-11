from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Category(db.Model):
    __tablename__ = 'category'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    # relationship: one category -> many budgets, many transactions (backref)
    budgets = db.relationship('Budget', backref='category', lazy=True)
    transactions = db.relationship('Transaction', backref='category_obj', lazy=True)

class Budget(db.Model):
    __tablename__ = 'budget'
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    # optionally: month/year for recurring budgets (not implemented now)

class Transaction(db.Model):
    __tablename__ = 'transaction'
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(10), nullable=False)  # income or expense
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False)  # keep textual category for backward compat
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)  # new FK
    date = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.String(200), nullable=True)

def init_db():
    from app import app
    with app.app_context():
        db.create_all()

        # seed categories if empty
        if Category.query.count() == 0:
            default_cats = ['Salary','Groceries','Transport','Utilities','Entertainment','Health','Other']
            for name in default_cats:
                db.session.add(Category(name=name))
            db.session.commit()

        # seed a sample budget for Groceries (if none)
        grocery = Category.query.filter_by(name='Groceries').first()
        if grocery:
            if Budget.query.filter_by(category_id=grocery.id).count() == 0:
                db.session.add(Budget(category_id=grocery.id, amount=300.0))
                db.session.commit()

        # seed transactions if none exist
        if Transaction.query.count() == 0:
            sample = [
                Transaction(type='income', amount=1200.0, category='Salary', category_id=Category.query.filter_by(name='Salary').first().id),
                Transaction(type='expense', amount=200.0, category='Groceries', category_id=grocery.id),
                Transaction(type='expense', amount=50.0, category='Transport', category_id=Category.query.filter_by(name='Transport').first().id),
            ]
            db.session.bulk_save_objects(sample)
            db.session.commit()

def to_dict(t):
    return {
        'id': t.id,
        'type': t.type,
        'amount': t.amount,
        'category': t.category,
        'category_id': t.category_id,
        'date': t.date.isoformat(),
        'notes': t.notes
    }
