"""Учебное настольное приложение «Топонимика Коми».
Запуск: pip install -r requirements.txt; настройте переменные MYSQL_*; python app.py
Первый запуск после создания БД: python app.py --init-admin
"""
import os, sys, csv, hashlib, secrets, hmac, json, time, urllib.parse, urllib.request
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import mysql.connector

DB_CONFIG = dict(host=os.getenv('MYSQL_HOST','127.0.0.1'), port=int(os.getenv('MYSQL_PORT','3306')), user=os.getenv('MYSQL_USER','root'), password=os.getenv('MYSQL_PASSWORD',''), database=os.getenv('MYSQL_DATABASE','toponimika_komi'), charset='utf8mb4')

def conn(): return mysql.connector.connect(**DB_CONFIG)
def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 310000)
    return salt.hex() + '$' + derived.hex()
def verify_password(password, encoded):
    try:
        salt, expected = encoded.split('$',1)
        got = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 310000).hex()
        return hmac.compare_digest(got, expected)
    except Exception: return False

def init_admin():
    with conn() as db:
        cur=db.cursor()
        cur.execute("INSERT IGNORE INTO role(name) VALUES ('Пользователь'),('Администратор')")
        cur.execute("SELECT id FROM role WHERE name='Администратор'")
        rid=cur.fetchone()[0]
        cur.execute("SELECT id FROM user_account WHERE login='admin'")
        if not cur.fetchone():
            pw=os.getenv('ADMIN_PASSWORD')
            if not pw: pw=input('Задайте пароль администратора: ')
            cur.execute('INSERT INTO user_account(login,password_hash,role_id,is_active) VALUES (%s,%s,%s,1)',('admin',hash_password(pw),rid))
        db.commit();cur.close()
    print('Администратор создан/уже существует. Задайте MYSQL_* и запускайте приложение.')

