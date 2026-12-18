#!/usr/bin/env python3
"""Install the Congo Prime CMS beside the existing static website.
Run as root on srv2028465. Secrets and data stay outside the Git checkout.
"""
import datetime
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess

ROOT = Path('/opt/congoprime-cms')
SOURCE = Path('/var/lib/docker/volumes/congoprime-git_site/_data')
PROXY = Path('/etc/nginx/sites-enabled/congoprime.com').resolve()
STAMP = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')

def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)

def write(path, content, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    path.chmod(mode)

assert os.geteuid() == 0, 'Run as root'
assert (SOURCE / 'blog-cms/manage.py').is_file(), 'Missing synced CMS source'
assert PROXY.is_file(), 'Missing existing HTTPS proxy'
ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)
ROOT.chmod(0o755)
backup = ROOT / 'backups' / STAMP
backup.mkdir(parents=True, mode=0o700)
shutil.copy2(PROXY, backup / 'nginx.conf')
app = ROOT / 'app'
if app.exists():
    shutil.copytree(app, backup / 'app', ignore=shutil.ignore_patterns('__pycache__'))
def ignore_app_files(directory, names):
    ignored = set(shutil.ignore_patterns('*.sqlite3*', '*backup*', '__pycache__', '*.pyc', '.env')(directory, names))
    if Path(directory) == SOURCE / 'blog-cms':
        ignored.update({'media', 'staticfiles'} & set(names))
    return ignored

shutil.copytree(SOURCE / 'blog-cms', app, dirs_exist_ok=True, ignore=ignore_app_files)
data = ROOT / 'data'
data.mkdir(exist_ok=True)
database = data / 'db.sqlite3'
if database.exists():
    with sqlite3.connect(database) as src, sqlite3.connect(backup / 'db.sqlite3') as dst:
        src.backup(dst)
else:
    seed = SOURCE / 'blog-cms/db.sqlite3'
    assert seed.is_file(), 'Existing CMS database is required for initial deployment'
    with sqlite3.connect(seed) as src, sqlite3.connect(database) as dst:
        src.backup(dst)
for name in ('media', 'static'):
    (data / name).mkdir(exist_ok=True)
if (SOURCE / 'blog-cms/media').exists():
    shutil.copytree(SOURCE / 'blog-cms/media', data / 'media', dirs_exist_ok=True)
site = ROOT / 'site'
if not site.exists():
    shutil.copytree(SOURCE, site, ignore=shutil.ignore_patterns(
        '.git', 'blog-cms', '.env', '.github', 'node_modules', '__pycache__', '*.sqlite3*', '*.pyc'))
env = ROOT / 'cms.env'
if not env.exists():
    write(env, 'DJANGO_SECRET_KEY=' + secrets.token_urlsafe(64) + '\n'
        'DJANGO_SETTINGS_MODULE=congoprime_cms.settings.vps\n'
        'DJANGO_ALLOWED_HOSTS=congoprime.com,www.congoprime.com,localhost,127.0.0.1\n', 0o600)
write(app / 'congoprime_cms/settings/vps.py', """from .base import *
import os
SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
DEBUG = False
ALLOWED_HOSTS = os.environ['DJANGO_ALLOWED_HOSTS'].split(',')
CSRF_TRUSTED_ORIGINS = ['https://congoprime.com', 'https://www.congoprime.com']
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 3600
SESSION_COOKIE_NAME = 'congoprime_cms_session'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': '/data/db.sqlite3', 'OPTIONS': {'timeout': 30}}}
STATIC_ROOT = Path('/data/static')
MEDIA_ROOT = Path('/data/media')
CONGOPRIME_SITE_ROOT = Path('/site')
CONGOPRIME_PREVIEW_ORIGIN = 'https://congoprime.com'
ROOT_URLCONF = 'congoprime_cms.vps_urls'
""")
write(app / 'congoprime_cms/vps_urls.py', """from django.urls import path
from .urls import urlpatterns as cms_patterns
from apps.articles.public import article, listing
urlpatterns = [
    path('blog', listing), path('blog/', listing), path('blog.html', listing),
    path('blog/<slug:slug>', article), path('blog/<slug:slug>/', article),
] + cms_patterns
""")
write(app / 'apps/articles/public.py', """from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe
from .models import Article
from apps.publishing.engine import render_article_html, render_blog_listing_html

@require_safe
def listing(request):
    articles = Article.objects.filter(status=Article.STATUS_PUBLISHED).select_related('author', 'featured_image').prefetch_related('categories', 'tags').order_by('-published_at', '-created_at')
    response = HttpResponse(render_blog_listing_html(articles))
    response['Cache-Control'] = 'no-cache'
    return response

@require_safe
def article(request, slug):
    obj = get_object_or_404(Article.objects.select_related('author', 'featured_image').prefetch_related('categories', 'tags'), slug=slug, status=Article.STATUS_PUBLISHED)
    response = HttpResponse(render_article_html(obj))
    response['Cache-Control'] = 'no-cache'
    return response
""")
write(app / 'Dockerfile', """FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir 'Django>=6.0,<7.0' 'gunicorn>=23,<24' 'Pillow>=11' 'beautifulsoup4>=4.15'
COPY . /app
USER 10001:10001
CMD ["gunicorn", "congoprime_cms.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "2", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-"]
""")
write(ROOT / 'compose.yml', """services:
  cms:
    build: ./app
    restart: unless-stopped
    env_file: cms.env
    ports:
      - "127.0.0.1:8083:8000"
    volumes:
      - ./data:/data
      - ./site:/site
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
""")
for path in (data, site):
    run('chown', '-R', '10001:10001', str(path))
    run('chmod', '-R', 'u+rwX,go+rX', str(path))
