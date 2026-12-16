from __future__ import annotations
import json, os, sys
from pathlib import Path
from PySide6.QtCore import Qt,QProcess,QUrl,QTimer
from PySide6.QtGui import QColor,QDesktopServices,QFont,QIcon,QPixmap,QPainter,QPen
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QGridLayout,
    QLabel,QLineEdit,QPushButton,QFileDialog,QFrame,QProgressBar,QTableWidget,QTableWidgetItem,
    QHeaderView,QTextBrowser,QTabWidget,QComboBox,QSplitter,QMessageBox,QGroupBox,QScrollArea)
from model import VERSION,data_root,STATUSES

STYLE='''
QMainWindow,QWidget{font-family:"Segoe UI";font-size:13px;color:#27344e;background:#f5f7fc;}
QFrame#sidebar{background:#17213b;border-radius:0px;}
QFrame#sidebar QLabel{background:transparent;color:#dbe4fc;}
QLabel{background:transparent;}
QLabel#brand{font-size:28px;font-weight:800;color:white;}
QLabel#title{font-size:28px;font-weight:750;color:#162542;}
QLabel#muted{color:#7b879e;background:transparent;}
QFrame#card,QGroupBox{background:white;border:1px solid #e3e8f3;border-radius:14px;}
QGroupBox{padding-top:20px;font-weight:600;}
QGroupBox::title{subcontrol-origin:margin;left:18px;padding:0 5px;}
QLineEdit,QComboBox{background:white;border:1px solid #d9dfed;border-radius:8px;padding:10px;selection-background-color:#7257ee;}
QLineEdit:focus{border:1px solid #7257ee;}
QPushButton{background:white;border:1px solid #dce3f0;border-radius:8px;padding:10px 15px;font-weight:600;}
QPushButton:hover{background:#edf0fa;}
QPushButton#primary{background:#7257ee;color:white;border:0px;padding:13px;font-size:14px;}
QPushButton#primary:hover{background:#6247dc;}
QPushButton:disabled{background:#e4e8f1;color:#a0aabd;}
QProgressBar{border:0px;border-radius:5px;background:#e8ecf6;height:10px;text-align:center;}
QProgressBar::chunk{background:#7257ee;border-radius:5px;}
QTableWidget{background:white;border:0px;gridline-color:#edf0f7;alternate-background-color:#fafbff;selection-background-color:#eee9ff;selection-color:#27344e;}
QHeaderView::section{background:#f4f6fb;color:#6d7a92;border:0px;border-bottom:1px solid #e2e7f1;padding:11px;text-align:left;font-weight:600;}
QTabWidget::pane{border:1px solid #e2e7f1;border-radius:10px;background:white;}
QTabBar::tab{background:transparent;color:#7b879e;padding:12px 18px;}
QTabBar::tab:selected{color:#7257ee;border-bottom:3px solid #7257ee;}
QTextBrowser{background:white;border:0px;padding:12px;font-size:12px;}
QScrollArea{border:0px;background:transparent;}
'''

class Window(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('AuditPilot — Automated QA & Basic Security');self.resize(1440,930)
        self.proc=None;self.folder=None;self.checks=[];self.pending=b''
        self.setMinimumSize(1080,720)
        root=QWidget();self.setCentralWidget(root);outer=QHBoxLayout(root);outer.setContentsMargins(0,0,0,0);outer.setSpacing(0)
        side=QFrame();side.setObjectName('sidebar');side.setFixedWidth(265);sl=QVBoxLayout(side);sl.setContentsMargins(24,30,24,24);sl.setSpacing(18)
        brand=QLabel('◈ AuditPilot');brand.setObjectName('brand');sl.addWidget(brand)
        tagline=QLabel('AUTOMATED QUALITY\n& SECURITY INSIGHTS');tagline.setStyleSheet('font-size:10px;letter-spacing:2px;color:#9cadd2;');sl.addWidget(tagline)
        sl.addSpacing(26)
        for text in ['●   New assessment','○   Automatic discovery','○   Browser & API evidence','○   Source & dependency audit','○   PDF report']:
            lab=QLabel(text);lab.setStyleSheet('padding:9px 0px;color:#cfdaef;');sl.addWidget(lab)
        sl.addStretch()
        policy=QLabel('CONSERVATIVE BY DEFAULT\n\nNo production mutations,\nexploit payloads or load tests.\n\nBlocked coverage stays visible.');policy.setStyleSheet('font-size:12px;color:#9fafce;line-height:1.6;');sl.addWidget(policy)
        hist=QPushButton('Open saved assessments');hist.clicked.connect(lambda:self.open_path(data_root()/'runs'));sl.addWidget(hist)
        lab=QLabel('LOCAL PROCESSING  ·  v'+VERSION);lab.setStyleSheet('font-size:10px;color:#8e9fbe;');sl.addWidget(lab)
        outer.addWidget(side)
        main=QWidget();ml=QVBoxLayout(main);ml.setContentsMargins(30,24,30,22);ml.setSpacing(16);outer.addWidget(main,1)
        top=QHBoxLayout();head=QVBoxLayout();t=QLabel('Your application. Under review.');t.setObjectName('title');head.addWidget(t)
        muted=QLabel('Provide a target. AuditPilot discovers applicable checks and records the evidence.');muted.setObjectName('muted');head.addWidget(muted);top.addLayout(head);top.addStretch()
        tag=QLabel('  LOCAL QA WORKSPACE  ');tag.setStyleSheet('color:#7257ee;background:#ede9ff;border-radius:8px;padding:9px;font-weight:650;');top.addWidget(tag);ml.addLayout(top)
        target=self.card();tl=QGridLayout(target);tl.setContentsMargins(18,16,18,16);tl.setHorizontalSpacing(12)
        tl.addWidget(QLabel('Application URL'),0,0);tl.addWidget(QLabel('Source project folder (optional)'),0,1)
        self.url=QLineEdit();self.url.setPlaceholderText('https://your-application.com  or  http://localhost:4200');tl.addWidget(self.url,1,0)
        srcrow=QHBoxLayout();self.source=QLineEdit();self.source.setPlaceholderText('Select source for deeper analysis');srcrow.addWidget(self.source)
        browse=QPushButton('Browse');browse.clicked.connect(self.choose_source);srcrow.addWidget(browse);tl.addLayout(srcrow,1,1)
        self.start=QPushButton('Start automated assessment');self.start.setObjectName('primary');self.start.clicked.connect(self.start_run);tl.addWidget(self.start,1,2)
        note=QLabel('Only test applications you own or are authorized to assess. Scan limit: 250 discovered pages/states / 45 minutes.');note.setObjectName('muted');note.setWordWrap(True);tl.addWidget(note,2,0,1,3);ml.addWidget(target)
        cards=QHBoxLayout();self.kpis={}
        for name,color in [('Total','#27344e'),('Passed','#0b9a6b'),('Failed','#d84c5e'),('Needs Review','#c48218'),('Blocked','#7257ee')]:
            c=self.card();cl=QVBoxLayout(c);cl.setContentsMargins(17,12,17,12);lab=QLabel(name);lab.setObjectName('muted');cl.addWidget(lab)
            value=QLabel('0');value.setStyleSheet(f'font-size:28px;font-weight:750;color:{color};');cl.addWidget(value);self.kpis[name]=value;cards.addWidget(c)
        ml.addLayout(cards)
        status=self.card();st=QVBoxLayout(status);st.setContentsMargins(18,12,18,12)
        row=QHBoxLayout();self.phase=QLabel('Ready for a new assessment');self.phase.setStyleSheet('font-weight:650;');row.addWidget(self.phase);row.addStretch()
        self.stop=QPushButton('Stop & save partial results');self.stop.setEnabled(False);self.stop.clicked.connect(lambda:self.command('cancel'));row.addWidget(self.stop);st.addLayout(row)
        self.message=QLabel('No test categories or individual scenarios need to be selected.');self.message.setObjectName('muted');self.message.setWordWrap(True);st.addWidget(self.message)
        self.progress=QProgressBar();self.progress.setRange(0,100);self.progress.setValue(0);self.progress.setTextVisible(False);st.addWidget(self.progress);ml.addWidget(status)
        self.auth=QGroupBox('Login / OTP — values stay out of reports');al=QGridLayout(self.auth)
        self.identity=QLineEdit();self.identity.setPlaceholderText('Username / email / mobile');self.secret=QLineEdit();self.secret.setPlaceholderText('OTP or password');self.secret.setEchoMode(QLineEdit.Password)
        identity=QPushButton('Enter username / request OTP');identity.clicked.connect(self.send_identity)
        secret=QPushButton('Submit OTP / password');secret.clicked.connect(self.send_secret)
        cont=QPushButton('Continue after login');cont.clicked.connect(lambda:self.send_secret() if self.secret.text() else self.command('continue'))
        self.auth_identity_button=identity;self.auth_code_button=secret;self.auth_continue_button=cont;self.auth_mode=''
        al.addWidget(self.identity,0,0);al.addWidget(identity,0,1);al.addWidget(self.secret,0,2);al.addWidget(secret,0,3);al.addWidget(cont,0,4)
        self.auth_note=QLabel('You can also finish login in the visible browser.');self.auth_note.setWordWrap(True);al.addWidget(self.auth_note,1,0,1,5);self.auth.hide();ml.addWidget(self.auth)
        self.tabs=QTabWidget();ml.addWidget(self.tabs,1)
        results=QWidget();rl=QVBoxLayout(results);rl.setContentsMargins(10,10,10,10)
        filt=QHBoxLayout();self.search=QLineEdit();self.search.setPlaceholderText('Search results, modules, endpoints…');self.search.textChanged.connect(self.filter_rows);filt.addWidget(self.search,1)
<<<<<<< HEAD
        self.status_filter=QComboBox();self.status_filter.addItems(['All outcomes']+list(STATUSES));self.status_filter.setCurrentText('Failed');self.status_filter.currentTextChanged.connect(self.filter_rows);filt.addWidget(self.status_filter);rl.addLayout(filt)
=======
        self.status_filter=QComboBox();self.status_filter.addItems(['All outcomes']+list(STATUSES));self.status_filter.currentTextChanged.connect(self.filter_rows);filt.addWidget(self.status_filter);rl.addLayout(filt)
>>>>>>> origin/main
        split=QSplitter(Qt.Vertical)
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['ID / Outcome','Category','Module / Endpoint','Check','Severity'])
        self.table.setSelectionBehavior(QTableWidget.SelectRows);self.table.setEditTriggers(QTableWidget.NoEditTriggers);self.table.setAlternatingRowColors(True);self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeToContents);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents);self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch);self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch);self.table.horizontalHeader().setSectionResizeMode(4,QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self.details);split.addWidget(self.table)
