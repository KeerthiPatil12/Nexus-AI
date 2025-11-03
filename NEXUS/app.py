import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
from config import Config
from flask_socketio import SocketIO, join_room, leave_room, emit

# ------------------ APP & DB SETUP ------------------
app = Flask(__name__)
app.config.from_object(Config)

# Profile picture settings
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*")
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# ------------------ MANY-TO-MANY TABLE ------------------
board_collaborators = db.Table(
    'board_collaborators',
    db.Column('board_id', db.Integer, db.ForeignKey('board.id', ondelete="CASCADE"), primary_key=True),
    db.Column('user_id', db.Integer, db.ForeignKey('users.id', ondelete="CASCADE"), primary_key=True)
)


# ------------------ MODELS ------------------
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    photo = db.Column(db.String(255), nullable=True, default='default_avatar.png')
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    boards = db.relationship('Board', backref='owner', lazy=True, cascade="all, delete")


class Board(db.Model):
    __tablename__ = 'board'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete="CASCADE"), nullable=False)
    lists = db.relationship('List', backref='board', cascade="all, delete", lazy=True)
    collaborators = db.relationship('User', secondary=board_collaborators, backref='shared_boards', lazy='subquery')


class List(db.Model):
    __tablename__ = 'list'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    board_id = db.Column(db.Integer, db.ForeignKey('board.id', ondelete="CASCADE"), nullable=False)
    cards = db.relationship('Card', backref='list', cascade="all, delete", lazy=True, order_by="Card.position")


class Card(db.Model):
    __tablename__ = 'card'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    position = db.Column(db.Integer, default=0)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    list_id = db.Column(db.Integer, db.ForeignKey('list.id', ondelete="CASCADE"), nullable=False)


# ------------------ LOGIN MANAGEMENT ------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ------------------ UTILITY FUNCTION ------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ------------------ PROFILE ------------------
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        # Handle photo upload
        file = request.files.get('photo')
        if file and file.filename != '':
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                current_user.photo = filename
                db.session.commit()
                flash('✅ Profile photo updated!')
            else:
                flash('❌ Invalid file type (use png, jpg, jpeg, gif).')
                return redirect(request.url)

        # Handle bio update
        bio = request.form.get('bio')
        if bio is not None:
            current_user.bio = bio
            db.session.commit()
            flash('✅ Bio updated!')

        # Handle username update
        new_username = request.form.get('username')
        if new_username and new_username != current_user.username:
            if User.query.filter_by(username=new_username).first():
                flash('❌ Username already taken.')
            else:
                current_user.username = new_username
                db.session.commit()
                flash('✅ Username updated!')

    return render_template('profile.html', user=current_user)


@app.route('/delete_photo', methods=['POST'])
@login_required
def delete_photo():
    if current_user.photo and current_user.photo != 'default_avatar.png':
        # Optionally delete file from disk
        photo_path = os.path.join(app.config['UPLOAD_FOLDER'], current_user.photo)
        if os.path.exists(photo_path):
            os.remove(photo_path)
        current_user.photo = 'default_avatar.png'
        db.session.commit()
        flash('✅ Profile photo deleted!')
    else:
        flash('❌ No photo to delete.')
    return redirect(url_for('profile'))


# ------------------ AUTH ------------------
@app.route('/')
def home():
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        uname = request.form['username']
        pwd = request.form['password']

        if User.query.filter_by(username=uname).first():
            flash('Username already exists!')
            return redirect(url_for('register'))

        new_user = User(username=uname, password=generate_password_hash(pwd))
        db.session.add(new_user)
        db.session.commit()
        flash('✅ Registration successful! Please log in.')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        uname = request.form['username']
        pwd = request.form['password']
        user = User.query.filter_by(username=uname).first()

        if user and check_password_hash(user.password, pwd):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid username or password.')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.')
    return redirect(url_for('login'))


# ------------------ DASHBOARD ------------------
@app.route('/dashboard')
@login_required
def dashboard():
    owned = Board.query.filter_by(user_id=current_user.id).all()
    shared = current_user.shared_boards
    boards = owned + shared
    return render_template('dashboard.html', boards=boards, user=current_user)


@app.route('/create_board', methods=['POST'])
@login_required
def create_board():
    name = request.form['board_name']
    new_board = Board(name=name, user_id=current_user.id)
    db.session.add(new_board)
    db.session.commit()
    flash('✅ Board created!')
    return redirect(url_for('dashboard'))


# ------------------ NEW: UPDATE & DELETE BOARD ------------------
@app.route('/update_board/<int:board_id>', methods=['POST'])
@login_required
def update_board(board_id):
    board = Board.query.get_or_404(board_id)
    if board.owner != current_user:
        flash("❌ You don't have permission to edit this board.")
        return redirect(url_for('dashboard'))
    board.name = request.form['board_name']
    db.session.commit()
    flash('✅ Board updated successfully!')
    return redirect(url_for('dashboard'))


