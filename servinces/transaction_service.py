from datetime import datetime

class TransactionService:
    def __init__(self, db, TransactionModel):
        self.db = db
        self.TransactionModel = TransactionModel

    def create_transaction(self, type, amount, category, date, notes):
        try:
            date_obj = datetime.fromisoformat(date)
        except:
            date_obj = datetime.utcnow()

        t = self.TransactionModel(
            type=type,
            amount=float(amount),
            category=category,
            date=date_obj,
            notes=notes
        )

        self.db.session.add(t)
        self.db.session.commit()
        return t

    def delete_transaction(self, transaction):
        self.db.session.delete(transaction)
        self.db.session.commit()

    def calculate_totals(self, transactions):
        income = sum(t.amount for t in transactions if t.type == "income")
        expense = sum(t.amount for t in transactions if t.type == "expense")
        return {
            "income": income,
            "expense": expense,
            "balance": income - expense
        }
000