<<<<<<< HEAD
        self.detail=QTextBrowser();self.detail.setOpenExternalLinks(False);self.detail.anchorClicked.connect(lambda u:self.open_evidence(u.toString()));self.detail.setHtml('<p style="color:#8792a6">Select a check to inspect expected behavior, evidence.</p>');split.addWidget(self.detail);split.setSizes([300,135]);rl.addWidget(split);self.tabs.addTab(results,'Test results')
=======
        self.detail=QTextBrowser();self.detail.setOpenExternalLinks(False);self.detail.anchorClicked.connect(lambda u:self.open_evidence(u.toString()));self.detail.setHtml('<p style="color:#8792a6">Select a check to inspect expected behavior, evidence and recommendations.</p>');split.addWidget(self.detail);split.setSizes([300,135]);rl.addWidget(split);self.tabs.addTab(results,'Test results')
>>>>>>> origin/main
        from quality import initial_rows
        self.quality_rows=initial_rows()
        fixed=QWidget();layout=QVBoxLayout(fixed);self.quality_note=QLabel();self.quality_note.setWordWrap(True);layout.addWidget(self.quality_note)
        self.quality_table=QTableWidget(0,5);self.quality_table.setHorizontalHeaderLabels(['Original checkpoint','Execution','Result','Scope / reason','Evidence'])
