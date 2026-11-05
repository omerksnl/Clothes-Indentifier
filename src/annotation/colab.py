"""Colab runtime helpers. Credentials and server state stay in private Drive."""
from __future__ import annotations
from contextlib import closing
import hashlib,json,os,secrets,shutil,sqlite3,subprocess,tempfile,threading,time,zipfile
from pathlib import Path
import requests
from .schema import ROOT,label_config,prepare_tasks
from .startup import wait_for_server


class Session:
    def __init__(self,python,workspace,root=ROOT,port=8080):
        self.python=str(python);self.workspace=Path(workspace);self.root=Path(root);self.port=port
        self.workspace.mkdir(parents=True,exist_ok=True)
        workspace_id=hashlib.sha256(str(self.workspace.resolve()).encode()).hexdigest()[:12]
        self.local=Path(tempfile.gettempdir())/f'clothes-labelstudio-{workspace_id}'
        self.state=self.local/'state';self.state.mkdir(parents=True,exist_ok=True)
        self.base=f'http://127.0.0.1:{port}';self.process=None;self.stop_event=threading.Event();self.last_backup=None;self.backup_error=None
        self.session_password=None
        self.lock=threading.Lock()
        self.http=requests.Session();self.http.trust_env=False
        secret_file=self.workspace/'runtime_secrets.json'
        if secret_file.exists():self.secret=json.loads(secret_file.read_text())
        else:
            self.secret={'token':secrets.token_hex(20),'django_key':secrets.token_urlsafe(48)}
            secret_file.write_text(json.dumps(self.secret))
            try:secret_file.chmod(0o600)
            except OSError:pass  # Drive mounts manage permissions themselves.
        self.headers={'Authorization':'Token '+self.secret['token']}
        self.task_file=self.workspace/'tasks.json'
        self.tasks=json.loads(self.task_file.read_text()) if self.task_file.exists() else prepare_tasks(root)
        if not self.tasks:raise ValueError('The shared project has no products.')
        if not self.task_file.exists():self.task_file.write_text(json.dumps(self.tasks,ensure_ascii=False),encoding='utf-8')

    def request(self,method,path,**kwargs):
        response=self.http.request(method,self.base+path,headers=self.headers,timeout=120,**kwargs)
        response.raise_for_status();return response.json() if response.content else None

    def restore(self):
        archive=self.workspace/'server_state.zip'
        if not archive.exists():return
        if any(self.state.iterdir()):return
        with zipfile.ZipFile(archive) as z:
            if z.testzip():raise ValueError('Backup is damaged; do not overwrite it.')
            for name in z.namelist():
                if not (self.state/name).resolve().is_relative_to(self.state.resolve()):raise ValueError('Unsafe backup path.')
            z.extractall(self.state)

    def start(self,public_url=None):
        if self.process and self.process.poll() is None:return self.project_id
        self.session_password=secrets.token_urlsafe(18)
        try:return self._start(self.session_password,public_url)
        except BaseException:
            self.stop_event.set()
            if self.process and self.process.poll() is None:
                self.process.terminate();self.process.wait(timeout=30)
            if getattr(self,'log_handle',None):self.log_handle.close()
            self.session_password=None
            raise

    def _start(self,password,public_url=None):
        if self.process and self.process.poll() is None:return self.project_id
        self.restore();self.local.mkdir(exist_ok=True)
        env=os.environ.copy();env.update({'LABEL_STUDIO_BASE_DATA_DIR':str(self.state),
          'LABEL_STUDIO_USERNAME':'shared@clothing.local','LABEL_STUDIO_PASSWORD':password,
          'LABEL_STUDIO_USER_TOKEN':self.secret['token'],'LABEL_STUDIO_ENABLE_LEGACY_API_TOKEN':'true',
          'SECRET_KEY':self.secret['django_key'],'DISABLE_SIGNUP_WITHOUT_LINK':'true',
          'LABEL_STUDIO_LOCAL_FILES_SERVING_ENABLED':'true','LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT':str(self.root),
          'LABEL_STUDIO_HOST':public_url or self.base,'CSRF_TRUSTED_ORIGINS':public_url or self.base,
          'COLLECT_ANALYTICS':'false','SENTRY_DSN':'','FRONTEND_SENTRY_DSN':''})
        # Child credentials use the environment, never command-line arguments.
        # Only the generated temporary login password is shown by the notebook.
        self.log_handle=(self.local/'server.log').open('a',encoding='utf-8')
        print('Label Studio başlatılıyor; kayıtlı çalışma yükleniyor...',flush=True)
        self.process=subprocess.Popen([self.python,'-u','-m','src.annotation.server_entry','start','--no-browser','--port',str(self.port)],cwd=self.root,env=env,stdout=self.log_handle,stderr=subprocess.STDOUT)
        wait_for_server(self.process,self.base,self.local/'server.log',secrets=(password,*self.secret.values()),http=self.http)
        projects=self.request('GET','/api/projects/?page_size=100')
        projects=projects.get('results',[]) if isinstance(projects,dict) else projects
        title='Clothing review'
        project=next((p for p in projects if p['title']==title),None)
        if project is None:
            project=self.request('POST','/api/projects/',json={'title':title,'label_config':label_config(),'show_collab_predictions':True,'maximum_annotations':1})
            self.project_id=project['id']
            self.request('POST',f'/api/projects/{self.project_id}/import',json=self.tasks)
        else:
            self.project_id=project['id']
            info=self.request('GET',f'/api/projects/{self.project_id}/')
            if info.get('task_number')!=len(self.tasks):raise ValueError('Saved project task count differs from its task snapshot. Do not reimport; inspect the workspace.')
            config = label_config()
            if info.get('label_config') != config:
                self.request('PATCH', f'/api/projects/{self.project_id}/', json={'label_config': config})
        storages=self.request('GET',f'/api/storages/localfiles/?project={self.project_id}')
        image_root=str(self.root/'data/raw/images/zara')
        if not any(s.get('path')==image_root for s in storages):
            # Register permission to serve images, but never sync/import the
            # whole directory: only this member's prepared tasks are assigned.
            self.request('POST','/api/storages/localfiles/',json={'project':self.project_id,'path':image_root,'use_blob_urls':True,'recursive_scan':False})
        print(f'Proje hazır: {len(self.tasks)} ürün. Drive yedeği alınıyor...',flush=True)
        self.backup()
        if not getattr(self,'worker',None) or not self.worker.is_alive():
            self.stop_event.clear();self.worker=threading.Thread(target=self._periodic_backup,daemon=True);self.worker.start()
        return self.project_id

    def export_tasks(self):
        return self.request('GET',f'/api/projects/{self.project_id}/export?exportType=JSON&download_all_tasks=true')

    def backup(self):
        with self.lock:
            with tempfile.TemporaryDirectory() as temp:
                dest=Path(temp)/'state';dest.mkdir()
                for path in self.state.rglob('*'):
                    if not path.is_file() or path.name.endswith(('-wal','-shm','-journal')):continue
                    target=dest/path.relative_to(self.state);target.parent.mkdir(parents=True,exist_ok=True)
                    if path.suffix in {'.sqlite3','.sqlite','.db'}:
                        with closing(sqlite3.connect(path)) as src,closing(sqlite3.connect(target)) as db:src.backup(db)
                    else:shutil.copy2(path,target)
                archive=Path(shutil.make_archive(str(Path(temp)/'server_state'),'zip',dest))
                staged=self.workspace/'server_state.tmp';shutil.copyfile(archive,staged);os.replace(staged,self.workspace/'server_state.zip')
            self.last_backup=time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime());self.backup_error=None

    def _periodic_backup(self):
        while not self.stop_event.wait(60):
            try:self.backup()
            except Exception as exc:self.backup_error=str(exc)

    def export(self,destination):
        from .review import export_bundle
        data=self.export_tasks()
        # Keep raw results private for recovery; the delivery zip excludes them.
        (self.workspace/'last_export.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        result=export_bundle(data,self.tasks,destination,self.root,'shared')
        self.backup();return result

    def close(self):
        self.stop_event.set()
        if getattr(self,'worker',None):self.worker.join(timeout=120)
        if self.process and self.process.poll() is None:
            self.backup();self.process.terminate();self.process.wait(timeout=30)
        if getattr(self,'log_handle',None):self.log_handle.close()
