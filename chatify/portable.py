"""Explicit app-only export. Never copy a workspace or its database wholesale."""
import copy
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
import yaml
from . import schema, theme, prompts
from .path_safety import canonical_local_root

class ExportError(ValueError):
    pass

MAX_BYTES = 64 * 1024 * 1024
DOC_TYPES = {'.md', '.txt', '.json', '.csv', '.pdf'}
PRIVATE = {'secrets', 'credentials', 'accounts', 'sessions', 'uploads', 'private'}
SECRET_KEYS = re.compile(r'^(api_key|key|password|secret|token|authorization|cookie|headers|credentials|dsn)$', re.I)

def _check_values(value):
    if isinstance(value, dict):
        for k, v in value.items():
            if SECRET_KEYS.fullmatch(str(k)) and v:
                raise ExportError('Remove inline credentials before exporting; use environment-variable names instead.')
            _check_values(v)
    elif isinstance(value, list):
        for v in value: _check_values(v)
    elif isinstance(value, str) and '://' in value:
        try:
            u = urlsplit(value)
            if u.username or u.password or re.search(r'(?:[?&])(api_key|key|token|secret|password)=', value, re.I):
                raise ExportError('A configured URL contains credentials. Use an environment variable instead.')
        except ExportError:
            raise
        except ValueError:
            raise ExportError("A configured URL is invalid.")

def _state_folder(cfg):
    path = cfg['storage']['path']
    if path == ':memory:' or '://' in path: return None
    p = Path(path)
    return (p if p.is_absolute() else Path(cfg.get('_dir', '.')) / p).absolute().parent

def _safe_doc(p, root):
    parts = p.relative_to(root).parts
    return not any(x.startswith('.') or x.lower() in PRIVATE for x in parts) and not any(
        re.search(r'(secret|credential|password|token|api[_-]?key)', x, re.I) for x in parts)

