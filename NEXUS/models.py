from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()

# ---- User Model ----
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

# ---- Board Model ----
class Board(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    lists = db.relationship('List', backref='board', cascade="all, delete")

# ---- List Model ----
class List(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    board_id = db.Column(db.Integer, db.ForeignKey('board.id'))
    cards = db.relationship('Card', backref='list', cascade="all, delete")

# ---- Card Model ----
class Card(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    position = db.Column(db.Integer)
    list_id = db.Column(db.Integer, db.ForeignKey('list.id'))

# ---- Card Model ----
class Card(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    description = db.Column(db.Text, nullable=True)
    position = db.Column(db.Integer)
    list_id = db.Column(db.Integer, db.ForeignKey('list.id'))
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    assignee_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    photo = db.Column(db.String(255), nullable=True, default='default_avatar.png')
    bio = db.Column(db.Text, nullable=True)  # 👈 Add bio field

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'position': self.position,
            'list_id': self.list_id,
            'creator_id': self.creator_id,
            'assignee_id': self.assignee_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }
