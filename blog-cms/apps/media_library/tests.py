from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from apps.articles.models import Article
from apps.publishing.engine import render_article_html, render_blog_listing_html
from .models import MediaFile


def picture(name='picture.png'):
    data = BytesIO()
    Image.new('RGB', (16, 12), 'blue').save(data, format='PNG')
    return SimpleUploadedFile(name, data.getvalue(), content_type='image/png')


@override_settings(SECURE_SSL_REDIRECT=False)
class ImagePairTests(TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.settings_context = override_settings(MEDIA_ROOT=self.root / 'media', CONGOPRIME_SITE_ROOT=self.root / 'site')
        self.settings_context.enable()
        self.addCleanup(self.settings_context.disable)
        self.client.force_login(User.objects.create_user('editor', password='test-only'))

    def upload(self):
        return self.client.post('/cms/media/upload/', {'main_image': picture(), 'preview_image': picture(),
                                                      'main_alt_text': 'Main', 'preview_alt_text': 'Preview'})

    def test_media_pages_render(self):
        for path in ('/cms/media/', '/cms/media/upload/'):
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertContains(self.client.get('/cms/media/upload/'), 'Upload both images')

    def test_both_images_saved_and_used_in_correct_places(self):
        self.assertEqual(self.upload().status_code, 302)
        main = MediaFile.objects.get(role='main')
        preview = MediaFile.objects.get(role='preview')
        self.assertEqual(main.preview_image, preview)
        self.assertNotEqual(main.filename, preview.filename)
        for media in (main, preview):
            self.assertTrue(Path(media.file.path).is_file())
            self.assertTrue((self.root / 'site' / media.site_image_path).is_file())
            self.assertEqual(self.client.get('/cms/media/%s/' % media.pk).status_code, 200)
        article = Article.objects.create(title='Image test', content='<p>Body</p>', featured_image=main)
        self.assertIn(main.site_image_path, render_article_html(article))
        listing = render_blog_listing_html([article])
        self.assertIn(preview.site_image_path, listing)
        self.assertNotIn(main.site_image_path, listing)

    def test_missing_second_image_saves_neither(self):
        response = self.client.post('/cms/media/upload/', {'main_image': picture()})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MediaFile.objects.count(), 0)
        self.assertFalse((self.root / 'media').exists())

    def test_invalid_second_image_saves_neither(self):
        response = self.client.post('/cms/media/upload/', {'main_image': picture(),
            'preview_image': SimpleUploadedFile('bad.png', b'not an image', content_type='image/png')})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(MediaFile.objects.count(), 0)

    def test_copy_failure_rolls_back_pair_and_files(self):
        with patch('apps.media_library.views.shutil.copyfileobj', side_effect=OSError('disk error')):
            self.assertEqual(self.upload().status_code, 400)
        self.assertEqual(MediaFile.objects.count(), 0)
        self.assertFalse(any(path.is_file() for path in self.root.rglob('*')))

    def test_existing_image_falls_back_and_filters_work(self):
        existing = MediaFile.objects.create(filename='existing.webp')
        self.assertEqual(existing.listing_image, existing)
        self.assertEqual(self.client.get('/cms/media/?role=general').status_code, 200)
        self.assertIn('/cms/preview/assets/images/blog/existing.webp', existing.url)
