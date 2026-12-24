from bs4 import BeautifulSoup
from django.test import TestCase

from apps.articles.models import Article
from apps.authors.models import Author
from apps.publishing.engine import render_article_html, render_blog_listing_html


class BlogTypographyTests(TestCase):
    def setUp(self):
        self.author = Author.objects.create(name='Original author')
        self.article = Article.objects.create(
            title='Example article', author=self.author,
            content='<h2 style="color: blue">Section</h2><p>Paragraph</p>',
        )

    def test_public_and_preview_renderers_use_cpc_without_changing_authorship(self):
        detail = BeautifulSoup(render_article_html(self.article), 'html.parser')
        listing = BeautifulSoup(render_blog_listing_html([self.article]), 'html.parser')
        self.assertEqual(detail.select_one('.blog-single .post-meta li').get_text(strip=True), 'By: CPC')
        self.assertEqual(listing.select_one('.blog-card .post-meta li').get_text(strip=True), 'By: CPC')
        self.assertIsNone(detail.select_one('.article-body h2').get('style'))
        for page in (detail, listing):
            self.assertIn('Shared by published articles', page.find('style', string=lambda value: value and 'Shared by published articles' in value).string)
        self.article.refresh_from_db()
        self.assertEqual(self.article.author, self.author)

    def test_listing_count_includes_preserved_cards_and_normalizes_byline(self):
        legacy = '<div class="blog-card"><ul class="post-meta"><li>By: Legacy author</li></ul></div>'
        page = BeautifulSoup(render_blog_listing_html([self.article], legacy), 'html.parser')
        self.assertEqual(page.select_one('#blog-results-message').get_text(strip=True), '2 blogs found.')
        self.assertEqual([item.get_text(strip=True) for item in page.select('.post-meta li')], ['By: CPC', 'By: CPC'])
        empty = BeautifulSoup(render_blog_listing_html([]), 'html.parser')
        self.assertEqual(empty.select_one('#blog-results-message').get_text(strip=True), '0 blogs found.')
        single = BeautifulSoup(render_blog_listing_html([self.article]), 'html.parser')
        self.assertEqual(single.select_one('#blog-results-message').get_text(strip=True), '1 blog found.')