def bundle(cfg, theme_value=None, prompt_value=None,include_keys=False, include_docs=True, review_history=None, draft_owner=None):
    """Returns ZIP bytes and a manifest; only configured local evidence is copied.

    include_docs=False bundles every local_files source as an empty folder: on a
    hosted multi-visitor demo a launched workspace's relative source paths resolve
    against the SHARED app's directory, so copying them hands each visitor the
    hosting app's own documents (live demo 2026-10-25: guest workspaces answered
    domain questions with the host's seeded Chatify guide). Guests add their own
    documents inside the running workspace instead."""
    # Secret-bearing values are an export refusal first, even when the same
    # block is also schema-invalid (e.g. an http_json source with no URL).
    _check_values({k: v for k, v in cfg.items() if k in set(schema.DEFAULTS)|{'appearance','pipeline_prompts','helper_drafts','api_suggestions'}})
    clean = schema.validate({k: copy.deepcopy(v) for k, v in cfg.items() if k in set(schema.DEFAULTS)|{'appearance','pipeline_prompts','helper_drafts','api_suggestions'}})
    if state_folder := _state_folder(cfg):
        budget_path = state_folder / 'budget.json'
        if budget_path.exists():
            from .budget import clean as clean_budget
            clean['budget'] = clean_budget(json.loads(budget_path.read_text()))
    _check_values(clean)
    base = Path(cfg.get('_dir', '.')).absolute()
    state = _state_folder(cfg)
    if state is not None:
        state = canonical_local_root(state)
    clean['storage'] = {'path': 'data/chatify.db'}
    clean['server']['host'] = '127.0.0.1'
    files = {}
    warnings = (['Local source documents are included. Review them before sharing.']
                if include_docs else
                ['Local source documents are NOT included; add documents inside the workspace.'])
    warnings += ['Keys, accounts, conversations, uploads, caches and saved looks are not included.',
                'Remote sources, fonts and background URLs still require their original services.']
    # Carry only the dedicated history sidecars, not arbitrary workspace files.
    # They remain unverified text and cannot clear current runtime checks.
    for name in ('REVIEW-HISTORY.txt','FINAL-REVIEW-CONCERNS.txt'):
        if review_history is not None:
            data=review_history.get(name)
            if data is None:continue
            if not isinstance(data,bytes) or len(data)>65536:raise ExportError('Review history must be UTF-8 bytes under 64 KB')
            try:data.decode('utf-8')
            except UnicodeDecodeError:raise ExportError('Review history must be UTF-8: '+name) from None
            files[name]=data
            warnings.append('Unverified historical review included in '+name+'. Not current validation.')
            continue
        path=base/name
        if path.is_symlink():raise ExportError('Review history must not be a symlink: '+name)
        if not path.exists():continue
        if not path.is_file() or path.stat().st_size>65536:raise ExportError('Review history exceeds 64 KB or is not a file: '+name)
        data=path.read_bytes()
        if len(data)>65536:raise ExportError('Review history exceeds 64 KB: '+name)
        try:data.decode('utf-8')
        except UnicodeDecodeError:raise ExportError('Review history must be UTF-8: '+name) from None
        files[name]=data
        warnings.append('Unverified earlier review findings included in '+name+'. Editing, saving and import do not clear them; this is not current validation.')
    used = 0
    for i, source in enumerate(clean['sources']):
        if source['type'] != 'local_files':
            if source['type'] == 'python':
                mod=source['entry'].partition(':')[0]
                path=base / (mod.replace('.','/')+'.py')
                if not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*',mod) or not path.is_file() or path.is_symlink():
                    raise ExportError('Python connector %s must be a local module file to share.' % source['id'])
                data=path.read_bytes()
                if len(data)>200000:raise ExportError('Python connector is too large to review')
                files[mod.replace('.','/')+'.py']=data
                warnings.append('Python connector code is included. Review it before running; install its dependencies separately.')
            continue
        root = Path(source.get('path', 'docs'))
        root = root if root.is_absolute() else base / root
        if not include_docs:
            # Hosted workspace launch: keep the source runnable but empty; never
            # copy the shared app's documents into a guest workspace bundle.
            source['path'] = 'assets/source-%d' % (i + 1)
            files[source['path'] + '/'] = b''
            continue
        root = canonical_local_root(root)
        if root.is_symlink() or not root.is_dir() or root.resolve() != root:
            raise ExportError('Local source %s must be an existing, non-symlink directory.' % source['id'])
        if state and root == state:
            raise ExportError('Local source %s points at the private state directory.' % source['id'])
        target = 'assets/source-%d' % (i + 1)
        source['path'] = target
        for p in sorted(root.rglob('*')):
            if p.is_symlink(): raise ExportError('Local source %s contains a symlink; remove it before exporting.' % source['id'])
            if not p.is_file() or p.suffix.lower() not in DOC_TYPES: continue
            if not _safe_doc(p, root) or (state and (p == state or state in p.parents)):
                raise ExportError('Local source %s contains a private-looking file. Move it out before exporting.' % source['id'])
            size = p.stat().st_size
            if used + size > MAX_BYTES: raise ExportError('Local assets exceed the 64 MB export limit.')
            data = p.read_bytes(); used += len(data)
            if used > MAX_BYTES: raise ExportError('Local assets exceed the 64 MB export limit.')
            files[target + '/' + p.relative_to(root).as_posix()] = data
        # Keep empty sources runnable after extraction.
        if not any(k.startswith(target + '/') for k in files):
            files[target + '/'] = b''
    if theme_value is None:
        theme_value = theme.ThemeStore(str(state),cfg["app"]).value if state else {}
    clean['appearance']=theme.clean(theme_value)
    files['data/theme.json'] = json.dumps(clean['appearance'], indent=2).encode()
    if prompt_value is None:
        prompt_value = prompts.PromptStore(str(state) if state else '')._load()
    pv = prompt_value if isinstance(prompt_value, dict) else {}
    pv = {'text': {k: v for k, v in (pv.get('text') or {}).items() if k in prompts.STAGES and isinstance(v, str) and len(v) <= prompts.MAX_LEN},
          'on': {k: bool(v) for k, v in (pv.get('on') or {}).items() if k in prompts.STAGES and prompts.STAGES[k]['optional']}}
    pv['text']={k:pv['text'].get(k) or v['default'] or clean['prompt']['system'] for k,v in prompts.STAGES.items()}
    clean['pipeline_prompts']=pv
    files['data/prompts.json'] = json.dumps(pv, indent=2).encode()
    if state:
        from .editstate import drafts
        helper_drafts=drafts(state)
        if helper_drafts:
            _check_values(helper_drafts)
            clean['helper_drafts']=helper_drafts
            files['data/code-drafts.json']=json.dumps(helper_drafts).encode()
    if draft_owner is not None:
        from .builddrafts import BuildDrafts
        if include_keys or not state:
            raise ExportError('Taking a workspace home requires a key-free local snapshot.')
        _check_values(clean)
        drafts = BuildDrafts(state)
        directory = drafts._dir(draft_owner)
        if directory.resolve() != directory.absolute():
            raise ExportError('Draft storage must not use symlinks.')
        for record in drafts.list(draft_owner):
            ident = record['id']
            if drafts._path(draft_owner, ident).is_symlink():
                raise ExportError('A saved draft is a symlink.')
            text = drafts.get(draft_owner, ident)['yaml']
            _check_values(yaml.safe_load(text))
            data = text.encode()
            used += len(data)
            if used > MAX_BYTES:
                raise ExportError('Saved drafts and documents exceed the export limit.')
            files['drafts/' + ident + '.yaml'] = data
        warnings.append('Saved builder drafts are YAML copies in drafts/ when present. Helper drafts are not installed.')
    if include_keys:
        from .keybundle import export_keys
        keys=export_keys(cfg)
        if keys:clean['api_keys']=keys
        warnings.append('SENSITIVE: this bundle contains selected saved API keys. Anyone receiving it can use them. Share only with a trusted recipient; revoke after sharing.')
    files['app.yaml'] = yaml.safe_dump(clean, sort_keys=False, allow_unicode=True).encode()
    envs = set()
    def env_names(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if str(k).endswith('_env') and isinstance(x, str) and x: envs.add(x)
                elif k == 'header_env' and isinstance(x, dict): envs.update(str(n) for n in x.values())
                else: env_names(x)
        elif isinstance(v, list):
            for x in v: env_names(x)
    env_names(clean)
    manifest = {'format': 'chatify-app', 'version': 1, 'required_env': sorted(envs), 'warnings': warnings,
                'files': {k: {'bytes': len(v), 'sha256': hashlib.sha256(v).hexdigest()} for k, v in sorted(files.items())}}
    files['manifest.json'] = json.dumps(manifest, indent=2).encode()
    files['README.txt'] = ('Chatify portable app\n\nExtract into a new empty directory. With Chatify installed, run from that directory:\n'
                           'python -m chatify validate app.yaml\npython -m chatify run app.yaml\n\n'
                           'Or open Configuration → Load and share Nerds and review the ZIP.\n'
                           'Set these environment variables yourself: ' + (', '.join(sorted(envs)) or 'none declared') + '\n\n' + '\n'.join(warnings) + '\n').encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()): z.writestr(name, data)
    return out.getvalue(), manifest

