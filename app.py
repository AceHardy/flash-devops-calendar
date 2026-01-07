import os
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, send_from_directory, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)

# --- CONFIGURATION ---
app.config['SECRET_KEY'] = 'devops-secret-key-change-me'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --- DECORATEUR ADMIN ---
def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            flash("Accès refusé : Réservé aux administrateurs.")
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# --- MODELES ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(20), default='user')
    events = db.relationship('Event', backref='author', lazy=True)

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    start = db.Column(db.DateTime, nullable=False)
    end = db.Column(db.DateTime, nullable=False)
    description = db.Column(db.Text)
    location = db.Column(db.String(100))
    filename = db.Column(db.String(255))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'start': self.start.isoformat(),
            'end': self.end.isoformat(),
            'location': self.location,
            'description': self.description,
            'filename': self.filename
        }

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- ROUTES AUTHENTIFICATION ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if User.query.filter_by(username=username).first():
            flash('Ce nom d\'utilisateur existe déjà.')
            return redirect(url_for('register'))
            
        role = 'admin' if User.query.count() == 0 else 'user'
        new_user = User(username=username, password_hash=generate_password_hash(password), role=role)
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for('dashboard'))
    return render_template('login.html', mode='register')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Identifiants incorrects.')
    return render_template('login.html', mode='login')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- ROUTES DASHBOARD / CALENDAR ---
@app.route('/')
@login_required
def dashboard():
    if current_user.role == 'admin':
        events = Event.query.order_by(Event.start).all()
        user_count = User.query.count()
    else:
        events = Event.query.filter_by(user_id=current_user.id).order_by(Event.start).all()
        user_count = 0
    upcoming = [e for e in events if e.end >= datetime.now()][:5]
    return render_template('dashboard.html', total_events=len(events), upcoming_events=upcoming, user_count=user_count)

@app.route('/calendar')
@login_required
def calendar_view():
    return render_template('calendar.html')

@app.route('/events')
@login_required
def list_events():
    if current_user.role == 'admin':
        events = Event.query.all()
    else:
        events = Event.query.filter_by(user_id=current_user.id).all()
    return jsonify([e.to_dict() for e in events])

@app.route('/add_event', methods=['POST'])
@login_required
def add_event():
    try:
        data = request.form
        file = request.files.get('file')
        filename = None
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S_")
            filename = timestamp + filename
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        new_event = Event(
            title=data['title'],
            start=datetime.fromisoformat(data['start']),
            end=datetime.fromisoformat(data['end']),
            description=data.get('description', ''),
            location=data.get('location', ''),
            filename=filename,
            user_id=current_user.id
        )
        db.session.add(new_event)
        db.session.commit()
        return redirect(url_for('calendar_view'))
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/delete_event/<int:event_id>', methods=['POST'])
@login_required
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.user_id != current_user.id and current_user.role != 'admin':
        return jsonify({'error': 'Non autorisé'}), 403
    if event.filename:
        try:
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], event.filename))
        except:
            pass
    db.session.delete(event)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# --- ROUTES ADMIN ---
@app.route('/admin/users')
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin_users.html', users=users)

@app.route('/admin/user/create', methods=['POST'])
@admin_required
def create_user_admin():
    username = request.form.get('username')
    password = request.form.get('password')
    role = request.form.get('role')
    if User.query.filter_by(username=username).first():
        flash("Utilisateur existant.")
        return redirect(url_for('admin_users'))
    new_user = User(username=username, password_hash=generate_password_hash(password), role=role)
    db.session.add(new_user)
    db.session.commit()
    flash("Utilisateur créé.")
    return redirect(url_for('admin_users'))

@app.route('/admin/user/edit/<int:user_id>', methods=['POST'])
@admin_required
def edit_user_admin(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("Impossible de modifier son propre rôle ici.")
        return redirect(url_for('admin_users'))
    user.role = request.form.get('role')
    db.session.commit()
    flash("Rôle mis à jour.")
    return redirect(url_for('admin_users'))

@app.route('/admin/user/delete/<int:user_id>', methods=['POST'])
@admin_required
def delete_user_admin(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("Impossible de se supprimer soi-même.")
        return redirect(url_for('admin_users'))
    Event.query.filter_by(user_id=user.id).delete()
    db.session.delete(user)
    db.session.commit()
    flash("Utilisateur supprimé.")
    return redirect(url_for('admin_users'))

# --- LANCEMENT ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