@app.route('/delete_board/<int:board_id>', methods=['POST'])
@login_required
def delete_board(board_id):
    board = Board.query.get_or_404(board_id)
    if board.owner != current_user:
        flash("❌ You don't have permission to delete this board.")
        return redirect(url_for('dashboard'))
    db.session.delete(board)
    db.session.commit()
    flash('🗑️ Board deleted successfully!')
    return redirect(url_for('dashboard'))


# ------------------ BOARD VIEW ------------------
@app.route('/board/<int:board_id>')
@login_required
def view_board(board_id):
    board = Board.query.get_or_404(board_id)
    lists = List.query.filter_by(board_id=board_id).all()
    return render_template('board.html', board=board, lists=lists)


# ------------------ LIST CRUD ------------------
@app.route('/add_list/<int:board_id>', methods=['POST'])
@login_required
def add_list(board_id):
    new_list = List(name=request.form['list_name'], board_id=board_id)
    db.session.add(new_list)
    db.session.commit()
    socketio.emit('refresh_board', {'board_id': board_id})

    return redirect(url_for('view_board', board_id=board_id))


@app.route('/update_list/<int:list_id>', methods=['POST'])
@login_required
def update_list(list_id):
    lst = List.query.get_or_404(list_id)
    lst.name = request.form['list_name']
    db.session.commit()
    socketio.emit('refresh_board', {'board_id': lst.board_id})
    return redirect(url_for('view_board', board_id=lst.board_id))


@app.route('/delete_list/<int:list_id>', methods=['POST'])
@login_required
def delete_list(list_id):
    lst = List.query.get_or_404(list_id)
    board_id = lst.board_id
    db.session.delete(lst)
    db.session.commit()
    socketio.emit('refresh_board', {'board_id': board_id})
    return redirect(url_for('view_board', board_id=board_id))


# ------------------ CARD CRUD ------------------
@app.route('/add_card/<int:list_id>', methods=['POST'])
@login_required
def add_card(list_id):
    title = request.form['card_title']
    desc = request.form.get('card_description')
    new_card = Card(title=title, description=desc, list_id=list_id)
    db.session.add(new_card)
    db.session.commit()
    socketio.emit('refresh_board', {'board_id': new_card.list.board_id})
    return redirect(url_for('view_board', board_id=new_card.list.board_id))


@app.route('/update_card/<int:card_id>', methods=['POST'])
@login_required
def update_card(card_id):
    card = Card.query.get_or_404(card_id)
    card.title = request.form['card_title']
    card.description = request.form.get('card_description')
    db.session.commit()
    socketio.emit('refresh_board', {'board_id': card.list.board_id})
    return redirect(url_for('view_board', board_id=card.list.board_id))


@app.route('/delete_card/<int:card_id>', methods=['POST'])
@login_required
def delete_card(card_id):
    card = Card.query.get_or_404(card_id)
    board_id = card.list.board_id
    db.session.delete(card)
    db.session.commit()
    socketio.emit('refresh_board', {'board_id': board_id})
    return redirect(url_for('view_board', board_id=board_id))


# ------------------ MOVE CARD (Drag & Drop) ------------------
@app.route('/move_card/<int:card_id>/<int:new_list_id>', methods=['POST'])
@login_required
def move_card(card_id, new_list_id):
    card = Card.query.get_or_404(card_id)
    card.list_id = new_list_id
    card.position = request.json.get('new_position', 0)
    db.session.commit()
    socketio.emit('card_moved', {'board_id': card.list.board_id})
    return jsonify(success=True)


# ------------------ COLLABORATORS ------------------
@app.route('/add_collaborator/<int:board_id>', methods=['POST'])
@login_required
def add_collaborator(board_id):
    username = request.form['username']
    user = User.query.filter_by(username=username).first()
    board = Board.query.get_or_404(board_id)
    if user:
        if user not in board.collaborators:
            board.collaborators.append(user)
            db.session.commit()
            socketio.emit('refresh_board', {'board_id': board_id})

            flash(f'✅ {username} added as collaborator!')
        else:
            flash('⚠️ User is already a collaborator.')
    else:
        flash('❌ User not found.')
    return redirect(url_for('view_board', board_id=board_id))


# ------------------ SOCKET.IO EVENTS ------------------
@socketio.on('join_board')
def handle_join(data):
    join_room(str(data['board_id']))


@socketio.on('leave_board')
def handle_leave(data):
    leave_room(str(data['board_id']))


# ------------------ RUN APP ------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("✅ Database ready with board collaboration + profile photos.")
    socketio.run(app, debug=True)
