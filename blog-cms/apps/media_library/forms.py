from django import forms
from pathlib import Path


def validate_blog_image(image):
    if image.size > 10 * 1024 * 1024:
        raise forms.ValidationError('Each image must be 10 MB or smaller.')
    if image.image.format not in ('JPEG', 'PNG', 'WEBP', 'GIF'):
        raise forms.ValidationError('Choose a JPEG, PNG, WebP or GIF image.')
    extensions = {'JPEG': {'.jpg', '.jpeg'}, 'PNG': {'.png'}, 'WEBP': {'.webp'}, 'GIF': {'.gif'}}
    if Path(image.name).suffix.lower() not in extensions[image.image.format]:
        raise forms.ValidationError('The file extension must match the image format.')
    return image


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
            try:
                validate_blog_image(image)
            except forms.ValidationError as error:
                self.add_error(name, error)
        return data
