from django import forms


class ImagePairForm(forms.Form):
    main_image = forms.ImageField(label='Main blog image', help_text='Shown at the top of the full article. Recommended: 1600 × 900 px.')
    main_alt_text = forms.CharField(label='Main image description', max_length=255, required=False)
    preview_image = forms.ImageField(label='Blog preview image', help_text='Shown on the blog listing card. Recommended: 800 × 500 px.')
    preview_alt_text = forms.CharField(label='Preview image description', max_length=255, required=False)
    caption = forms.CharField(max_length=500, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'
            if name.endswith('_image'):
                field.widget.attrs['accept'] = 'image/jpeg,image/png,image/webp,image/gif'

    def clean(self):
        data = super().clean()
        for name in ('main_image', 'preview_image'):
            image = data.get(name)
            if not image:
                continue
            if image.size > 10 * 1024 * 1024:
                self.add_error(name, 'Each image must be 10 MB or smaller.')
            elif image.image.format not in ('JPEG', 'PNG', 'WEBP', 'GIF'):
                self.add_error(name, 'Choose a JPEG, PNG, WebP or GIF image.')
        return data
