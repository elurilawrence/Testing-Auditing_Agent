"""Optional SELECT-only verification of records created by the current test run."""
import json,os,re,sqlite3
from pathlib import Path

IDENT=re.compile(r'^[A-Za-z_][A-Za-z0-9_]{0,63}$')
class DatabaseVerifier:
    def __init__(self,path=None):
        path=path or os.environ.get('AUDITPILOT_DB_CONFIG')
        if not path:raise ValueError('Read-only database verification is not configured.')
        self.config=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if self.config.get('environment')!='isolated-testing' or self.config.get('read_only') is not True:raise ValueError('Database verification requires a read-only isolated-testing configuration.')
    def read(self,table,ident,id_column='id',fields=('d_in',)):
        cfg=self.config;names=[table,id_column,*fields]
        if not all(isinstance(x,str) and IDENT.fullmatch(x) for x in names) or table not in cfg.get('allow_tables',[]):raise ValueError('Database table/columns are outside the local verification allowlist.')
        if isinstance(ident,bool) or not isinstance(ident,(str,int)):raise ValueError('Invalid owned record identifier.')
        driver=cfg.get('driver','mysql');db=None
        try:
            if driver=='sqlite':
                db=sqlite3.connect(Path(cfg['database']).resolve().as_uri()+'?mode=ro',uri=True,timeout=3);db.execute('PRAGMA query_only=ON');placeholder='?'
            elif driver=='mysql':
                import pymysql
                db=pymysql.connect(host=cfg.get('host','127.0.0.1'),port=int(cfg.get('port',3306)),user=cfg['user'],password=cfg['password'],database=cfg['database'],connect_timeout=3,read_timeout=3,write_timeout=3,autocommit=False)
                with db.cursor() as c:c.execute('SET SESSION TRANSACTION READ ONLY');c.execute('START TRANSACTION READ ONLY')
                placeholder='%s'
            else:raise ValueError('Unsupported verification database driver.')
            sql='SELECT '+','.join('`'+x+'`' for x in fields)+' FROM `'+table+'` WHERE `'+id_column+'`='+placeholder+' LIMIT 2'
            cursor=db.cursor();cursor.execute(sql,(ident,));rows=cursor.fetchall();cursor.close()
            if len(rows)>1:raise ValueError('Database identifier is not unique.')
            return dict(zip(fields,rows[0])) if rows else None
        finally:
            if db:db.rollback();db.close()