<<<<<<< HEAD
        self.quality_table.setEditTriggers(QTableWidget.NoEditTriggers);self.quality_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);layout.addWidget(self.quality_table);self.tabs.addTab(fixed,'Quality checks (28)');self.render_quality()
=======
        self.quality_table.setEditTriggers(QTableWidget.NoEditTriggers);self.quality_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);layout.addWidget(self.quality_table);self.tabs.addTab(fixed,'Fixed quality checks (103)');self.render_quality()
>>>>>>> origin/main
        self.logs=QTextBrowser();self.tabs.addTab(self.logs,'Execution log')
        coverage=QTextBrowser();coverage.setHtml('''<h2>What this build covers</h2><p>Automatic bounded source inventory; framework and route candidates; resolved dependency advisory matching; Bandit and secret-pattern review; declared form-constraint checks; browser errors and API traffic; responsive viewport and CSS-boundary screenshots; axe accessibility; passive ZAP analysis; SQLite integrity; optional local AI suggestions; failed-only PDF report.</p><h3>Coverage limits</h3><p>Chromium desktop only. Viewport resizing does not certify real mobile devices. 250 discovered pages/states and a 45-minute browser exploration budget. Classified ordinary page POST reads and interactive login can run. Unknown/write POST and PUT/PATCH/DELETE are blocked. Classification infers intent, not server behavior. Login inside the testing browser; other Chrome windows have a separate session.</p><p>Active exploitation, production load/stress, mutating CRUD, transaction workflows, cross-role checks, remote database adapters, and native mobile execution are not implemented. These appear as Blocked, never Passed. Source patterns and AI hypotheses are review items, not confirmed vulnerabilities.</p><h3>Privacy</h3><p>Processing is local. Dependency identifiers and versions may be sent to OSV's public advisory service. API response bodies are not saved. Screenshots mask form inputs but may include application text, table values and personal information. Review reports before sharing. Sessions are not persisted.</p><h3>Local AI</h3><p>A compact Qwen2.5-Coder 0.5B quantized model and CPU inference runtime are included. Analysis quality is limited. Model suggestions never execute arbitrary code or decide test verdicts. Larger compatible GGUF files in the local models folder take priority.</p><h3>Recovery</h3><p>Every check is appended to a local journal. Stop saves partial reports when the worker is responsive. If Windows or the worker crashes, open the run folder and use Recover journal in the app.</p>''');self.tabs.addTab(coverage,'Coverage & privacy')
        bottom=QHBoxLayout();self.location=QLabel('Reports are generated automatically after each run.');self.location.setObjectName('muted');bottom.addWidget(self.location,1)
        for title,func in [('Download report.pdf',self.download_pdf),('Recover journal',self.recover)]:
            b=QPushButton(title);b.clicked.connect(func);bottom.addWidget(b)
        ml.addLayout(bottom)
    def render_quality(self):
        from quality import summary
        q=summary(self.quality_rows);self.quality_note.setText(f"{q['total']} permanent Excel requirements · {q['completed']} completed observations · {q['blocked']} blocked · {q['not_applicable']} not applicable · {q['waiting']} waiting. Completion does not certify full business coverage.")
        self.quality_table.setRowCount(len(self.quality_rows))
        for i,row in enumerate(self.quality_rows):
            for col,value in enumerate([row['id']+' '+row['title'],row['execution'],row['verdict'],row['reason']+' Scope: '+row['scope'],', '.join(row['related_checks']) or 'Unavailable']):self.quality_table.setItem(i,col,QTableWidgetItem(str(value)))
    def card(self):
        f=QFrame();f.setObjectName('card');return f
    def choose_source(self):
        folder=QFileDialog.getExistingDirectory(self,'Choose source project folder')
        if folder:self.source.setText(folder)
    def command(self,action,**kwargs):
        if self.proc and self.proc.state()!=QProcess.NotRunning:self.proc.write((json.dumps({'action':action,**kwargs})+'\n').encode())
    def send_identity(self):
        value=self.identity.text();self.identity.clear();self.command('identity',value=value)
    def send_secret(self):
        value=self.secret.text();self.secret.clear()
        identity=self.identity.text() if self.auth_mode=='username_password' else ''
        if identity:self.identity.clear();self.command('credentials',value=value,identity=identity)
        else:self.command('secret',value=value)
    def start_run(self):
        url=self.url.text().strip();source=self.source.text().strip()
        if not url and not source:QMessageBox.information(self,'Target needed','Enter a URL or choose a source project folder.');return
        if url:
            from policy import validate_url
            try:validate_url(url)
            except ValueError as e:QMessageBox.warning(self,'URL',str(e));return
        self.checks=[];self.table.setRowCount(0);self.logs.clear();self.pending=b'';self.progress.setValue(0);self.folder=None;self.auth.hide()
        self.start.setEnabled(False);self.stop.setEnabled(True);self.url.setEnabled(False);self.source.setEnabled(False)
        self.proc=QProcess(self);self.proc.setProgram(sys.executable);self.proc.setArguments(['-u',str(Path(__file__).with_name('engine.py'))]);self.proc.setWorkingDirectory(str(Path(__file__).parent))
        self.proc.readyReadStandardOutput.connect(self.read_output);self.proc.readyReadStandardError.connect(self.read_error);self.proc.finished.connect(self.worker_finished);self.proc.errorOccurred.connect(self.worker_error)
        self.proc.start()
        if not self.proc.waitForStarted(5000):self.worker_error();return
        self.proc.write((json.dumps({'url':url,'source':source})+'\n').encode())
    def read_error(self):
        # Third-party process text is not copied into logs: it can contain source secrets.
        self.proc.readAllStandardError()
    def read_output(self):
        self.pending+=bytes(self.proc.readAllStandardOutput())
        while b'\n' in self.pending:
            line,self.pending=self.pending.split(b'\n',1)
            try:self.handle_worker_event(json.loads(line))
            except (ValueError,TypeError,KeyError):pass
    def handle_worker_event(self,e):
        import html
        if e.get('type')=='quality_baseline':self.quality_rows=e['checks'];self.render_quality();return
        if e.get('type')=='quality_update':
            self.quality_rows=[e['check'] if row['id']==e['check']['id'] else row for row in self.quality_rows];self.render_quality();return
        typ=e['type']
        if typ=='started':self.folder=Path(e['folder']);self.location.setText('Run '+e['run_id'])
        elif typ=='progress':
            self.phase.setText(e['phase']);self.message.setText(e['message']);self.logs.append(html.escape(e['time']+'  '+e['phase']+'  '+e['message']))
            if e.get('percent') is not None:self.progress.setValue(max(self.progress.value(),int(e['percent'])))
        elif typ=='check':
            c=e['check'];self.checks.append(c);row=self.table.rowCount();self.table.insertRow(row)
            values=[c['id']+' / '+c['status'],c['category'],c['module'],c['title'],c['severity']]
            for col,val in enumerate(values):
                item=QTableWidgetItem(val);self.table.setItem(row,col,item)
            color={'Passed':'#0b9a6b','Failed':'#d84c5e','Needs Review':'#b77a12','Blocked':'#7257ee','Skipped':'#8b98ad'}[c['status']]
            self.table.item(row,0).setForeground(QColor(color));self.table.scrollToBottom()
            self.kpis['Total'].setText(str(len(self.checks)))
            for status in ('Passed','Failed','Needs Review','Blocked'):self.kpis[status].setText(str(sum(c['status']==status for c in self.checks)))
            self.filter_rows()
        elif typ=='auth':
            self.auth.show();self.auth_note.setText(e['message']);self.auth_note.setStyleSheet('color:#b33349;' if e.get('error') else 'color:#7b879e;')
            self.auth_mode=e.get('mode','');busy=bool(e.get('busy'))
            self.identity.setPlaceholderText(e.get('identity_caption','Username / phone'));self.secret.setPlaceholderText(e.get('code_caption','OTP / password'))
            self.identity.setEnabled(not busy and bool(e.get('allow_identity',True)));self.secret.setEnabled(not busy and bool(e.get('allow_code',True)))
            self.secret.setEchoMode(QLineEdit.Normal if e.get('stage')=='otp' else QLineEdit.Password)
            self.auth_identity_button.setText(e.get('identity_action','Continue'));self.auth_code_button.setText(e.get('submit_caption','Submit'))
            self.auth_identity_button.setEnabled(self.identity.isEnabled());self.auth_code_button.setEnabled(self.secret.isEnabled());self.auth_continue_button.setEnabled(not busy)
        elif typ=='auth_done':self.auth.hide();self.secret.clear();self.identity.clear()
        elif typ=='report_ready':
            self.folder=Path(e['file']).parent;self.phase.setText('Report ready');self.message.setText('PDF report is ready to download.');self.progress.setValue(99);self.location.setText('PDF report ready.')
        elif typ=='report_failed':
            self.phase.setText('Report generation failed');self.message.setText(e.get('message','PDF generation failed.'))
        elif typ=='finished':
            self.folder=Path(e['folder']);failure=e.get('report_error','');self.phase.setText('Report generation failed' if failure else e['state']);self.message.setText(failure or 'PDF report is ready.');self.progress.setValue(100);self.auth.hide();self.location.setText('Recover saved results' if failure else 'PDF report ready.')
    def filter_rows(self):
        query=self.search.text().lower();status=self.status_filter.currentText()
        for i,c in enumerate(self.checks):self.table.setRowHidden(i,(status!='All outcomes' and c['status']!=status) or query not in (' '.join([c['module'],c['title'],c['category'],c['actual']])).lower())
    def details(self):
        import html
        row=self.table.currentRow()
        if row<0 or row>=len(self.checks):return
        c=self.checks[row];content=f"<h3>{html.escape(c['id']+' · '+c['title'])}</h3>"
