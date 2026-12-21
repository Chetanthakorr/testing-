from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from apps.articles.models import Article
from apps.media_library.models import MediaFile


def image(name, color):
    data = BytesIO()
    Image.new('RGB', (32, 20), color).save(data, format='PNG')
    return SimpleUploadedFile(name, data.getvalue(), content_type='image/png')


@override_settings(SECURE_SSL_REDIRECT=False, PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CmsWorkflowTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        settings = override_settings(MEDIA_ROOT=self.root / 'media', CONGOPRIME_SITE_ROOT=self.root / 'site')
        settings.enable()
        self.addCleanup(settings.disable)
        engine_root = patch('apps.publishing.engine.SITE_ROOT', self.root / 'site')
        engine_root.start()
        self.addCleanup(engine_root.stop)
        self.user = get_user_model().objects.create_user('editor', password='test-password')
        self.client.force_login(self.user)

    def test_create_edit_preview_publish_with_image_pair(self):
        response = self.client.get('/cms/articles/create/')
        self.assertContains(response, 'id_main_upload')
        self.assertContains(response, 'id_preview_upload')
        response = self.client.post('/cms/articles/create/', {
            'title': 'Workflow test', 'content': '<p>Introduction</p><section data-cms-section="true"><h3>First</h3><p>First text</p></section>',
            'main_upload': image('main.png', 'red'), 'preview_upload': image('preview.png', 'blue'),
            'action': 'save_draft',
        })
        self.assertEqual(response.status_code, 302, response.context and response.context.get('form'))
        article = Article.objects.get(title='Workflow test')
        self.assertEqual(article.status, 'draft')
        self.assertEqual(article.featured_image.preview_image.role, 'preview')
        self.assertEqual(self.client.get(f'/cms/articles/{article.pk}/edit/').status_code, 200)
        self.assertContains(self.client.get(f'/cms/preview/{article.pk}/'), 'First text')
        response = self.client.post(f'/cms/articles/{article.pk}/edit/', {
            'title': article.title, 'slug': article.slug, 'featured_image': article.featured_image_id,
            'content': article.content + '<section data-cms-section="true"><h3>Second</h3><p>Second text</p></section>',
            'action': 'publish',
        })
        self.assertEqual(response.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.status, 'published')
        detail = (self.root / 'site' / article.html_filename).read_text(encoding='utf-8')
        listing = (self.root / 'site' / 'blog.html').read_text(encoding='utf-8')
        self.assertLess(detail.index('First text'), detail.index('Second text'))
        self.assertIn(article.featured_image.site_image_path, detail)
        self.assertIn(article.featured_image.preview_image.site_image_path, listing)
        self.assertIn(article.public_url, listing)
        self.assertIn(article.public_url, (self.root / 'site' / '_redirects').read_text())

    def test_publish_requires_pair_but_draft_does_not(self):
        self.client.post('/cms/articles/create/', {'title': 'Draft', 'content': '<p>Text</p>', 'action': 'publish'})
        article = Article.objects.get(title='Draft')
        self.assertEqual(article.status, 'draft')
        self.assertFalse((self.root / 'site' / article.html_filename).exists())

    def test_partial_upload_is_rejected(self):
        response = self.client.post('/cms/articles/create/', {
            'title': 'Incomplete', 'content': '<p>Text</p>', 'main_upload': image('main.png', 'red'),
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Article.objects.exists())
        self.assertFalse(MediaFile.objects.exists())

    def test_linked_images_cannot_be_deleted(self):
        self.client.post('/cms/media/upload/', {'main_image': image('main.png', 'red'),
                                               'preview_image': image('preview.png', 'blue')})
        main = MediaFile.objects.get(role='main')
        self.client.post(f'/cms/media/{main.preview_image_id}/delete/')
        self.assertTrue(MediaFile.objects.filter(pk=main.preview_image_id).exists())
        Article.objects.create(title='Legacy', content='<p>Text</p>', featured_image=main)
        self.client.post(f'/cms/media/{main.pk}/delete/')
        self.assertTrue(MediaFile.objects.filter(pk=main.pk).exists())

    def test_private_assets_and_unauthenticated_routes_are_denied(self):
        self.assertEqual(self.client.get('/cms/preview/assets/.env').status_code, 404)
        self.assertEqual(self.client.get('/cms/preview/assets/blog-cms/db.sqlite3').status_code, 404)
        self.client.logout()
        for url in ('/cms/articles/', '/cms/articles/create/', '/cms/media/', '/cms/media/upload/'):
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_duplicate_slug_generated_uniquely(self):
        first = Article.objects.create(title='Same title', content='First')
        second = Article.objects.create(title='Same title', content='Second')
        self.assertNotEqual(first.slug, second.slug)

    def test_cms_root_and_published_url_protection(self):
        self.assertRedirects(self.client.get('/cms/'), '/cms/dashboard/')
        article = Article.objects.create(title='Existing', content='<p>Text</p>', status='published')
        response = self.client.post(f'/cms/articles/{article.pk}/edit/', {
            'title': article.title, 'slug': 'changed-url', 'content': article.content,
        })
        self.assertEqual(response.status_code, 200)
        article.refresh_from_db()
        self.assertEqual(article.slug, 'existing')
