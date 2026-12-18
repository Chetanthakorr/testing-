"""Run inside the deployed CMS container: python manage.py shell < /tmp/check.py.
All write checks roll back database transactions and use temporary publishing files.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.test import Client
from django.db import transaction
from django.contrib.auth import get_user_model
from apps.articles.models import Article
from apps.publishing import engine

def check(client, url, expected=200):
    response = client.get(url, secure=True, HTTP_HOST='congoprime.com')
    assert response.status_code == expected, (url, response.status_code)
    print('PASS', url, response.status_code)
    return response

with transaction.atomic():
    user = get_user_model().objects.filter(is_active=True, is_superuser=True).first()
    assert user, 'No active CMS administrator'
    client = Client()
    check(client, '/cms/articles/create/', 302)
    client.force_login(user)
    check(client, '/cms/dashboard/')
    check(client, '/cms/media/')
    upload = check(client, '/cms/media/upload/')
    assert b'Upload both images' in upload.content
    response = check(client, '/cms/articles/create/')
    assert b'add-article-section' in response.content
    assert b'article-section-template' in response.content
    check(client, '/blog/')
    for article in Article.objects.exclude(status='trash'):
        check(client, f'/cms/articles/{article.pk}/edit/')
        check(client, f'/cms/preview/{article.pk}/')
        check(client, article.public_url, 200 if article.status == 'published' else 404)
    article = Article.objects.filter(status='published').first()
    with TemporaryDirectory() as folder, patch.object(engine, 'SITE_ROOT', Path(folder)):
        result = engine.publish_article(article, user)
        assert result['success'], result
        assert (Path(folder) / article.html_filename).is_file()
        assert (Path(folder) / 'blog.html').is_file()
        print('PASS isolated publishing pipeline')
        result = engine.unpublish_article(article, user)
        assert result['success'], result
        assert not (Path(folder) / article.html_filename).exists()
        print('PASS isolated unpublishing pipeline')
    transaction.set_rollback(True)
print('PASS all deployment checks; no article changes retained')

