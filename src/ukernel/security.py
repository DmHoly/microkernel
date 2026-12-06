"""Local accounts, salted scrypt passwords, revocable opaque cookie sessions."""
import hashlib, hmac, secrets, time
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse

COOKIE='ukernel_session'

def password_hash(password, salt=None):
    salt=bytes.fromhex(salt) if salt else secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+':'+digest.hex()

def verify(password, encoded):
    try: return hmac.compare_digest(password_hash(password,encoded.split(':')[0]),encoded)
    except (ValueError,TypeError): return False

class Login(BaseModel):
    username:str=Field(min_length=1,max_length=128)
    password:str=Field(min_length=1,max_length=256)

class Security:
    def __init__(self, store, cfg):
        self.store=store; self.enabled=cfg.get('enabled',True); self.secure=cfg.get('secure_cookie',False)
        self.ttl=int(cfg.get('session_seconds',28800)); self.users=store.scope('_users')
        if not 60<=self.ttl<=604800: raise ValueError('Invalid session duration')
        self.dummy=password_hash(secrets.token_hex(16))

    def principal(self, request):
        if not self.enabled: return {'username':'local','permissions':['*']}
        raw=request.cookies.get(COOKIE,'')
        if not raw or len(raw)>128: return None
        with self.store.transaction() as db:
            row=db.execute('SELECT username FROM sessions WHERE token=? AND expires>?',(self.digest(raw),int(time.time()))).fetchone()
        if not row: return None
        u=self.users.get(row[0]); return {'username':row[0],'permissions':u['permissions']} if u else None

    @staticmethod
    def digest(raw): return hashlib.sha256(raw.encode()).hexdigest()

    def require(self, request:Request, permission=None):
        p=self.principal(request)
        if not p: raise HTTPException(401,'Authentication required')
        if permission and '*' not in p['permissions'] and permission not in p['permissions']: raise HTTPException(403,'Permission denied')
        return p

    def install(self,app):
        @app.middleware('http')
        async def security_headers(request,call_next):
            # Custom header prevents cross-origin form submissions; no CORS enabled.
            if request.method not in ('GET','HEAD','OPTIONS') and request.url.path.startswith(('/api/','/kernel/api/')) and request.headers.get('x-ukernel-request')!='1':
                return JSONResponse({'detail':'Missing request header'},status_code=403)
            response=await call_next(request)
            response.headers['X-Content-Type-Options']='nosniff'
            response.headers['X-Frame-Options']='DENY'
            response.headers['Referrer-Policy']='same-origin'
            response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
            if request.url.path.startswith(('/api/','/kernel/api/')): response.headers['Cache-Control']='no-store'
            return response

        @app.get('/kernel/api/session')
        def session(request:Request): return {'enabled':self.enabled,'user':self.principal(request)}

        @app.post('/kernel/api/login')
        def login(body:Login, request:Request):
            u=self.users.get(body.username)
            valid=verify(body.password,u['password'] if u else self.dummy)
            if not self.enabled or not u or not valid: raise HTTPException(401,'Invalid credentials')
            token=secrets.token_urlsafe(32)
            with self.store.transaction() as db:
                db.execute('DELETE FROM sessions WHERE expires<=? OR token=?',(int(time.time()),self.digest(request.cookies.get(COOKIE,''))))
                db.execute('INSERT INTO sessions VALUES (?,?,?)',(self.digest(token),body.username,int(time.time())+self.ttl))
            response=JSONResponse({'username':body.username});response.set_cookie(COOKIE,token,httponly=True,secure=self.secure,samesite='strict',max_age=self.ttl,path='/');return response

        @app.post('/kernel/api/logout')
        def logout(request:Request):
            with self.store.transaction() as db: db.execute('DELETE FROM sessions WHERE token=?',(self.digest(request.cookies.get(COOKIE,'')),))
            response=JSONResponse({'ok':True});response.delete_cookie(COOKIE,path='/');return response
