from flask import Flask,render_template,redirect,url_for,flash,request,send_from_directory,abort
from flask_login import LoginManager,login_user,logout_user,login_required,current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash,check_password_hash
from sqlalchemy.exc import IntegrityError
from pathlib import Path
import os,secrets,json
from models import db,User
from forms import LoginForm,RegisterForm
from analysis import run
app=Flask(__name__); root=Path(app.root_path); instance=Path(app.instance_path); instance.mkdir(exist_ok=True)
key=instance/'secret.key'
if not key.exists(): key.write_text(secrets.token_hex(32))
app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or key.read_text(),SQLALCHEMY_DATABASE_URI='sqlite:///'+str(instance/'app.db'),MAX_CONTENT_LENGTH=20*1024*1024)
db.init_app(app); CSRFProtect(app); lm=LoginManager(app); lm.login_view='login'
with app.app_context(): db.create_all()
@lm.user_loader
def user_loader(uid): return db.session.get(User,int(uid))
@app.route('/')
def home(): return render_template('home.html')
@app.route('/about')
def about(): return render_template('about.html')
@app.route('/register',methods=['GET','POST'])
def register():
    form=RegisterForm()
    if form.validate_on_submit():
        try:
            db.session.add(User(email=form.email.data.strip().lower(),password=generate_password_hash(form.password.data))); db.session.commit(); flash('Account created. Please sign in.'); return redirect(url_for('login'))
        except IntegrityError: db.session.rollback(); flash('Email already registered.')
    return render_template('auth.html',form=form,title='Sign up')
@app.route('/login',methods=['GET','POST'])
def login():
    form=LoginForm()
    if form.validate_on_submit():
        u=User.query.filter_by(email=form.email.data.strip().lower()).first()
        if u and check_password_hash(u.password,form.password.data): login_user(u); return redirect(url_for('dashboard'))
        flash('Invalid email or password.')
    return render_template('auth.html',form=form,title='Sign in')
@app.post('/logout')
@login_required
def logout(): logout_user(); return render_template('signedout.html')
def folder():
    p=instance/str(current_user.id); p.mkdir(exist_ok=True); return p
@app.route('/dashboard',methods=['GET','POST'])
@login_required
def dashboard():
    p=folder(); result=None
    if request.method=='POST':
        try:
            f=request.files.get('dataset'); subset=request.form.get('subset','').strip()
            if not subset: raise ValueError('Enter the approved subset label.')
            if f and f.filename: f.save(p/'original.csv')
            result=run(p/'original.csv',p/'outputs',subset)
            (p/'metadata.json').write_text(json.dumps({k:request.form.get(k,'') for k in ['topic','title','source','units']}))
        except (ValueError,OSError,KeyError) as e: flash('Analysis failed: '+str(e))
    elif (p/'outputs/results.json').exists(): result=json.loads((p/'outputs/results.json').read_text())
    meta=json.loads((p/'metadata.json').read_text()) if (p/'metadata.json').exists() else {}
    return render_template('dashboard.html',r=result,meta=meta)
@app.route('/output/<name>')
@login_required
def output(name):
    if name not in ['histogram.png','boxplot.png','scatter.png','progression.html','running_mean.html','cleaned.csv','results.json']: abort(404)
    return send_from_directory(folder()/'outputs',name)
if __name__=='__main__': app.run()