class App:
 def __init__(self,root):
    self.root=root;self.root.title('Топонимика Коми');self.root.geometry('1100x700');self.user=None;self.role=None
    self.login_screen()
 def audit(self,action,entity=None,entity_id=None,details=''):
    if not self.user:return
    try:
      with conn() as db:
       c=db.cursor();c.execute('INSERT INTO audit_log(user_id,action,entity_name,entity_id,details) VALUES (%s,%s,%s,%s,%s)',(self.user,action,entity,entity_id,details[:500]));db.commit();c.close()
    except mysql.connector.Error as e: messagebox.showerror('Ошибка журнала',str(e))
 def clear(self):
    for w in self.root.winfo_children():w.destroy()
 def login_screen(self):
    self.clear();f=ttk.Frame(self.root,padding=40);f.pack(expand=True)
    ttk.Label(f,text='Топонимика Коми',font=('Arial',22,'bold')).grid(row=0,column=0,columnspan=2,pady=16)
    ttk.Label(f,text='Логин').grid(row=1,column=0,sticky='e',pady=6);self.login=ttk.Entry(f);self.login.grid(row=1,column=1)
    ttk.Label(f,text='Пароль').grid(row=2,column=0,sticky='e',pady=6);self.pw=ttk.Entry(f,show='*');self.pw.grid(row=2,column=1)
    ttk.Button(f,text='Войти',command=self.authenticate).grid(row=3,column=1,pady=12,sticky='e')
    ttk.Button(f,text='Продолжить как гость',command=self.guest).grid(row=4,column=1,sticky='e')
    self.pw.bind('<Return>',lambda e:self.authenticate())
 def authenticate(self):
    try:
     with conn() as db:
      c=db.cursor(dictionary=True);c.execute('SELECT u.id,u.password_hash,u.is_active,r.name role FROM user_account u JOIN role r ON r.id=u.role_id WHERE u.login=%s',(self.login.get().strip(),));u=c.fetchone();c.close()
     if not u or not u['is_active'] or not verify_password(self.pw.get(),u['password_hash']):messagebox.showerror('Вход','Неверный логин или пароль');return
     self.user=u['id'];self.role=u['role'];self.audit('login');self.main()
    except mysql.connector.Error as e:messagebox.showerror('Подключение к MySQL',str(e))
 def guest(self):self.user=None;self.role='Гость';self.main()
 def main(self):
    self.clear();bar=ttk.Frame(self.root,padding=8);bar.pack(fill='x');ttk.Label(bar,text=f'Топонимика Коми | {self.role}').pack(side='left')
    ttk.Button(bar,text='Выход',command=self.login_screen).pack(side='right')
    if self.role=='Администратор':ttk.Button(bar,text='Пользователи',command=self.users).pack(side='right',padx=4);ttk.Button(bar,text='Аудит',command=self.audit_view).pack(side='right',padx=4)
    tools=ttk.Frame(self.root,padding=8);tools.pack(fill='x');self.q=tk.StringVar();entry=ttk.Entry(tools,textvariable=self.q,width=32);entry.pack(side='left');entry.bind('<KeyRelease>',lambda e:self.load())
    self.dist=tk.StringVar();cb=ttk.Combobox(tools,textvariable=self.dist,width=22,values=['','Сыктывдинский','Усть-Куломский','Корткеросский']);cb.pack(side='left',padx=5);cb.bind('<<ComboboxSelected>>',lambda e:self.load())
    self.status=tk.StringVar();ttk.Combobox(tools,textvariable=self.status,width=18,values=['','На проверке','Подтвержден'],state='readonly').pack(side='left');
    for w in tools.winfo_children():
     if isinstance(w,ttk.Combobox):w.bind('<<ComboboxSelected>>',lambda e:self.load())
    ttk.Button(tools,text='Добавить',command=self.edit).pack(side='left',padx=4)
    ttk.Button(tools,text='Изменить',command=lambda:self.edit(self.selected())).pack(side='left')
    ttk.Button(tools,text='Удалить',command=self.delete).pack(side='left',padx=4)
    ttk.Button(tools,text='Импорт CSV',command=self.import_csv).pack(side='left')
    ttk.Button(tools,text='Экспорт CSV',command=self.export_csv).pack(side='left',padx=4)
    cols=('id','name','district','object_type','language','status');self.tree=ttk.Treeview(self.root,columns=cols,show='headings')
    labels=('ID','Название','Район','Тип объекта','Язык','Статус')
    for col,label in zip(cols,labels):self.tree.heading(col,text=label);self.tree.column(col,width=120)
    self.tree.pack(fill='both',expand=True,padx=10,pady=10);self.tree.bind('<Double-1>',lambda e:self.details())
    self.root.bind('<Control-f>',lambda e:entry.focus_set());self.load()
 def selected(self):
    s=self.tree.selection();return int(self.tree.item(s[0])['values'][0]) if s else None
 def load(self):
    if not hasattr(self,'tree'):return
    for x in self.tree.get_children():self.tree.delete(x)
    try:
     with conn() as db:
      c=db.cursor();q='SELECT t.id,t.name,COALESCE(d.name,\'\'),t.object_type,t.language,t.status FROM toponym t LEFT JOIN district d ON d.id=t.district_id WHERE t.deleted_at IS NULL AND (t.name LIKE %s OR EXISTS(SELECT 1 FROM toponym_name n WHERE n.toponym_id=t.id AND n.name LIKE %s))';args=[f'%{self.q.get()}%',f'%{self.q.get()}%']
      if self.dist.get():q+=' AND d.name=%s';args.append(self.dist.get())
      if self.status.get():q+=' AND t.status=%s';args.append(self.status.get())
      q+=' ORDER BY t.name LIMIT 500';c.execute(q,args)
      for row in c.fetchall():self.tree.insert('', 'end',values=row)
      c.close()
    except mysql.connector.Error as e:messagebox.showerror('Ошибка загрузки',str(e))
 def edit(self,record_id=None):
    if self.role=='Гость':messagebox.showwarning('Доступ','Войдите для изменения записей');return
    data={}
    if record_id:
     with conn() as db:
      c=db.cursor(dictionary=True);c.execute('SELECT t.*,d.name district FROM toponym t LEFT JOIN district d ON d.id=t.district_id WHERE t.id=%s',(record_id,));data=c.fetchone() or {};c.close()
    win=tk.Toplevel(self.root);win.title('Карточка топонима');win.geometry('520x570');frm=ttk.Frame(win,padding=16);frm.pack(fill='both',expand=True)
    fields=[('Название','name'),('Тип объекта','object_type'),('Район','district'),('Язык','language'),('Широта','latitude'),('Долгота','longitude'),('Значение и этимология','meaning'),('Источники, через точку с запятой','sources')];widgets={}
    for i,(label,key) in enumerate(fields):
     ttk.Label(frm,text=label).grid(row=i,column=0,sticky='w',pady=4);ent=ttk.Entry(frm,width=48);ent.grid(row=i,column=1,sticky='ew',pady=4);ent.insert(0,str(data.get(key) or ''));widgets[key]=ent
    ttk.Label(frm,text='Статус').grid(row=len(fields),column=0,sticky='w');status=ttk.Combobox(frm,values=['На проверке','Подтвержден'],state='readonly');status.set(data.get('status') or 'На проверке');status.grid(row=len(fields),column=1,sticky='ew')
    def save():
     v={k:w.get().strip() for k,w in widgets.items()};
     if not v['name'] or not v['object_type']:messagebox.showerror('Проверка','Название и тип объекта обязательны',parent=win);return
     try:
      lat=float(v['latitude']) if v['latitude'] else None;lon=float(v['longitude']) if v['longitude'] else None
      if lat is not None and not -90<=lat<=90 or lon is not None and not -180<=lon<=180:raise ValueError('Координаты вне допустимого диапазона')
      with conn() as db:
       c=db.cursor();district_id=None
       if v['district']:
        c.execute('INSERT INTO district(name) VALUES (%s) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)',(v['district'],));district_id=c.lastrowid
       if record_id:c.execute('UPDATE toponym SET name=%s,object_type=%s,district_id=%s,language=%s,latitude=%s,longitude=%s,status=%s,meaning=%s,updated_by=%s WHERE id=%s',(v['name'],v['object_type'],district_id,v['language'] or None,lat,lon,status.get(),v['meaning'] or None,self.user,record_id));tid=record_id;action='update'
       else:c.execute('INSERT INTO toponym(name,object_type,district_id,language,latitude,longitude,status,meaning,created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)',(v['name'],v['object_type'],district_id,v['language'] or None,lat,lon,status.get(),v['meaning'] or None,self.user));tid=c.lastrowid;action='create'
       if v['sources']:
        for title in [x.strip() for x in v['sources'].split(';') if x.strip()]:
         c.execute('INSERT INTO source(title) VALUES (%s) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)',(title,));sid=c.lastrowid;c.execute('INSERT IGNORE INTO toponym_source(toponym_id,source_id) VALUES (%s,%s)',(tid,sid))
       db.commit();c.close()
      self.audit(action,'toponym',tid);win.destroy();self.load();messagebox.showinfo('Сохранено','Карточка сохранена')
     except (ValueError,mysql.connector.Error) as e:messagebox.showerror('Ошибка сохранения',str(e),parent=win)
    ttk.Button(frm,text='Сохранить',command=save).grid(row=len(fields)+1,column=1,sticky='e',pady=12)
 def delete(self):
    tid=self.selected()
    if not tid:return
    if self.role not in ('Администратор',):messagebox.showwarning('Доступ','Удаление доступно администратору');return
    if messagebox.askyesno('Удаление','Пометить запись как удаленную?'):
     with conn() as db:c=db.cursor();c.execute('UPDATE toponym SET deleted_at=NOW() WHERE id=%s',(tid,));db.commit();c.close()
     self.audit('soft_delete','toponym',tid);self.load()
 def details(self):
    tid=self.selected()
    if tid:
     with conn() as db:
      c=db.cursor(dictionary=True);c.execute('SELECT t.*,d.name district FROM toponym t LEFT JOIN district d ON d.id=t.district_id WHERE t.id=%s',(tid,));r=c.fetchone();c.execute('SELECT s.title FROM source s JOIN toponym_source x ON x.source_id=s.id WHERE x.toponym_id=%s',(tid,));sources=', '.join(x['title'] for x in c.fetchall());c.close()
     messagebox.showinfo(r['name'],f"Район: {r['district']}\nТип: {r['object_type']}\nЯзык: {r['language']}\nКоординаты: {r['latitude']}, {r['longitude']}\nСтатус: {r['status']}\nЗначение: {r['meaning']}\nИсточники: {sources}")
     self.audit('read','toponym',tid)
 def import_csv(self):
    if self.role=='Гость':return messagebox.showwarning('Доступ','Войдите для импорта')
    path=filedialog.askopenfilename(filetypes=[('CSV','*.csv')]);
    if not path:return
    errors=[];inserted=0
    try:
     with open(path,encoding='utf-8-sig',newline='') as f:
      reader=csv.DictReader(f);required={'name','object_type'}
      if not required.issubset(set(reader.fieldnames or [])):raise ValueError('CSV должен содержать заголовки name и object_type')
      with conn() as db:
       c=db.cursor()
       for i,row in enumerate(reader,2):
        try:
         if not row.get('name','').strip() or not row.get('object_type','').strip():raise ValueError('не заполнено название или тип')
         lat=float(row['latitude']) if row.get('latitude') else None;lon=float(row['longitude']) if row.get('longitude') else None
         if lat is not None and not -90<=lat<=90 or lon is not None and not -180<=lon<=180:raise ValueError('недопустимые координаты')
         c.execute('INSERT INTO toponym(name,object_type,language,latitude,longitude,status,meaning,created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)',(row['name'].strip(),row['object_type'].strip(),row.get('language') or None,lat,lon,row.get('status') or 'На проверке',row.get('meaning') or None,self.user));inserted+=1
        except Exception as e:errors.append(f'Строка {i}: {e}')
       if errors:db.rollback();inserted=0
       else:db.commit()
       c.close()
     self.audit('import','toponym',None,f'inserted={inserted}; errors={len(errors)}');self.load();messagebox.showinfo('Импорт',f'Добавлено: {inserted}\nОшибок: {len(errors)}'+(('\n'+'\n'.join(errors[:12])) if errors else ''))
    except Exception as e:messagebox.showerror('Импорт',str(e))
 def export_csv(self):
    path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]);
    if not path:return
    with conn() as db:
     c=db.cursor();c.execute('SELECT t.name,COALESCE(d.name,\'\'),t.object_type,t.language,t.latitude,t.longitude,t.meaning,t.status FROM toponym t LEFT JOIN district d ON d.id=t.district_id WHERE t.deleted_at IS NULL AND t.name LIKE %s ORDER BY t.name',(f'%{self.q.get()}%',));rows=c.fetchall();c.close()
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
     w=csv.writer(f);w.writerow(['name','district','object_type','language','latitude','longitude','meaning','status']);w.writerows(rows)
    self.audit('export','toponym',None,path);messagebox.showinfo('Экспорт',f'Экспортировано записей: {len(rows)}')
 def users(self):
    w=tk.Toplevel(self.root);w.title('Учетные записи');t=ttk.Treeview(w,columns=('id','login','role','active'),show='headings');
    for x in ('id','login','role','active'):t.heading(x,text=x);t.pack(fill='both',expand=True)
    with conn() as db:c=db.cursor();c.execute('SELECT u.id,u.login,r.name,u.is_active FROM user_account u JOIN role r ON r.id=u.role_id');[t.insert('','end',values=r) for r in c.fetchall()];c.close()
 def audit_view(self):
    w=tk.Toplevel(self.root);w.title('Журнал аудита');t=ttk.Treeview(w,columns=('date','user','action','entity','id'),show='headings');
    for x in ('date','user','action','entity','id'):t.heading(x,text=x);t.pack(fill='both',expand=True)
    with conn() as db:c=db.cursor();c.execute('SELECT a.created_at,u.login,a.action,a.entity_name,a.entity_id FROM audit_log a LEFT JOIN user_account u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 300');[t.insert('','end',values=r) for r in c.fetchall()];c.close()

if __name__=='__main__':
 if '--init-admin' in sys.argv:init_admin()
 else:
  root=tk.Tk();App(root);root.mainloop()
