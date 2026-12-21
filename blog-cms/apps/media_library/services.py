import logging
import shutil
from pathlib import Path

from django.conf import settings
from django.db import transaction

from .models import MediaFile


def store_image_pair(main_image, preview_image, user, main_alt='', preview_alt='', caption=''):
    """Store both images together and clean up files if either write fails."""
    stored_files, site_files = [], []
    try:
        with transaction.atomic():
            destination = Path(settings.CONGOPRIME_SITE_ROOT) / 'images' / 'blog'
            destination.mkdir(parents=True, exist_ok=True)
            pair = {}
            for role, uploaded, alt in (
                ('main', main_image, main_alt), ('preview', preview_image, preview_alt)
            ):
                media = MediaFile(role=role, alt_text=alt, caption=caption,
                                  file_size=uploaded.size, mime_type=uploaded.content_type,
                                  uploaded_by=user)
                media.file.save(uploaded.name, uploaded, save=False)
                stored_files.append((media.file.storage, media.file.name))
                media.filename = Path(media.file.name).name
                media.save()
                target = destination / media.filename
                with media.file.open('rb') as source, target.open('xb') as output:
                    site_files.append(target)
                    shutil.copyfileobj(source, output)
                pair[role] = media
            pair['main'].preview_image = pair['preview']
            pair['main'].save(update_fields=['preview_image'])
        return pair['main'], pair['preview']
    except Exception:
        for storage, name in stored_files:
            try:
                storage.delete(name)
            except OSError:
                logging.getLogger(__name__).exception('Could not clean uploaded file')
        for path in site_files:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logging.getLogger(__name__).exception('Could not clean site image')
        raise
