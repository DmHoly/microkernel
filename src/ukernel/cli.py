import argparse
import getpass
import json
from pathlib import Path
from importlib.metadata import entry_points
import re
import uvicorn
from .core import create_app
from .security import password_hash

def main():
    parser=argparse.ArgumentParser(prog='ukernel'); sub=parser.add_subparsers(dest='command',required=True)
    init=sub.add_parser('init'); init.add_argument('directory')
    for name in ('run','check','modules','user-add'):
        p=sub.add_parser(name); p.add_argument('--config',default='soft.toml')
        if name=='run': p.add_argument('--port',type=int,default=8000); p.add_argument('--host',default='127.0.0.1')
        if name=='user-add': p.add_argument('username'); p.add_argument('--permission',action='append',default=[])
    new=sub.add_parser('new-plugin'); new.add_argument('id'); new.add_argument('--parent'); new.add_argument('--directory',default='plugins')
    args=parser.parse_args()
    if args.command=='init':
        p=Path(args.directory); p.mkdir(parents=True,exist_ok=True)
        with (p/'soft.toml').open('x') as f: f.write('[soft]\nname = '+json.dumps(p.name)+'\n[plugins]\nenabled = []\n[theme]\nprimary = "#2563eb"\n[auth]\nenabled = true\n[storage]\npath = ".ukernel/state.sqlite3"\n')
        print('Create your first account with ukernel user-add admin --permission "*" --config',p/'soft.toml'); return
    if args.command=='new-plugin':
        if not re.fullmatch('[a-z][a-z0-9_]*',args.id): parser.error('Use a lowercase Python identifier')
        if args.parent and not re.fullmatch('[a-z][a-z0-9_-]*',args.parent): parser.error('Invalid parent')
        name='uk_'+args.id; p=Path(args.directory)/args.id; package=p/'src'/name; (package/'static').mkdir(parents=True,exist_ok=False)
        (p/'pyproject.toml').write_text(f'''[build-system]\nrequires = ["setuptools>=65"]\nbuild-backend = "setuptools.build_meta"\n[project]\nname = "ukernel-{args.id}"\nversion = "0.1.0"\nrequires-python = ">=3.11"\ndependencies = ["ukernel>=0.2,<0.3"]\n[project.entry-points."ukernel.modules"]\n{args.id} = "{name}:module"\n[tool.setuptools.package-data]\n{name} = ["static/*"]\n''')
        (package/'__init__.py').write_text(f'''from pathlib import Path\nfrom ukernel import Module\n\ndef setup(ctx):\n    @ctx.router.get('/hello')\n    def hello(): return {{'message': 'Hello from {args.id}'}}\n\ndef module():\n    return Module({args.id!r}, {args.id.title()!r}, kind={'leaf' if args.parent else 'branch'!r}, parent={args.parent!r}, assets=Path(__file__).parent/'static', setup=setup)\n''')
        (package/'static'/'app.js').write_text("export async function mount(root,ui){const result=await ui.api('hello');root.append(ui.element('h1',result.message));}\n")
        print(f'pip install -e {p}; then enable {args.id} in soft.toml'); return
    if args.command=='modules':
        for ep in entry_points(group='ukernel.modules'): print(ep.name,ep.value)
        return
    app=create_app(args.config)
    if args.command=='check':
        print('Valid composition:',', '.join(m.id for m in app.state.modules));return
    if args.command=='user-add':
        password=getpass.getpass('Password: ')
        if len(password)<12 or len(password)>256 or password!=getpass.getpass('Confirm: '): parser.error('Passwords must match and contain 12–256 characters')
        users=app.state.store.scope('_users')
        def create(old):
            if old is not None: raise ValueError('User already exists')
            return {'password':password_hash(password),'permissions':args.permission}
        users.update(args.username,create);return
    if args.host not in ('127.0.0.1','localhost','::1'):
        import tomllib
        with open(args.config,'rb') as f: cfg=tomllib.load(f)
        if not cfg.get('auth',{}).get('enabled',True): parser.error('Authentication required for non-loopback binding')
        if not cfg.get('auth',{}).get('secure_cookie',False): parser.error('Enable secure_cookie and use a TLS reverse proxy for non-loopback binding')
    uvicorn.run(app,host=args.host,port=args.port)
