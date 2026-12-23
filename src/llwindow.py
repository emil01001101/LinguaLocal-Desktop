import sys,json,sqlite3,threading,time
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QPlainTextEdit,QTabWidget,QCheckBox,QListWidget,QSystemTrayIcon,QStyle,QMenu,QMessageBox,QTableWidget,QTableWidgetItem,QAbstractItemView,QHeaderView)
from PySide6.QtGui import QKeySequence,QShortcut,QTextCursor,QIcon,QPixmap,QPainter,QColor,QFont
from PySide6.QtCore import Qt,Signal,QTimer,QEvent
import llengine as E
import llbench as B
LANG=['Spanish (Spain)','English (UK)','English (US)','Catalan (Catalonia)','Romanian','Same language']
TONES=['Natural','Polite','Rephrase','Professional','Formal','Friendly / WhatsApp','Direct','Diplomatic','Firm but polite','Empathetic','Preserve original']
LOCAL=('info','bench','quality','score','delete')     # work in Diagnostics that needs no message
COLUMNS=['Model','Disk','Correct','Spanish','English','Catalan','Romanian','Seconds / message','Slowest','Load']

def box(parent,vertical=False):
    lay=QVBoxLayout() if vertical else QHBoxLayout()
    lay.setSpacing(9);parent.addLayout(lay);return lay
def button(parent,name,fn,primary=False):
    b=QPushButton(name);b.clicked.connect(lambda:fn())
    if primary:b.setObjectName('primary')
    parent.addWidget(b);return b
def select(parent,items):
    c=QComboBox();c.addItems(items);parent.addWidget(c);return c
def field(parent,label,hint='',weight=1):
    parent.addWidget(QLabel(label))
    t=QPlainTextEdit();t.setPlaceholderText(hint);t.setAccessibleName(label);t.setMinimumHeight(60);parent.addWidget(t,weight);return t
def open_library(path):
    """Open saved texts. A damaged file is set aside (not deleted) instead of blocking startup."""
    for attempt in range(2):
        db=sqlite3.connect(path)
        try:
            db.execute('CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,star INTEGER,body TEXT)')
            db.execute('SELECT id,star,body FROM notes').fetchall()
            return db,attempt>0
        except sqlite3.DatabaseError as err:
            db.close()
            # Locked or busy databases are healthy: never move those.
            if attempt or isinstance(err,sqlite3.OperationalError):raise
            path.replace(path.with_name(path.name+'.damaged-'+time.strftime('%Y%m%d-%H%M%S')))
def icon():
    pic=QPixmap(64,64);pic.fill(Qt.transparent);p=QPainter(pic);p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor('#087766'));p.setPen(Qt.NoPen);p.drawRoundedRect(0,0,64,64,15,15);p.setPen(Qt.white);p.setFont(QFont('Segoe UI',26,QFont.Bold));p.drawText(pic.rect(),Qt.AlignCenter,'L');p.end();return QIcon(pic)