<<<<<<< HEAD
        for label,key in [('Outcome','status'),('Expected','expected'),('Actual','actual'),('Expected-result source','expectation_source'),('Confidence','confidence')]:
=======
        for label,key in [('Outcome','status'),('Expected','expected'),('Actual','actual'),('Expected-result source','expectation_source'),('Confidence','confidence'),('Recommended action','remediation')]:
>>>>>>> origin/main
            if c[key]:content+='<p><b>'+label+':</b> '+html.escape(str(c[key]))+'</p>'
        for e in c['evidence']:
            if e.startswith('evidence/'):content+='<p><a href="'+html.escape(e)+'">Open screenshot: '+html.escape(e)+'</a></p>'
            else:content+='<p>Evidence: '+html.escape(e)+'</p>'
        self.detail.setHtml(content)
    def worker_finished(self,code=0,status=None):
        self.read_output();self.start.setEnabled(True);self.stop.setEnabled(False);self.url.setEnabled(True);self.source.setEnabled(True);self.auth.hide()
        if self.progress.value()<100:self.message.setText('Worker exited. Available result journals remain in the run folder; use Recover journal for reports.')
    def worker_error(self,*args):
        self.start.setEnabled(True);self.stop.setEnabled(False);self.url.setEnabled(True);self.source.setEnabled(True);self.message.setText('Worker could not start. Open the run folder or retry the application.')
    def open_path(self,path):
        if not path:return
        path=Path(path);path.mkdir(parents=True,exist_ok=True) if not path.suffix else None
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
    def download_pdf(self):
        import shutil
        source=self.folder/'AuditPilot_Report.pdf' if self.folder else None
        if not source or not source.is_file():
            QMessageBox.information(self,'Report','PDF report will be available after testing.');return
        target,_=QFileDialog.getSaveFileName(self,'Save PDF report','AuditPilot_Report.pdf','PDF files (*.pdf)')
        if target:
            if not target.lower().endswith('.pdf'):target+='.pdf'
            try:
                if Path(target).resolve()!=source.resolve():shutil.copy2(source,target)
            except OSError as e:QMessageBox.warning(self,'Report',str(e))
    def open_report(self,name):
        if self.folder and (self.folder/name).exists():self.open_path(self.folder/name)
        else:QMessageBox.information(self,'Report','Reports become available after an assessment finishes.')
    def open_evidence(self,name):
        if self.folder:
            p=(self.folder/name).resolve()
            if p.is_relative_to(self.folder.resolve()) and p.exists():self.open_path(p)
    def recover(self):
        folder=QFileDialog.getExistingDirectory(self,'Select an assessment folder',str(data_root()/'runs'))
        if not folder:return
        try:
            from recovery import recover
            recover(Path(folder),pdf_only=True);self.folder=Path(folder);QMessageBox.information(self,'Recovered','Partial PDF report generated from saved results.')
        except Exception as e:QMessageBox.warning(self,'Recovery',str(e)[:300])
    def closeEvent(self,event):
        if self.proc and self.proc.state()!=QProcess.NotRunning:
            self.command('cancel');self.hide()
            # Leave the event loop alive while the worker saves partial results.
            self.proc.finished.connect(QApplication.instance().quit)
            event.ignore();return
        event.accept()

