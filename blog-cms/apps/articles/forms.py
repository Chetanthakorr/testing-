"""
Articles forms
"""
from django import forms
from .models import Article
from apps.categories.models import Category
from apps.tags_app.models import Tag
from apps.authors.models import Author
from apps.media_library.models import MediaFile
from apps.media_library.forms import validate_blog_image
from apps.utils import slugify, unique_slug


class ArticleForm(forms.ModelForm):
    main_upload = forms.ImageField(required=False, label='Main blog image',
                                   validators=[validate_blog_image])
    preview_upload = forms.ImageField(required=False, label='Blog preview image',
                                      validators=[validate_blog_image])
    featured_image = forms.ModelChoiceField(queryset=MediaFile.objects.exclude(role='preview').select_related('preview_image'), required=False)
    categories = forms.ModelMultipleChoiceField(
        queryset=Category.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple
    )
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple
    )

    def clean(self):
        data = super().clean()
        main, preview = data.get('main_upload'), data.get('preview_upload')
        if bool(main) != bool(preview):
            self.add_error('preview_upload' if main else 'main_upload', 'Upload both images together.')
        return data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The section builder can supply all content when the introduction is empty.
        self.fields['content'].required = False
        for name in ('main_upload', 'preview_upload'):
            self.fields[name].widget.attrs.update({
                'class': 'form-control', 'accept': 'image/jpeg,image/png,image/webp,image/gif'
            })

    def clean_content(self):
        content = self.cleaned_data.get('content', '')
        if not content.strip():
            raise forms.ValidationError('Add an introduction or at least one section.')
        return content

    def clean_slug(self):
        slug = self.cleaned_data.get('slug', '')
        if self.instance.pk and self.instance.status == Article.STATUS_PUBLISHED:
            if slug and slug != self.instance.slug:
                raise forms.ValidationError('The URL of a published article must remain unchanged.')
            return self.instance.slug
        if not slug and self.cleaned_data.get('title'):
            base = slugify(self.cleaned_data['title'])[:190].rstrip('-') or 'article'
            slug = unique_slug(Article, base, exclude_pk=self.instance.pk)
        if len(slug) > 200:
            raise forms.ValidationError('Use 200 characters or fewer for the URL slug.')
        return slug

    class Meta:
        model = Article
        fields = [
            'title', 'slug', 'excerpt', 'content',
            'featured_image', 'featured_image_alt',
            'author', 'categories', 'tags',
            'seo_title', 'seo_description', 'canonical_url', 'og_image',
            'published_at', 'scheduled_at',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Article title'}),
            'slug': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'url-slug'}),
            'excerpt': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Short summary (shown on listing page)'}),
            'content': forms.Textarea(attrs={'id': 'id_content', 'class': 'form-control content-editor', 'rows': 20}),
            'featured_image_alt': forms.TextInput(attrs={'class': 'form-control'}),
            'seo_title': forms.TextInput(attrs={'class': 'form-control', 'maxlength': 70}),
            'seo_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'maxlength': 160}),
            'canonical_url': forms.URLInput(attrs={'class': 'form-control'}),
            'published_at': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'scheduled_at': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'class': 'form-control', 'type': 'datetime-local'}),
        }