def _saved_sources(sources, state):
    """Apply the same source choices as server startup without loading connectors."""
    from .pipeline import Engine
    from .websearch import PROVIDERS
    web, catalog = state / 'websource.json', state / 'catalog.json'
    if web.is_file():
        saved = json.loads(web.read_text())
        providers = [p for p in (saved.get('providers') or [saved.get('provider')]) if p in PROVIDERS]
        sources = [s for s in sources if s['type'] != 'web_search']
        if saved.get('on') and providers:
            sources.append(Engine.web_source(providers))
    if catalog.is_file():
        types = dict.fromkeys(json.loads(catalog.read_text()).get('types') or [])
        sources = [s for s in sources if s['type'] not in Engine.CATALOG or s['type'] in types]
        existing = {s['type'] for s in sources}
        sources.extend(Engine.catalog_source(t) for t in types if t in Engine.CATALOG and t not in existing)
    return sources

def generated_bundle(folder, owner):
    """Export only the child workspace, never paths relative to its parent app."""
    folder = Path(folder).absolute()
    app = folder / 'app.yaml'
    state = folder / 'data'
    if folder.resolve() != folder or app.is_symlink() or state.is_symlink():
        raise ExportError('Workspace files must not use symlinks.')
    for name in ('budget.json', 'prompts.json', 'theme.json', 'code-drafts.json', 'websource.json', 'catalog.json'):
        if (state / name).is_symlink():
            raise ExportError('Workspace settings must not use symlinks.')
    cfg = schema.validate(yaml.safe_load(app.read_text(encoding='utf-8')))
    from .launcher import pick_port
    cfg['server']['port'] = pick_port(schema.DEFAULTS['server']['port'])
    cfg['sources'] = _saved_sources(cfg['sources'], state)
    cfg['_dir'] = str(folder)
    if cfg['storage']['path'] != 'data/chatify.db':
        raise ExportError('Workspace storage has changed. Review the configuration before exporting.')
    for source in cfg['sources']:
        if source['type'] == 'python':
            raise ExportError('Use the reviewed export for apps with installed Python connectors.')
        if source['type'] == 'local_files':
            root = folder / source.get('path', 'docs')
            if not root.resolve().is_relative_to(folder) or root.resolve() == folder:
                raise ExportError('Local sources must stay inside this workspace.')
    payload, _ = bundle(cfg, draft_owner=owner, review_history={})
    return payload

def export_app(path, destination):
    cfg = schema.load(str(path))
    dest = Path(destination)
    data, manifest = bundle(cfg)
    with dest.open('xb') as f: f.write(data)
    return manifest