database.chmod(0o600)
def compose(*args):
    run('docker', 'compose', '-p', 'congoprime-cms', '-f', str(ROOT / 'compose.yml'), *args)
compose('build')
compose('run', '--rm', 'cms', 'python', 'manage.py', 'migrate', '--noinput')
compose('run', '--rm', 'cms', 'python', 'manage.py', 'collectstatic', '--noinput')
compose('run', '--rm', 'cms', 'python', 'manage.py', 'check', '--deploy')
compose('up', '-d')
# Verify the app answers before modifying the public proxy.
run('curl', '--fail', '--retry', '15', '--retry-all-errors', '--retry-delay', '2',
    '-sS', '-o', '/dev/null', '-H', 'Host: congoprime.com',
    '-H', 'X-Forwarded-Proto: https', 'http://127.0.0.1:8083/cms/login/')
snippet = ROOT / 'nginx-cms.conf'
write(snippet, """location = /cms { return 302 /cms/; }
location ^~ /cms/ {
    client_max_body_size 22m;
    proxy_pass http://127.0.0.1:8083;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 120s;
    add_header Cache-Control "private, no-store" always;
}
location ^~ /cms-static/ { alias /opt/congoprime-cms/data/static/; }
location ^~ /cms-media/ { alias /opt/congoprime-cms/data/media/; add_header X-Content-Type-Options nosniff always; }
location ^~ /images/blog/ { alias /opt/congoprime-cms/site/images/blog/; }
location ~ ^/blog(?:\\.html|/.*)?$ {
    proxy_pass http://127.0.0.1:8083;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    add_header Cache-Control "no-cache" always;
}
location = /blog-cms { return 404; }
location ^~ /blog-cms/ { return 404; }
""")
original = PROXY.read_text()
include = '    include /opt/congoprime-cms/nginx-cms.conf;\n'
if include not in original:
    assert 'location / {' in original, 'Expected static proxy location missing'
    PROXY.write_text(original.replace('location / {', include + '    location / {', 1))
try:
    run('nginx', '-t')
    run('systemctl', 'reload', 'nginx')
except Exception:
    shutil.copy2(backup / 'nginx.conf', PROXY)
    run('nginx', '-t')
    raise
write(ROOT / 'backup.py', """from pathlib import Path
import datetime, sqlite3, tarfile
root = Path('/opt/congoprime-cms')
dest = root / 'backups' / datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
dest.mkdir(parents=True, mode=0o700)
with sqlite3.connect(root / 'data/db.sqlite3') as src, sqlite3.connect(dest / 'db.sqlite3') as out:
    src.backup(out)
with tarfile.open(dest / 'content.tar.gz', 'w:gz') as out:
    out.add(root / 'site', arcname='site')
    out.add(root / 'data/media', arcname='media')
""", 0o700)
write(Path('/etc/cron.d/congoprime-cms-backup'), '25 2 * * * root /usr/bin/python3 /opt/congoprime-cms/backup.py\n')
run('curl', '--fail', '-sS', '-o', '/dev/null', 'https://congoprime.com/cms/login/')
run('curl', '--fail', '-sS', '-o', '/dev/null', 'https://congoprime.com/blog/')
print('CMS deployment completed: https://congoprime.com/cms/login/')
print('Database and published content persist under /opt/congoprime-cms.')