class WorkspaceHost(QMainWindow):
    """The EXE and desktop entry point open the shared document workspace."""
    def __init__(self):
        super().__init__()
        from workspace_host import WorkspaceService
        self.service=WorkspaceService();self.service.start()
        self.setWindowTitle('AuditPilot workspace');self.resize(570,255)
        panel=QWidget();layout=QVBoxLayout(panel);layout.setContentsMargins(24,20,24,20)
        title=QLabel('AuditPilot is running');title.setObjectName('title');layout.addWidget(title)
        note=QLabel('Use the browser workspace for document upload, testing, issues and reports. Keep this window open; closing it stops the local workspace and saves available results.')
        note.setWordWrap(True);layout.addWidget(note)
        address=QLabel(self.service.url);address.setTextInteractionFlags(Qt.TextSelectableByMouse);layout.addWidget(address)
        buttons=QHBoxLayout();open_button=QPushButton('Open workspace');open_button.clicked.connect(self.open_workspace);buttons.addWidget(open_button)
        close_button=QPushButton('Stop and close');close_button.clicked.connect(self.close);buttons.addWidget(close_button);layout.addLayout(buttons)
        self.setCentralWidget(panel);QTimer.singleShot(150,self.open_workspace)
    def open_workspace(self):QDesktopServices.openUrl(QUrl(self.service.url))
    def closeEvent(self,event):self.service.close();event.accept()

def main():
    app=QApplication(sys.argv);app.setApplicationName('AuditPilot');app.setOrganizationName('AuditPilot');app.setStyleSheet(STYLE)
    app.setFont(QFont('Segoe UI',10));w=Window() if os.environ.get('AUDITPILOT_LEGACY_QT')=='1' else WorkspaceHost();w.show();sys.exit(app.exec())

if __name__=='__main__':main()
