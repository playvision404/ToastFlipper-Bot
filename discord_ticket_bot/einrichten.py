"""Einrichtungsfenster für Bot, Server, Rollen und Ticket-Gründe."""
import json, os, subprocess, sys, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import tkinter as tk
from tkinter import ttk, messagebox
from settings import DATA, DEFAULT_REASONS, parse_reasons, read_env

DATA.mkdir(parents=True, exist_ok=True)
CONFIG = DATA / '.env'
SAVED = read_env(CONFIG)
APP_ID = '1577384452018143374'
root = tk.Tk(); root.title('Support-Ticket-Bot einrichten'); root.geometry('700x760')
frame=ttk.Frame(root,padding=18); frame.pack(fill='both',expand=True)
ttk.Label(frame,text='Support-Ticket-Bot',font=('Segoe UI',18,'bold')).pack(anchor='w')
ttk.Label(frame,text='Bot-Token (wird lokal gespeichert und nicht angezeigt)').pack(anchor='w',pady=(12,3))
token=tk.StringVar(value=SAVED.get('DISCORD_TOKEN','')); ttk.Entry(frame,textvariable=token,show='*').pack(fill='x')
status=tk.StringVar(value='Token eingeben, verbinden und Support-Rollen auswählen.')
ttk.Label(frame,text='Server').pack(anchor='w',pady=(12,3)); server=ttk.Combobox(frame,state='readonly'); server.pack(fill='x')
ttk.Label(frame,text='Support-Rollen (Strg für mehrere)').pack(anchor='w',pady=(10,3))
role_list=tk.Listbox(frame,selectmode=tk.EXTENDED,exportselection=False,height=9); role_list.pack(fill='x')
ttk.Label(frame,text='Ticket-Gründe (ein Grund pro Zeile, maximal 25)').pack(anchor='w',pady=(10,3))
reasons=tk.Text(frame,height=6); reasons.pack(fill='x'); reasons.insert('1.0','\n'.join(SAVED.get('TICKET_REASONS','|'.join(DEFAULT_REASONS)).split('|'))
 if 'TICKET_REASONS' in SAVED else '\n'.join(DEFAULT_REASONS))
guilds=[]; roles=[]; connected_token=''
def api(route):
 req=Request('https://discord.com/api/v10'+route,headers={'Authorization':'Bot '+token.get().strip(),'User-Agent':'SupportTicketBotSetup/1.0'})
 with urlopen(req,timeout=15) as response: return json.load(response)
def load_roles(event=None):
 global roles
 if server.current()<0:return
 try:
  role_list.delete(0,tk.END); g=guilds[server.current()]; roles=[r for r in api('/guilds/'+g['id']+'/roles') if r['id']!=g['id'] and not r.get('managed')]
  roles.sort(key=lambda r:r['position'],reverse=True)
  for r in roles: role_list.insert(tk.END,r['name'])
  old=set(SAVED.get('SELECTABLE_ROLE_IDS','').split(','))
  for i,r in enumerate(roles):
   if r['id'] in old: role_list.selection_set(i)
  status.set('Rollen geladen. Gründe und Auswahl prüfen, dann speichern und starten.')
 except Exception as e: status.set('Rollen konnten nicht geladen werden: '+str(e))
def connect():
 global guilds,connected_token
 try:
  if api('/users/@me')['id']!=APP_ID: raise ValueError('Token gehört nicht zu diesem Bot.')
  guilds=api('/users/@me/guilds'); server['values']=[g['name'] for g in guilds]
  if not guilds: raise ValueError('Bot ist auf keinem Server oder Token hat keinen Zugriff.')
  wanted=SAVED.get('GUILD_ID'); idx=next((i for i,g in enumerate(guilds) if g['id']==wanted),0); server.current(idx)
  connected_token=token.get().strip(); load_roles()
 except Exception as e: messagebox.showerror('Verbindung fehlgeschlagen',str(e))
def save_start():
 if not connected_token or token.get().strip()!=connected_token or server.current()<0:
  return messagebox.showinfo('Einrichtung','Bitte zuerst verbinden.')
 chosen=role_list.curselection()
 try: rs=parse_reasons(reasons.get('1.0','end').replace('\n','|'))
 except ValueError as e:return messagebox.showerror('Ticket-Gründe',str(e))
 if not chosen:return messagebox.showerror('Support-Rollen','Bitte mindestens eine Rolle wählen.')
 cfg={'DISCORD_TOKEN':connected_token,'SELECTABLE_ROLE_IDS':','.join(roles[i]['id'] for i in chosen),
      'GUILD_ID':guilds[server.current()]['id'],'TICKET_CATEGORY_ID':SAVED.get('TICKET_CATEGORY_ID',''),
      'TICKET_REASONS':'|'.join(rs)}
 CONFIG.write_text('\n'.join(f'{k}={v}' for k,v in cfg.items())+'\n',encoding='utf-8')
 env=os.environ.copy(); env['TICKET_CONFIG_FILE']=str(CONFIG)
 with (DATA/'bot.log').open('a',encoding='utf-8') as log:
  p=subprocess.Popen([sys.executable,'-u',str(Path(__file__).with_name('bot.py'))],env=env,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 (DATA/'bot.pid').write_text(str(p.pid),encoding='ascii'); status.set('Bot startet; Verbindung zu Discord wird geprüft …'); root.update()
 def check(n=0):
  info={}
  try: info=json.loads((DATA/'status.json').read_text(encoding='utf-8'))
  except (OSError,ValueError): pass
  if info.get('pid')==p.pid and info.get('state')=='online': status.set('Bot ist online und bereit! /ticket-panel in Discord verwenden.'); token.set(''); return
  if p.poll() is not None: status.set('Start fehlgeschlagen. Details stehen in %LOCALAPPDATA%\\SupportTicketBot\\bot.log.'); return
  if n>15: status.set('Start dauert länger. Logdatei prüfen; der Bot-Prozess läuft noch.'); return
  root.after(1000,lambda:check(n+1))
 check()
server.bind('<<ComboboxSelected>>',load_roles)
buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=8)
ttk.Button(buttons,text='Verbinden / Server laden',command=connect).pack(side='left')
ttk.Button(buttons,text='Speichern und starten',command=save_start).pack(side='right')
ttk.Label(frame,textvariable=status,wraplength=650).pack(anchor='w',pady=8)
root.mainloop()
