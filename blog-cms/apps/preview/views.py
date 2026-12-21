"""Preview views"""
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.urls import reverse
from bs4 import BeautifulSoup
from apps.articles.models import Article
from apps.publishing.engine import render_article_html


@login_required
def preview_article(request, pk):
    article = get_object_or_404(Article, pk=pk)
    html = render_article_html(article)
    public_origin = getattr(settings, 'CONGOPRIME_PREVIEW_ORIGIN', 'https://congoprime.com').rstrip('/')
    public_parts = urlsplit(public_origin)
    asset_marker = '__preview_asset_root__'
    asset_url = request.build_absolute_uri(
        reverse('preview:asset', kwargs={'path': asset_marker})
    ).replace(asset_marker, '')

    soup = BeautifulSoup(html, 'html.parser')
    base = soup.find('base')
    if base:
        base['href'] = asset_url
    elif soup.head:
        soup.head.insert(0, soup.new_tag('base', href=asset_url))

    # Keep navigation on the public site, while loading the preview's styles,
    # scripts and images from the local site files through the authenticated CMS.
    for tag in soup.find_all('a', href=True):
        href = tag['href'].strip()
        parts = urlsplit(href)
        if href and not parts.scheme and not parts.netloc and not href.startswith('#'):
            path = parts.path.lstrip('/')
            if path:
                tag['href'] = urlunsplit((public_parts.scheme, public_parts.netloc, f'/{path}', parts.query, parts.fragment))

    for tag, attribute in (('link', 'href'), ('script', 'src'), ('img', 'src'), ('source', 'src'), ('video', 'poster')):
        for element in soup.find_all(tag):
            value = element.get(attribute)
            if not value:
                continue
            parts = urlsplit(value.strip())
            if parts.scheme or parts.netloc or value.startswith(('data:', '#')):
                continue
            asset_path = parts.path.lstrip('/')
            if asset_path:
                element[attribute] = urlunsplit(('', '', f'{asset_url}{asset_path}', parts.query, parts.fragment))

    for form in soup.find_all('form', action=True):
        action = form['action'].strip()
        parts = urlsplit(action)
        if action and not parts.scheme and not parts.netloc and not action.startswith('#'):
            path = parts.path.lstrip('/')
            if path:
                form['action'] = urlunsplit((public_parts.scheme, public_parts.netloc, f'/{path}', parts.query, parts.fragment))

    return HttpResponse(str(soup), content_type='text/html')


@login_required
def preview_asset(request, path):
    parts = Path(path).parts
    public_roots = {'images', 'css', 'js', 'fonts', 'plugins'}
    public_extensions = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.svg', '.ico', '.avif',
                         '.css', '.js', '.woff', '.woff2', '.ttf', '.eot', '.otf', '.mp4', '.webm'}
    if not parts or parts[0] not in public_roots or any(p.startswith('.') for p in parts) or Path(path).suffix.lower() not in public_extensions:
        raise Http404
    site_root = Path(settings.CONGOPRIME_SITE_ROOT).resolve()
    asset_path = (site_root / path).resolve()
    try:
        asset_path.relative_to(site_root)
    except ValueError:
        raise Http404
    if not asset_path.is_file():
        raise Http404

    content_type = mimetypes.guess_type(str(asset_path))[0] or 'application/octet-stream'
    response = FileResponse(asset_path.open('rb'), content_type=content_type)
    response['Cache-Control'] = 'no-cache'
    return response
