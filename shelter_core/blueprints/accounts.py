import re
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from shelter_core.entities import User
from shelter_core.extensions import database

accounts_bp = Blueprint('accounts', __name__)

EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')


@accounts_bp.route('/login', methods=['GET', 'POST'])
def signin():
    if current_user.is_authenticated:
        return redirect(url_for('catalog.home'))

    if request.method == 'POST':
        login_input = request.form.get('username', '').strip()
        secret_input = request.form.get('password', '')

        account = database.session.scalar(
            database.select(User).where(User.username == login_input)
        )
        if account is None or not account.verify_password(secret_input):
            flash('Неверное имя пользователя или пароль.', 'danger')
            return redirect(url_for('accounts.signin'))

        if not account.is_active:
            flash('Данная учётная запись заблокирована администратором.', 'danger')
            return redirect(url_for('accounts.signin'))

        login_user(account)
        return redirect(url_for('catalog.home'))

    return render_template('accounts/signin.html')


@accounts_bp.route('/logout')
def signout():
    logout_user()
    return redirect(url_for('catalog.home'))


@accounts_bp.route('/register', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('catalog.home'))

    if request.method == 'POST':
        login_val = request.form.get('username', '').strip()
        fio_val = request.form.get('full_name', '').strip()
        mail_val = request.form.get('email', '').strip()
        phone_val = request.form.get('phone', '').strip()
        addr_val = request.form.get('address', '').strip()
        pwd_val = request.form.get('password', '')

        if len(login_val) < 3 or len(fio_val) < 5:
            flash('Логин должен содержать минимум 3 символа, а ФИО — минимум 5.', 'danger')
            return redirect(url_for('accounts.signup'))

        if not EMAIL_PATTERN.match(mail_val):
            flash('Указан некорректный адрес электронной почты.', 'danger')
            return redirect(url_for('accounts.signup'))

        login_exists = database.session.scalar(
            database.select(User).where(User.username == login_val)
        )
        if login_exists:
            flash('Учётная запись с таким логином уже занята.', 'danger')
            return redirect(url_for('accounts.signup'))

        mail_exists = database.session.scalar(
            database.select(User).where(User.email == mail_val)
        )
        if mail_exists:
            flash('Указанный email уже используется в системе.', 'danger')
            return redirect(url_for('accounts.signup'))

        member = User(
            username=login_val,
            full_name=fio_val,
            email=mail_val,
            phone=phone_val,
            address=addr_val,
            role='adopter',
        )
        member.assign_password(pwd_val)
        database.session.add(member)
        database.session.commit()

        flash('Аккаунт успешно создан! Выполните вход в систему.', 'success')
        return redirect(url_for('accounts.signin'))

    return render_template('accounts/signup.html')
