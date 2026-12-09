import re
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, current_user
from app import db
from app.auth import bp
from app.models import User

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = db.session.scalar(db.select(User).where(User.username == username))
        if user is None or not user.check_password(password):
            flash('Неверное имя пользователя или пароль.', 'danger')
            return redirect(url_for('auth.login'))
        if not user.is_active:
            flash('Учётная запись заблокирована администратором.', 'danger')
            return redirect(url_for('auth.login'))
        login_user(user)
        return redirect(url_for('main.index'))
    return render_template('auth/login.html')

@bp.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('main.index'))

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        password = request.form.get('password', '')

        if len(username) < 3 or len(full_name) < 5:
            flash('Проверьте корректность логина (от 3 символов) и ФИО.', 'danger')
            return redirect(url_for('auth.register'))
        if not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', email):
            flash('Некорректный формат электронной почты.', 'danger')
            return redirect(url_for('auth.register'))

        if db.session.scalar(db.select(User).where(User.username == username)):
            flash('Пользователь с таким логином уже существует.', 'danger')
            return redirect(url_for('auth.register'))
        if db.session.scalar(db.select(User).where(User.email == email)):
            flash('Этот email уже зарегистрирован в системе.', 'danger')
            return redirect(url_for('auth.register'))

        new_user = User(
            username=username,
            full_name=full_name,
            email=email,
            phone=phone,
            address=address,
            role='adopter'
        )
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        flash('Регистрация успешно завершена! Теперь вы можете войти в систему.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html')