class Window(QMainWindow):
    update_ui=Signal(int,str,str)
    finished_exit=Signal(str)
    models_known=Signal()
    def __init__(self,managed=True):
        super().__init__();self.setWindowTitle('LinguaLocal Desktop '+E.VERSION);self.resize(1080,745);self.setWindowIcon(icon())
        self.managed=managed;self.exiting=False;self.stopping=False;self.finished_exit.connect(self.finish_exit);self.models_known.connect(self.show_models)
        E.ROOT.mkdir(exist_ok=True,parents=True)
        self.settings=E.ROOT/'settings.json'
        try:self.cfg=json.loads(self.settings.read_text(encoding='utf8'))
        except (ValueError,OSError):self.cfg={}
        if not isinstance(self.cfg,dict):self.cfg={}
        if not isinstance(self.cfg.get('notes',''),str):self.cfg['notes']=''
        self.db,recovered=open_library(E.ROOT/'library.sqlite')
        self.cancel_event=threading.Event();self.warnings=[]
        self.warm_enabled=False;self.warm_event=threading.Event();self.warm_model=None;self.warm_swap=False;self.warm_thread=None;self.prime_event=threading.Event();self.warm_after=None
        self.warm_timer=QTimer(self);self.warm_timer.setSingleShot(True);self.warm_timer.setInterval(700);self.warm_timer.timeout.connect(self.warm)
        self.clock=QTimer(self);self.clock.setInterval(500);self.clock.timeout.connect(self.tick)
        self.activity='';self.chars=0;self.started=0;self.reused=[]
        self.job=0;self.busy=False;self.update_ui.connect(self.handle)
        container=QWidget();self.setCentralWidget(container);root=QVBoxLayout(container);root.setContentsMargins(21,18,21,15);root.setSpacing(12)
        top=box(root);logo=QLabel('LinguaLocal');logo.setObjectName('logo');top.addWidget(logo)
        # The version and the project page. The browser opens only when the link is clicked.
        self.about=QLabel();self.about.setOpenExternalLinks(True);self.about.setToolTip(E.HOMEPAGE);self.about.setTextInteractionFlags(Qt.LinksAccessibleByMouse|Qt.LinksAccessibleByKeyboard);top.addWidget(self.about);top.addStretch()
        top.addWidget(QLabel('Model'));self.model=select(top,[]);self.fill_models();self.select_model(None);top.addWidget(QLabel('Tone'));self.tone=select(top,TONES)
        pin=QCheckBox('Always on top');pin.toggled.connect(self.pin);top.addWidget(pin)
        self.tabs=QTabWidget();root.addWidget(self.tabs,1)
        def page(title):
            w=QWidget();self.tabs.addTab(w,title);lay=QVBoxLayout(w);lay.setSpacing(10);lay.setContentsMargins(14,14,14,14);return lay
        a=page('Translate');r=box(a);r.addWidget(QLabel('Translate to'));self.target=select(r,LANG);self.route=QLabel();r.addWidget(self.route);r.addStretch()
        self.target.currentIndexChanged.connect(lambda:self.out.clear())
        self.target.currentIndexChanged.connect(self.refresh_route)
        self.model.currentIndexChanged.connect(self.keep_model)
        self.model.currentIndexChanged.connect(self.refresh_route)
        self.model.currentIndexChanged.connect(lambda:self.schedule_warm(True))
        self.tone.currentIndexChanged.connect(lambda:self.schedule_warm(False))
        self.target.currentIndexChanged.connect(lambda:self.schedule_warm(True))
        self.refresh_route()
        r=box(a);l=box(r,True);right=box(r,True)
        self.src=field(l,'Original text','Paste or type a message in any supported language…',3)
        self.fixed=field(l,'Corrected original • what was translated','With correction on, the original is first corrected in its own language.',1);self.fixed.setReadOnly(True)
        self.out=field(right,'Result • editable','Your translation will appear here.')
        r=box(a);button(r,'Paste',lambda:self.paste(self.src));button(r,'Clear',lambda:self.src.clear());r.addStretch()
        button(r,'Save favorite',lambda:self.save(self.out));button(r,'Copy result',lambda:self.copy(self.out));self.go=button(r,'Translate',lambda:self.start('write'),True)
        self.target.currentTextChanged.connect(lambda name:self.go.setText('Rewrite' if name=='Same language' else 'Translate'))
        b=page('Incoming && reply');r=box(b);r.addWidget(QLabel('Original language'));self.lang=select(r,['Auto-detect','Spanish','English','Catalan']);self.cached=None;self.detect=QLabel();r.addWidget(self.detect);r.addStretch();button(r,'Paste message',lambda:self.paste(self.received));button(r,'New message',self.reset)
        r=box(b);l=box(r,True);right=box(r,True)
        self.received=field(l,'Incoming email or message','Paste a message in Spanish, English or Catalan.',3)
        self.ro=field(l,'Romanian translation','',3);self.ro.setReadOnly(True)
        self.idea=field(l,'Your reply in Romanian • optional','Write what you want to say. Leave blank for a neutral suggestion.',2)
        self.answer=field(right,'Reply in the original language • editable','Review and edit your answer before copying.',5)
        self.back=field(right,'Romanian check of your reply','',3);self.back.setReadOnly(True)
        r=box(b);button(r,'Translate to Romanian',lambda:self.start('translate'));button(r,'Draft reply',lambda:self.start('reply'),True);r.addStretch()
        button(r,'Check in Romanian',lambda:self.start('check'));button(r,'Save favorite',lambda:self.save(self.answer));button(r,'Copy reply',lambda:self.copy(self.answer))
        h=page('Saved texts');r=box(h);self.filter=select(r,['Favorites','History']);r.addStretch();button(r,'Delete selected',self.delete)
        self.list=QListWidget();h.addWidget(self.list,1);self.preview=field(h,'Preview');self.preview.setReadOnly(True)
        self.list.currentRowChanged.connect(self.show_note);self.filter.currentIndexChanged.connect(self.refresh)
        r=box(h);button(r,'Copy',lambda:self.copy(self.preview));button(r,'Open in editor',self.reuse)
        p=page('Preferences');self.flags={}
        for key,title in [('dark','Dark theme'),('auto','Copy completed translations and replies automatically'),('history','Keep the last 20 results on this PC'),('tray','Minimize to the system tray'),('hotkey','Global Ctrl + Alt + Space to open LinguaLocal (Windows)'),('preload','Load the model in advance (faster first result, keeps it in memory)'),('correct','Correct spelling and grammar of the original before translating (more accurate, slower)')]:
            w=QCheckBox(title);w.setChecked(bool(self.cfg.get(key,key in ('preload','correct'))));p.addWidget(w);self.flags[key]=w
        self.notes=field(p,'Personal dictionary & style • up to 600 characters','Example: Use usted in professional Spanish. Keep product names unchanged.')
        self.notes.setPlainText(self.cfg.get('notes',''))
        p.addWidget(QLabel('Favorites, preferences and enabled history are stored unencrypted on this PC. Turning off history clears it.'))
        button(p,'Apply preferences',self.apply,True)
        d=page('Diagnostics');r=box(d);button(r,'Test languages',lambda:self.start('quality'));button(r,'Check installation',lambda:self.start('info'));button(r,'Run performance test',lambda:self.start('bench'));button(r,'Full benchmark',lambda:self.start('score'),True);r.addStretch()
        self.remove=button(r,'Delete selected model',self.delete_model);self.doomed=None
        self.table=QTableWidget(0,len(COLUMNS));self.table.setHorizontalHeaderLabels(COLUMNS);self.table.setAccessibleName('Models')
        self.table.verticalHeader().hide();self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents);self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.table.setFixedHeight(190);d.addWidget(self.table)
        self.table.itemSelectionChanged.connect(self.can_delete);self.models_known.connect(self.show_table);self.show_table()
        self.log=field(d,'Local engine • 127.0.0.1:11434','Full benchmark: 40 messages for every installed model, scored for correctness and timed. Use it to decide which models to delete.');self.log.setReadOnly(True)
        bottom=box(root);self.status=QLabel('Ready   •   Ctrl + Enter to generate   •   Local processing');self.status.setWordWrap(True);bottom.addWidget(self.status,1)
        self.stop=button(bottom,'Stop',self.cancel);self.stop.setEnabled(False)
        self.tray=QSystemTrayIcon(self.windowIcon(),self);menu=QMenu(self);menu.addAction('Open',self.restore);menu.addAction('Quit',self.close);self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda action:self.restore() if action==QSystemTrayIcon.Trigger else None)
        self.tone.currentIndexChanged.connect(self.out.clear);self.tone.currentIndexChanged.connect(self.answer.clear);self.src.textChanged.connect(self.out.clear);self.src.textChanged.connect(self.fixed.clear);self.received.textChanged.connect(self.clear_reply);self.lang.currentIndexChanged.connect(self.clear_reply)
        self.idea.textChanged.connect(self.answer.clear);self.answer.textChanged.connect(self.back.clear)
        QShortcut(QKeySequence('Ctrl+Return'),self,activated=self.generate)
        QShortcut(QKeySequence('Ctrl+Enter'),self,activated=self.generate)
        QShortcut(QKeySequence('Escape'),self,activated=lambda:self.cancel() if self.busy else None)
        for key,i in [('S',0),('E',1),('C',3),('R',4)]:
            QShortcut(QKeySequence('Alt+Shift+'+key),self,activated=lambda i=i:self.quick(i))
        self.refresh();self.theme()
        if recovered:self.status.setText('The saved texts file was damaged. It was set aside and a new one was created.')
        self.hot=False
        if sys.platform=='win32':
            from PySide6.QtCore import QAbstractNativeEventFilter
            import ctypes,ctypes.wintypes
            class Filter(QAbstractNativeEventFilter):
                def nativeEventFilter(inner,typ,msg):
                    if bytes(typ) in (b'windows_generic_MSG',b'windows_dispatcher_MSG'):
                        ev=ctypes.wintypes.MSG.from_address(int(msg))
                        if ev.message==0x312 and ev.wParam==0x4c34:
                            self.restore();return True,0
                    return False,0
            self.listener=Filter();QApplication.instance().installNativeEventFilter(self.listener)
            self.hotkey()
    def closeEvent(self,event):
        if self.exiting or not self.managed:
            self.tray.hide()
            self.db.close()
            event.accept()
            return
        event.ignore()
        if self.stopping:return
        self.stopping=True
        self.job+=1;self.cancel_event.set();self.warm_timer.stop();self.clock.stop();E.abort(self.prime_event)
        self.tray.hide()
        if not self.isVisible() or self.isMinimized():self.showNormal()
        self.tabs.setEnabled(False);self.stop.setEnabled(False)
        self.status.setText('Closing • Releasing models from memory…')
        E.request_exit()
        def finish():
            try:
                E.shutdown()
                self.finished_exit.emit('')
            except Exception as exc:self.finished_exit.emit(str(exc))
        threading.Thread(target=finish,daemon=True).start()
    def finish_exit(self,error):
        if error:QMessageBox.warning(self,'Memory release not confirmed',error)
        self.exiting=True
        self.close()
    def hotkey(self):
        if sys.platform!='win32':return
        import ctypes
        api=ctypes.windll.user32
        if self.hot:api.UnregisterHotKey(None,0x4c34);self.hot=False
        if self.cfg.get('hotkey'):
            self.hot=bool(api.RegisterHotKey(None,0x4c34,0x4003,0x20))
            if not self.hot:self.status.setText('Shortcut unavailable. Another application may already use it.')
    def enable_warmup(self):
        """Called by the running app only; setup checks and tests stay passive."""
        self.warm_enabled=True
        def ahead():
            self.ask_models()       # does not start Ollama: preloading may be off
            # The language detector takes a moment to load the first time.
            E.language('Bună ziua, ce mai faci?')
        threading.Thread(target=ahead,daemon=True).start()
        self.schedule_warm(False)
    def ask_models(self):
        """Worker threads: ask Ollama what is installed, then update the model list."""
        try:E.installed()
        except Exception:return     # not running yet: keep the current list
        self.models_known.emit()
    def fill_models(self):
        for tag in E.usable():self.model.addItem(E.label(tag),tag)
    def select_model(self,current):
        """The user's saved choice if it is in the list, else the current model, else the first."""
        self.model.setCurrentIndex(next((i for i in (self.model.findData(t) for t in (self.cfg.get('model'),current) if isinstance(t,str)) if i>=0),0))
    def keep_model(self):
        self.cfg['model']=self.model.currentData()
        try:self.write_settings()
        except OSError:pass         # the choice still applies until the app closes
    def show_models(self):
        """List only installed models. The user's choice is kept if it is still available."""
        if self.stopping or not E.usable() or [self.model.itemData(i) for i in range(self.model.count())]==E.usable():return
        chosen=self.model.currentData()
        self.model.blockSignals(True)
        self.model.clear();self.fill_models();self.select_model(chosen)
        self.model.blockSignals(False)
        self.refresh_route();self.schedule_warm(False)
    def show_table(self):
        """Every model of the app, with its latest benchmark."""
        if self.stopping:return
        chosen=self.selected_model();results=B.load();have=E.usable() if E.present is not None else []
        self.table.setRowCount(0)
        for row,tag in enumerate(E.tags()):
            size=E.sizes.get(tag,0);r=results.get(tag,{}) if tag in have or E.present is None else {}
            cells=[E.label(tag),'?' if E.present is None else f'{size/1e9:.1f} GB' if size else 'Installed' if tag in have else 'Not installed']
            if 'score' in r:
                cells+=[f"{r['score']}%"]+[f"{r['languages'].get(k,0)}%" for k in B.LANGS]+[f"{r[k]:.1f} s" for k in ('seconds','slowest','load')]
            else:cells+=['Cannot run' if r else 'Not tested' if tag in have else '']+['']*7
            self.table.insertRow(row)
            for column,text in enumerate(cells):
                item=QTableWidgetItem(text);item.setData(Qt.UserRole,tag)
                item.setToolTip(r['error'] if 'error' in r else 'Tested on '+str(r.get('date','')) if r else '')
                self.table.setItem(row,column,item)
            if tag==chosen:self.table.selectRow(row)
        self.can_delete()
    def selected_model(self):
        items=self.table.selectedItems()
        return items[0].data(Qt.UserRole) if items else None
    def can_delete(self):
        have=E.usable() if E.present is not None else []
        self.remove.setEnabled(self.selected_model() in have and len(have)>1)
        self.remove.setToolTip('Select an installed model. The last one cannot be deleted.')
    def delete_model(self):
        tag=self.selected_model()
        if not tag or self.busy:return
        size=E.sizes.get(tag,0)
        question='Delete '+E.label(tag)+' from this PC?'+(f' This frees {size/1e9:.1f} GB.' if size else '')+'\n\nOther programs that use this Ollama model lose it too. To get it back: ollama pull '+tag
        if QMessageBox.question(self,'Delete model',question,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        self.doomed=tag;self.start('delete')
    def schedule_warm(self,swap):
        if not self.warm_enabled or self.busy or self.stopping or not self.cfg.get('preload',True):return
        self.warm_swap=swap or (self.warm_timer.isActive() and self.warm_swap)
        self.warm_timer.start()
    def warm(self):
        if self.busy or self.stopping:return
        try:model=E.choose(self.model.currentData(),self.target.currentText())
        except ValueError:return
        target,tone,notes=self.target.currentText(),self.tone.currentText(),self.cfg.get('notes','')
        E.abort(self.prime_event);self.prime_event=primer=threading.Event()
        def prime():
            try:
                E.bind(primer)
                if model in E.active():E.prime(model,target,tone,notes)
            except Exception:pass
        # Never restart a load of the same model that is already under way.
        if self.warm_thread and self.warm_thread.is_alive() and self.warm_model==model and not self.warm_event.is_set():
            self.warm_after=prime;return
        E.abort(self.warm_event)
        self.warm_event=event=threading.Event();self.warm_model=model;swap=self.warm_swap
        def run():
            try:
                E.bind(event)
                E.connect();self.ask_models()
                E.warm(model,swap)
            except Exception:return      # best effort: a real request reports the problem
            follow=self.warm_after or prime;self.warm_after=None
            if not event.is_set():follow()
        self.warm_thread=threading.Thread(target=run,daemon=True);self.warm_thread.start()
    def cancel_warm(self,model):
        """Abort a preload of a different model so the request does not wait for it."""
        self.warm_timer.stop();self.warm_after=None
        E.abort(self.prime_event)        # priming is only a head start: the request goes first
        if self.warm_model and self.warm_model!=model:E.abort(self.warm_event)
    def tick(self):
        if not self.busy:self.clock.stop();return
        parts=[self.activity,f'{time.monotonic()-self.started:.0f} s']
        if self.chars:parts.append(f'{self.chars} characters received')
        self.status.setText('   •   '.join(parts))
    def refresh_route(self):
        try:
            chosen=E.choose(self.model.currentData(),self.target.currentText())
            self.route.setText('Using '+E.label(chosen))
        except ValueError:self.route.setText('Blocked • see Diagnostics')
    def restore(self):
        self.showNormal();self.raise_();self.activateWindow();self.tray.hide()
    def changeEvent(self,event):
        super().changeEvent(event)
        # After a long pause the model has been unloaded: reload it when the user returns.
        if event.type()==QEvent.ActivationChange and getattr(self,'warm_enabled',False) and self.isActiveWindow():self.schedule_warm(False)
        if self.isMinimized() and getattr(self,'cfg',{}).get('tray') and QSystemTrayIcon.isSystemTrayAvailable() and hasattr(self,'tray'):
            self.tray.show();self.hide()
    def pin(self,on):self.setWindowFlag(Qt.WindowStaysOnTopHint,on);self.show()
    def generate(self):
        i=self.tabs.currentIndex()
        if i<2:self.start(['write','reply'][i])
    def quick(self,i):
        if not self.busy:
            self.tabs.setCurrentIndex(0);self.target.setCurrentIndex(i);self.generate()
    def theme(self):
        bg,fg,paper,line,accent=('#16212b','#e2f1f1','#202f3b','#435869','#65dcc7') if self.cfg.get('dark') else ('#f2f6f7','#153342','#ffffff','#ccdadd','#006b5b')
        self.setStyleSheet('''
        QWidget {background:BG;color:FG;font:10pt "Segoe UI";}
        QLabel#logo {font: bold 19pt "Segoe UI";color:ACC;}
        QPlainTextEdit,QListWidget,QComboBox,QPushButton {background:PAP;border:1px solid LINE;border-radius:7px;padding:7px;}
        QPlainTextEdit {font:11pt "Segoe UI";padding:10px;}
        QPushButton:hover,QPlainTextEdit:focus {border:1px solid ACC;}
        QPushButton#primary {background:#087667;color:white;border:1px solid #087667;font-weight:600;}
        QTabWidget::pane {border:1px solid LINE;border-radius:6px;}
        QTabBar::tab {padding:10px 14px;border-bottom:3px solid transparent;}
        QTabBar::tab:selected {border-bottom:3px solid ACC;color:ACC;font-weight:600;}
        QHeaderView::section {background:PAP;border:1px solid LINE;padding:5px;}
        QTableWidget {background:PAP;border:1px solid LINE;gridline-color:LINE;}
        QTableWidget::item:selected {background:#087667;color:white;}
        QListWidget::item {padding:7px;}
        QListWidget::item:selected {background:#087667;color:white;}
        QPushButton:disabled {color:#829496;}
        '''.replace('BG',bg).replace('FG',fg).replace('PAP',paper).replace('LINE',line).replace('ACC',accent))
        self.about.setText(f'v{E.VERSION} • <a style="color:{accent}" href="{E.HOMEPAGE}">GitHub</a>')
    def write_settings(self):
        tmp=self.settings.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.cfg),encoding='utf8');tmp.replace(self.settings)
    def apply(self):
        notes=self.notes.toPlainText()
        if len(notes)>600:self.status.setText('Shorten preferences to 600 characters.');return
        self.cfg.update({k:w.isChecked() for k,w in self.flags.items()},notes=notes);self.write_settings()
        if not self.cfg['history']:self.db.execute('DELETE FROM notes WHERE star=0');self.db.commit()
        self.refresh();self.theme();self.status.setText('Preferences saved.');self.hotkey();self.schedule_warm(False)
    def save(self,w,star=1):
        text=w.toPlainText().strip()
        if not text:return
        self.db.execute('INSERT INTO notes(star,body) VALUES(?,?)',(star,text))
        self.db.execute('DELETE FROM notes WHERE star=0 AND id NOT IN (SELECT id FROM notes WHERE star=0 ORDER BY id DESC LIMIT 20)')
        self.db.commit();self.refresh();self.status.setText('Saved on this PC.')
    def refresh(self):
        self.list.clear();self.preview.clear()
        self.rows=self.db.execute('SELECT id,body FROM notes WHERE star=? ORDER BY id DESC',(1-self.filter.currentIndex(),)).fetchall()
        self.list.addItems([' '.join(t.split())[:105] for _,t in self.rows])
        if self.rows:self.list.setCurrentRow(0)
    def show_note(self,i):
        if i>=0:self.preview.setPlainText(self.rows[i][1])
    def delete(self):
        i=self.list.currentRow()
        if i>=0:self.db.execute('DELETE FROM notes WHERE id=?',(self.rows[i][0],));self.db.commit();self.refresh()
    def reuse(self):
        if self.preview.toPlainText():self.src.setPlainText(self.preview.toPlainText());self.tabs.setCurrentIndex(0)
    def copy(self,w):
        if w.toPlainText():QApplication.clipboard().setText(w.toPlainText());self.status.setText('Copied to clipboard.')
    def paste(self,w):w.setPlainText(QApplication.clipboard().text())
    def reset(self):
        self.received.clear();self.idea.clear();self.lang.setCurrentIndex(0);self.clear_reply()
    def clear_reply(self):self.cached=None;self.detect.clear();self.ro.clear();self.answer.clear();self.back.clear()
    def lock(self,state):
        self.busy=state;self.stop.setEnabled(state)
        for w in [self.model,self.tone,self.tabs]:w.setEnabled(not state)
    def cancel(self):
        self.job+=1;E.abort(self.cancel_event);self.clock.stop();self.lock(False);self.show_table();self.status.setText('Stopped. Generation was cancelled.')
    def handle(self,key,field,text):
        if key!=self.job:return
        if field in ('error','done'):
            self.clock.stop();self.lock(False);self.refresh_route()
            if self.kind in LOCAL:self.show_table()
            if field=='done' and self.kind in ('write','reply','translate','check'):
                if self.reused and all(self.reused):took='Reused the previous result'
                else:
                    s=self.spent
                    took=f'Done in {time.monotonic()-self.started:.1f} s • {self.attempts} model call'+('s' if self.attempts!=1 else '')
                    if any(s.values()):took+=f" • load {s['load']:.1f} s, reading {s['read']:.1f} s, writing {s['write']:.1f} s"
                text=took+'. Check content before sending.'
            self.status.setText(text[:240])
            if field=='done' and self.kind in ('bench','quality','score','delete'):self.schedule_warm(False)
            if field=='done' and self.warnings:
                # Doubtful results are shown, but never copied or stored automatically.
                message='⚠ VERIFY before sending: '+'; '.join(dict.fromkeys(self.warnings))
                self.status.setText(message);self.status.setToolTip(message)
            elif field=='done' and self.kind in ('write','reply'):
                w=self.out if self.kind=='write' else self.answer
                if self.cfg.get('history'):self.save(w,0)
                if self.cfg.get('auto'):self.copy(w)
        elif field=='status':self.status.setText(text)
        elif field=='warn':self.warnings.append(text)
        elif field=='model':
            self.cancel_warm(text);self.activity='Working locally • '+E.label(text);self.chars=0
        elif field=='progress':self.chars=int(text)
        elif field=='phase':self.activity=text;self.chars=0;self.tick()
        elif field=='fixed':self.fixed.setPlainText(text)
        elif field=='timing':
            t=json.loads(text);self.attempts+=t.pop('attempts',0)
            for k in self.spent:self.spent[k]+=t.get(k,0.0)
        elif field=='reused':self.reused.append(text=='1')
        elif field=='detect':self.cached=text if text!='Unknown' else None;self.detect.setText('Original: '+text)
        else:
            w=getattr(self,field);w.moveCursor(QTextCursor.End);w.insertPlainText(text)
    def start(self,kind):
        if self.busy or self.stopping:return
        s=(self.src if kind=='write' else self.answer if kind=='check' else self.received).toPlainText().strip()
        idea=self.idea.toPlainText().strip();language=self.lang.currentText()
        if kind not in LOCAL and (not s or len(s)>2200 or (kind=='reply' and len(idea)>600)):
            self.status.setText(f'Enter 1–2200 characters (now {len(s)}). Limit your reply idea to 600 characters (now {len(idea)}).');return
        if kind=='write':self.out.clear();self.fixed.clear()
        elif kind=='check':self.back.clear()
        elif kind in LOCAL:self.log.clear()
        elif kind=='reply' and self.cached:self.answer.clear();self.back.clear()
        else:self.clear_reply()
        self.kind=kind;self.job+=1;key=self.job;self.lock(True)
        self.cancel_event=cancel=threading.Event();self.warnings=[];self.status.setToolTip('')
        self.reused=[];self.chars=0;self.started=time.monotonic();self.clock.start()
        self.spent={'load':0.0,'read':0.0,'write':0.0};self.attempts=0
        proofread=bool(self.cfg.get('correct',True))
        model=self.model.currentData();tone=self.tone.currentText();notes=self.cfg.get('notes','')
        target=self.target.currentText();cached=self.cached
        self.activity='Working locally • '+(E.label(model) if kind not in LOCAL else E.label(self.doomed) if kind=='delete' else 'All installed models');doomed=self.doomed;self.status.setText(self.activity)
        if kind in LOCAL:self.cancel_warm(None)
        def emit(k,t):
            if key!=self.job:raise InterruptedError()
            self.update_ui.emit(key,k,t)
        def log(t):emit('log',t)
        shown=[0.0]
        def progress(n):
            if time.monotonic()-shown[0]>=0.25:shown[0]=time.monotonic();emit('progress',str(n))
        def run():
            try:
                E.bind(cancel,progress)
                version=E.connect();self.ask_models()
                if key!=self.job:return
                def using(chosen):
                    emit('model',chosen)
                    return chosen
                def routed(dest):return using(E.choose(model,dest))
                def for_romanian(lang):
                    # Stay on the model that handles this language, to avoid reloading.
                    try:return routed(lang)
                    except ValueError:return using(E.ready(model))
                def done(stats):
                    emit('reused','1' if stats.get('reused') else '0')
                    emit('timing',json.dumps(dict(stats.get('timing',{}),attempts=0 if stats.get('reused') else stats.get('attempts',1))))
                def phase(text):emit('phase',text)
                def fix(chosen,text,lang=None):
                    """Steps 1 and 2: detect the language and correct the original in it."""
                    if not proofread:return text
                    phase('Step 1/3 • detecting the language')
                    lang=lang or E.source_language(text)
                    phase('Step 2/3 • correcting the original'+(' ('+lang+')' if lang else ''))
                    fixed,notes,stats=E.correct(E.step_model('correction',chosen),text,lang);done(stats)
                    for w in notes:emit('warn',w)
                    phase('Step 3/3 • translating')
                    return fixed
                if kind in LOCAL:
                    log('LinguaLocal '+E.VERSION+' • Ollama '+version+'\n')
                    if kind=='bench':E.benchmark(log)
                    elif kind=='quality':E.validate(log)
                    elif kind=='score':B.run(log)
                    elif kind=='delete':
                        E.delete(doomed);log(E.label(doomed)+' was deleted.\n'+E.summary()+'\n')
                        self.models_known.emit()
                    else:
                        log(E.summary()+'\n')
                        names=E.installed()
                        for m in E.tags():log(E.label(m)+' • '+(E.hardware(m) if m in names else 'Not installed. To add it: ollama pull '+m+', then Test languages.')+'\n')
                elif kind=='write':
                    chosen=routed(target)
                    # "Same language" is itself a correction, so it needs no extra step.
                    text=s if target=='Same language' else fix(chosen,s)
                    if proofread and target!='Same language':emit('fixed',text)
                    stats=E.write(chosen,text,target,tone,notes,lambda x:emit('out',x))[1];done(stats)
                    for w in stats['warnings']:emit('warn',w)
                elif kind=='check':
                    lang=cached or (language if language!='Auto-detect' else None)
                    stats=E.write(for_romanian(lang) if lang else using(E.ready(model)),s,'Romanian','Preserve original','',lambda x:emit('back',x))[1];done(stats)
                    for w in stats['warnings']:emit('warn',w)
                else:
                    if cached and kind=='reply':lang=cached
                    else:
                        stats={}
                        def pick(lang):
                            chosen=for_romanian(lang)
                            stats['reused']=(chosen,s,'Romanian','Preserve original') in E.memory
                            return chosen
                        if proofread:phase('Steps 1-3/3 • detecting, correcting and translating the message')
                        lang,translation,found,_,used=E.incoming(model,s,language,pick,proofread);emit('detect',lang);emit('ro',translation)
                        done(used)
                        for w in found:emit('warn','incoming translation: '+w)
                    if kind=='reply':
                        if lang=='Unknown':raise ValueError('Select the original language manually.')
                        chosen=routed(lang)
                        draft=fix(chosen,idea,'Romanian') if idea else idea
                        answer,stats=E.cached(chosen,draft,lang,tone,notes,'reply',s);done(stats)
                        emit('answer',answer)
                        for w in stats['warnings']:emit('warn','reply: '+w)
                emit('done','See Diagnostics for the enabled models.' if kind=='quality' else 'Benchmark finished. The scores are in the table.' if kind=='score' else E.label(doomed)+' was deleted.' if kind=='delete' else 'Finished.')
            except InterruptedError:pass
            except Exception as e:self.update_ui.emit(key,'error','Error: '+str(e))
        threading.Thread(target=run,daemon=True).start()
def smoke():
    app=QApplication([]);w=Window(managed=False);assert w.model.itemData(0)==E.DEFAULT
    assert w.tabs.tabText(1)=='Incoming && reply';w.close()
def main():
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('LinguaLocal.Desktop.50')
    app=QApplication(sys.argv)
    try:
        from PySide6.QtCore import QLockFile
        E.ROOT.mkdir(exist_ok=True,parents=True)
        guard=QLockFile(str(E.ROOT/'desktop45.lock'))
        guard.setStaleLockTime(0)
        if not guard.tryLock(0):
            QMessageBox.information(None,'LinguaLocal','Already running. Check the system tray or wait for shutdown.')
            return 1
        w=Window();w.show();w.enable_warmup()
        QTimer.singleShot(100,lambda:(E.ROOT/'started50.txt').write_text('Ready'))
        try:return app.exec()
        finally:
            if not w.exiting:E.shutdown()
            guard.unlock()
    except Exception as e:
        QMessageBox.critical(None,'LinguaLocal',str(e));return 1
if __name__=='__main__':sys.exit(main())
